# Phase 7 고부하 전 GC·Lettuce·trace 보관 보완 계획

> 2026-10-14 후속 진행 요청으로 실제 코드와 공식 API를 대조한 **검토용 계획**이다.
> 계획 작성 때는 문서·정적 검토만 수행했다. 2026-10-14 사용자 수락 후 A→B 구현·기존 VM 검증을 시작했다.
> 새 이미지 게시/PR·dev 적용·GKE 파일 정리·계정 생성·부하는 별도 결과 검토 경계다.
> 사용자의 “계획 설명 후 수락하면 구현” 순서를 따른다. 스킬 자체는 실행 권한을 부여하지 않는다.

## 개념과 현재 근거

목표는 실패 요청의 시간 구간을 GC pause·클라이언트 응답/처리·event-loop 대기와 대조하고,
회수한 trace가 저장 공간을 계속 차지하는 문제를 안전한 보관 절차로 다루는 것이다.
관측 보완을 처리량 개선이나 Redis 서버 부족의 확정으로 표현하지 않는다.

마지막 실제 적용은 develop `53fe06a`, image `84c094ea…`, backend 1 Pod다.
[새 profile VM5VU](evidence/phase7-single-pod/phase7-20261014T020200Z-newdiag-probe/README.md)는
측정300초·오류0·정리/회복과 입장846개/span7283개 대조를 통과했다.
이 문서 작성에서 실제 클라우드 상태를 재조회하지 않았고 새 profile1000VU는 미검증이다.

| 현재 코드/근거 | 남은 구분 |
| --- | --- |
| [burst sampler](../scripts/load/phase7-burst-observer.py)의 GC count/sum/max, CPU/Tomcat 지표 | 개별 pause 시작/끝·중첩·수집 지연을 직접 연결하지 못함 |
| [Redis INFO reader](../scripts/load/collect-phase7-redis-stats.py)의 server CPU/count delta·누적 percentile | 특정 요청 RTT나 클라이언트 event-loop 대기를 뜻하지 않음 |
| Redis command span·Lettuce interval mean | first response와 full completion, API dispatch 이전/이후 구간의 구분이 부족함 |
| [점진 reader](../scripts/load/phase7-trace-stream.py)의 cursor/partial tail·coverage | 파일을 읽어도 Collector 저장량은 줄지 않음 |
| [진단 이벤트 writer](../scripts/load/run-phase7-session.py)의 flush | fsync·checkpoint를 통한 삭제 전 내구성 증거는 없음 |

[10-08 실패](PHASE7_REQUEST_DEV_ROLLOUT.md#2026-10-08-새-request-profile-1250-vu-진단-중단)에서
JWT Redis timeout→503 직접 경로는 확인했다. GC max2.201초·Tomcat200/200·CPU 압력과
Collector23,884KiB 위험 gate를 관측했지만 exclusive JVM/Redis/네트워크 원인은 UNKNOWN이다.
과거 FAIL·#96 UNKNOWN·20MiB gate를 보존한다.

## 도구 선택과 의미

### GC: Java 21 JFR의 선택된 이벤트

후보는 앱 내부 `RecordingStream`으로 `jdk.GCPhasePause`, `jdk.GarbageCollection`, `jdk.DataLoss`만
선택하는 방식이다. GC cycle과 최상위 pause를 구분하고 하위 pause level을 합산하지 않는다.
정제 결과는 숫자 sequence·gcId·epoch 시작/끝·duration·관측 시각·고정 event 종류뿐이다.
event/stack/thread 객체나 이름·원시 cause를 출력하지 않는다.

JFR streaming도 디스크 repository를 사용한다. `setMaxSize/setMaxAge`는 보관 설정이며
열린 chunk를 포함한 물리 사용량의 정확한 hard cap이라고 단정하지 않는다.
VM 후보는 maxSize8MiB·maxAge60초, 별도 실제 repository16MiB 감시로 시작한다.
초과/권한/지원 부족·stream 오류/누락은 관측 실패로 남기고 설정을 임의 확대하지 않는다.
default/profile recording을 켜지 않고 dump/업로드를 하지 않는다. 다른 recording이 있으면
공유 repository의 민감값/소유권을 확인할 수 없으므로 이 후보를 시작하지 않는다.
[Java21 API](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html),
[OpenJDK21 이벤트 schema](https://github.com/openjdk/jdk21u/blob/master/src/hotspot/share/jfr/metadata/metadata.xml)를 따른다.

현재 dev chart에는 전용 JFR repository mount/권한 계약이 없다. 기존 trace volume에 raw chunk를
섞지 않는다. 이번 수락으로 VM 전용 임시 repository를 생성·닫기·소유 파일 제거까지 검증한다.
dev JFR 활성화·JVM 옵션/전용 mount는 이 VM 결과와 물리 용량·민감값 검토를 포함한 **별도 적용안**이다.
이를 실제 적용하기 전 정확한 GC pause 관측 준비를 완료했다고 기록하지 않는다.

### Lettuce: native latency와 기존 event-loop 지연

완료된 command의 first-response/full-completion을 구분하는 Lettuce recorder를 후보로 삼는다.
기존 Spring Boot Micrometer/Observation 설정을 먼저 확인하며 recorder를 교체해 기존 지표를
잃지 않는다. 기존 delegate를 보존한 정제 recorder 또는 호환되는 계측 연결을 VM에서 결정한다.
실제 JAR의 Lettuce/Micrometer/Netty 버전·Boot customizer API를 먼저 읽어 고정한다.
현재 build.gradle은 Redis starter를 사용하며 별도 ClientResources 구현은 발견하지 못했다.

완료 지표의 두 시간은 API 호출 순간부터의 전체 시간과 같지 않다. first-response는 command
flush 이후 응답 수신/처리까지, completion은 전체 응답 처리까지의 클라이언트 지표다.
timeout/실패 명령이 완료 표본에 없으면 0ms로 넣지 않고 UNKNOWN과 기존 timeout code를 남긴다.
[공식 latency 설명](https://github.com/redis/lettuce/wiki/Command-Latency-Metrics),
[시간 경계 설명](https://github.com/redis/lettuce/wiki/Connection-Events)을 따른다.

후보 정제 출력은 command allowlist·구간 count/sum/max·고정 bucket과 시간이다. endpoint/local/remote
주소·port·connection/thread 이름·명령 args·Redis key·JWT·exception message는 버린다.
기존 INFO reader의 command allowlist와 맞추고 나머지는 고정 OTHER로 제한한다.
percentile끼리 빼서 decode 시간을 계산하지 않는다. 연결별 label도 추가하지 않는다.

event-loop probe는 **이미 사용 중인** executor에 loop당 최대1개 outstanding task를 두고
1초 간격의 scheduled/actual monotonic 지연을 숫자로 기록하는 후보다. 새 pool/group을 만들지 않는다.
loop 수 상한8·내부 숫자 ID·누락/지연 횟수를 검증한다. 접근 불가/0개/상한 초과는 미준비로 남긴다.
lag에는 GC·CPU quota·다른 작업 대기가 섞일 수 있어 network/Redis 서버 원인으로 확정하지 않는다.
native first-response/completion도 요청별 nonce 지표로 오해하지 않고 기존 요청 trace와 **시간 구간**으로 대조한다.

## 계획 작성 당시 예시 계약

다음은 허용 출력의 형태이며 실제 관측값이나 컴파일한 API 예제가 아니다.

```json
{"kind":"gc_pause","seq":1,"gc_id":3,"start_epoch_ms":1000,"end_epoch_ms":1012,"duration_ms":12}
{"kind":"redis_client_window","seq":2,"command":"GET","count":4,"first_response_sum_ns":4000000,"completion_sum_ns":6000000}
{"kind":"event_loop_lag","seq":3,"loop_number":1,"lag_ns":2000000}
```

callback은 bounded numeric queue에만 넣는다. 후보 queue/ring 상한8192, 읽기 batch64KiB이며
overflow·sequence gap·thread 종료·heartbeat stale를 숨기지 않는다. callback 안에서 로그 I/O·HTTP·
Redis 호출·임의 exception 직렬화를 하지 않는다. JVM/VM/관측기 시각과 오차 구간을 기록하고
관측 시각을 event 시각으로 바꾸지 않는다. 현재 burst sampler의 generic 실패도 안전한 예외형/숫자 진단·source 위치로 보완하되 원문을 보관하지 않는다. 실행 flag 기본 false와 production 비활성화를 회귀로 검증한다.

## trace 보관: durable checkpoint 뒤 closed backup 정리

8MiB×backup2·emptyDir64MiB와 현재20MiB 위험 gate는 이번에 바꾸지 않는다.
file exporter의 rotation은 크기와 backup 개수에 따른 보관이며 독자가 회수했다는 확인이 아니다.
[고정0.159.0 file exporter](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/v0.159.0/exporter/fileexporter/README.md)를 기준으로
닫힌 backup의 명명·쓰기 종료·rotation/부분 line을 VM에서 실제 검증해야 한다.

후보 상태 전이는 `DISCOVERED → VALIDATED → DURABLE → ELIGIBLE → RECHECKED → RECLAIMED`다.

1. Pod UID·counter epoch·regular file/dev/inode/size와 소유권을 고정하고 strict reader로 완성 line을 검증한다.
   basename·비심볼릭 링크·link count·소유 uid를 확인하며 active `trace.jsonl`은 항상 제외한다.
   두 번 stat가 같다는 사실만으로 closed를 증명했다고 하지 않는다. pinned writer의 closed 의미가 선행 조건이다.
2. 모든 row가 검토된 현재/선행 run nonce 소유 범위에 있고 parent/coverage·partial tail 문제가 없어야 한다.
   기존 cursor를 EOF에서 시작해 건너뛴 baseline 파일은 검증 완료로 취급하지 않는다.
   선행 nonce/evidence SHA를 명시적으로 검토해 재회수하거나, 검증 불가로 남겨 삭제하지 않는다.
3. 정제 row와 byte-range/span-key checksum·source identity를 소유 run evidence에 쓰고 fsync한다.
   같은 자료를 다시 열어 검증한 뒤 checkpoint를 atomic rename하고 파일/디렉터리 fsync를 확인한다.
   현재 writer의 flush만으로 DURABLE을 선언하지 않는다. disk full/권한/재열기 실패는 삭제0·중단이다.
4. 닫힌 backup만 소유권·UID·counter epoch·dev/inode/size를 다시 대조해 정리 후보로 삼는다.
   active/partial/unknown nonce·미회수·orphan·symlink·identity 변경·stale checkpoint이면 삭제하지 않는다.
   check와 unlink 사이 race를 포함한 writer/reader 동시성 검증 전에는 mutation 모드를 제공하지 않는다.
5. ACK 전에 파일이 사라지면 기존 evicted-unread/coverage 실패를 유지한다. ACK된 삭제만 명시적으로 기록한다.
   crash 후에는 checkpoint를 재검증해 idempotence를 확인한다. counter/span 일치도 모든 SDK 무손실 증명은 아니다.

VM fixture에서 먼저 **dry-run 후보/거부와 crash 복구**를 구현한다. 실제 unlink는 VM 소유 임시
volume의 검증된 closed 파일만 대상으로 리허설한다. GKE 파일 삭제는 이번 수락에 포함하지 않는다.
실제 적용은 현재 Mac의 읽기 관측 예외를 확장하는 쓰기 동작이므로 대상·실행 주체·Pod UID fence·
복구/중단 조건을 별도 적용안에 명시해야 한다. wildcard rm·active truncate·전체 volume/DB/Redis reset은 금지다.
새 run 시작 때 불명확한 이전 파일이 있으면 실행 준비를 중단한다. reset/새 Pod 교체도 별도 승인 경계다.

## 구현 순서·파일

### A. GC·Lettuce 수치 관측과 VM fixture

1. 기존 VM에서 exact JAR hash와 실제 Java/JFR·Lettuce/Netty/Micrometer/Boot API를 읽어 버전을 고정한다.
   VM worker0·도구/디스크·기존 service 상태를 기록한다. 누락을 skip PASS로 처리하지 않는다.
2. backend global 진단 아래 기본 false인 수치 수집기·bounded buffer·고정 실패 code를 준비한다.
   JFR는 선택 이벤트/stack 비활성·다른 recording 거부·전용 VM repository budget/close/정리를 검증한다.
   기존 HTTP 응답·auth fail-closed·Redis timeout·입장 정책·pool/thread 설정은 유지한다.
3. Lettuce delegate/command allowlist·단위/표본 경계와 기존 loop probe를 연결한다.
   기존 지표/agent span을 보존하고 async callback 원문을 저장하지 않는다.
4. `scripts/load`에 strict numeric reader·seq/clock/heartbeat/overflow 감시와 요청 구간 대조를 추가한다.
   GC overlap은 interval union으로 계산한다. 표본/clock이 부족하면 exclusive cause를 UNKNOWN으로 남긴다.
5. 기존 VM backend 회귀/bootJar와 소유 throwaway JVM·임시 Redis fixture에서 실제 GC/응답 지연,
   loop task 지연·timeout과 관측기 자체 failure를 각각 검증한다. 실제 Memorystore/GKE에 fault를 넣지 않는다.

예상 경로는 `backend/src/main/java/com/ticketing/backend/global/`의 신규 진단 package,
`scripts/load`의 신규 numeric reader/observer 및 기존 burst/GKE observer·diagnostics/session/test다.
기존 server tracing 계약과 source handshake도 함께 갱신한다. 필요한 신규 파일명은 구현 시 확정한다.
새 source/JAR SHA는 VM 검증 뒤 별도 publication candidate에 반영하고 활성 dev profile을 먼저 덮어쓰지 않는다.

### B. durable ACK·closed-file 보관과 VM 회귀

1. `phase7-trace-stream.py`·session writer에 checkpoint/byte ownership/fsync·reopen 검사를 추가한다.
2. 신규 보관 helper는 기본 dry-run, 고정 경로·identity/UID·ownership 재검증·고정 code를 사용한다.
   파일명 추측·ACK 없이20MiB 완화·counter reset/skip·reader guard 제거를 하지 않는다.
3. 실제 pinned Collector와 VM 소유 임시 volume에서 rotation·분할 line·client nonce 지연 도착을 검증한다.
   backend endpoint/IAM/새 sidecar/replica/HPA를 자동 추가하지 않는다.
4. VM 소유 source archive/JFR chunk·프로세스·container/volume을 정리하고 초기 service 상태를 복원한다.
   safe summary·source/artifact SHA·실패/skip·후속 UNKNOWN을 문서와 작은 task commit에 기록한다.

### C. 후속 적용·실험 — A→B 수락 밖

VM 결과를 검토한 뒤에만 구현 PR/CI 게시·새 profile/dev values·JFR repository/권한·GKE retention
실행 주체를 구체화한다. 실제 파일 정리의 불가역성을 포함한 적용 승인 경계를 유지한다.
적용 후 idle→VM5VU의 nonce/수치·표본 경계·checkpoint/회수/정리·종료 후 회복을 다시 대조한다.
그 다음 최신 profile의100→200→300→500→750→1000 VU를 각각 별도 조건/회복 검토로 준비한다.
1250/1500 탐색은 직전 정상과 첫 문제 원인/복구가 확인된 후다. 다중 Pod 안전성 전 replica/HPA는 늘리지 않는다.

## 검증·완료 기준

| 검증 | 통과 조건 또는 거부 |
| --- | --- |
| GC | 실제 pause/cycle 구분·시간/단위·중첩 union·GC 미발생/미수집 구분; raw event/stack 출력0 |
| JFR | 선택 이벤트 외 민감 event 거부·synthetic canary 검토·repository 실제 사용량/close/소유 정리; dump/upload0 |
| Lettuce | first-response/completion과 span/INFO 의미 분리·기존 delegate 보존·실패 표본 UNKNOWN·주소/args0 |
| loop | 기존 executor만 사용·one outstanding·누락/지연/지원 불가·종료/overflow 고정 code |
| reader | 금지 field/중복 key/NaN·음수·seq gap·clock 불명·heartbeat/수집 실패 거부 |
| ACK | fsync 전/후 crash·disk full·reopen/rename 실패·UID/inode/size 변경·unknown nonce·symlink/active 삭제0 |
| rotation | 실제 writer 동시성/부분 line/eviction·baseline skip·parent 지연·ACK 후 재시작/idempotence 검증 |
| 회귀 | 관련 backend·전체 runner/CI/Helm을 기존 VM에서 실행; 실패/error/skip0, 생략/제약은 명시 |
| overhead | A 켬/끔 VM 동일 fixture의 CPU/RSS/collection time/event rate 기록; 고부하 보증으로 이월하지 않음 |
| 정리/기록 | VM 초기 service·worker/소유 container/volume·JFR repository 제거, JWT/raw log/OTLP/JFR Git 저장0 |

수치/버전·실행 SHA·실패 시각/component/code·actual/limit·수집 실패·복구·남은 UNKNOWN을 남긴다.
이 문서의 API 예시/후보 budget은 아직 채택된 실행 계약이 아니다. API/물리 repository/closed writer
검증에서 불일치하면 결과와 대안을 먼저 제시한다. 비용 금액 상한을 다시 묻지 않는다.

## 계획 작성 당시 범위와 다음 수락

이번에 완료하는 것은 계획/코드 대조·문서 링크/보안 검사·로컬 task commit이다. 빌드/테스트·
새 cloud 읽기/인증·raw JFR 생성·dev 변경·계정/부하·PR/push는 이번 계획 작성에서 수행하지 않는다.
다음 수락 시에는 **A→B 코드·기존 VM 검증/VM 소유 JFR repository와 폐쇄 파일 정리 리허설·문서/로컬 commit**을 진행한다.
실제 dev JFR/파일 정리·게시/적용·계정/부하·증설은 C의 구체 결과 검토 범위다.

## 2026-10-14 A 구현 시작 — 아직 검증 전

현재 배포 JAR과 동일한 SHA `6c6ceb4c…`를 기존 VM에서 확인했다. Java21·Lettuce6.8.2·
Netty4.2.12·Micrometer1.16.5·Boot4.0.6 실제 library와 public API를 대조했다.
VM worker0·Docker/socket/containerd inactive·디스크 여유 약11.7GB였다.

`global/observability/Phase7Numeric*`, `Phase7GcStream`, `Phase7RedisLatency`와
[strict numeric reader](../scripts/load/collect-phase7-numeric.py)의 첫 구현을 준비했다.
기본 OFF·dev/fixture 전용이며 production profile과 동시 활성화해도 생성하지 않는다.
선택 이벤트·8192 buffer·native delegate/기존 channel loop·고정 bucket/실패 code를 사용한다.
별도 HTTP endpoint는 추가하지 않고 scheduler에서 `phase7_numeric` 정제 숫자만 출력한다.
callback은 로그 I/O를 하지 않는다. VM controller가 전용 repository와 JVM option을 함께 제공해야 한다.

코드/회귀 초안 단계이며 컴파일·실제 JFR/Redis fixture·B 내구성/rotation 검증은 아직 미완료다.
활성 profile/Helm/실제 runner source·dev 배포·부하를 바꾸지 않았다.

## A 첫 VM 회귀와 B 후보 구현

`e9fc8ad` source의 backend102개, runner/CI173개, Helm lint는 실패/error/skip0이었다.
최초 검증 종료 시 Testcontainers3개/volume2개가 남아 **전체 완료 FAIL**을 보존한다.
후속 조사에서 Ryuk가 종료 후 자동 제거되어2개가 남았고, org.testcontainers label·생성 시각으로
해당 실행 소유권을 확인했다. 소유 컨테이너/volume만 정리한 재검사는 container0/volume0·
Docker/socket/containerd inactive였다. 원래 FAIL을 소급 PASS로 바꾸지 않는다.

[B 후보 계약](../scripts/load/PHASE7_NUMERIC_RETENTION.md)에 fsync/reopen·전체 파일 ACK·baseline skip 구분,
source/identity fence·dry-run·종료한 VM writer 전용 quarantine 리허설·불완전 journal 중단을 구현했다.
실행 중 Collector와 동시 reclaim/자동 crash 복구는 미완료이며 GKE mutation 경로를 제공하지 않는다.
신규 helper3개를 handshake에 넣었다. 실제 VM runner는 이전 source를 유지하며 설치/부하는 이번 범위 밖이다.
이 B 코드·실제 JFR/Redis/Collector fixture의 VM 검증은 아직 미완료다.

### 격리 fixture 재현 준비 오류 — 원래 FAIL 보존

두 번째 source `9c5d0b5`는 runner/CI183개·backend102개·compile을 통과했지만 실제 fixture OFF에서
중단했다. 원문을 재현 진단에서 폐기하고 예외 class·source 위치를 남겼다.
`RedisConnectionException`이 fixture connection 생성41행에서 발생해 의도한 명령 timeout 시험 전 실패였다.
fixture의 초기 연결 deadline100ms가 연결/초기화 단계에도 적용되던 조건을 분리했다.
소유 Redis readiness 확인·초기 연결2초·warmup 후 명령250ms·의도한 pause400ms로 재검증한다.
이는 fixture만의 수정이며 dev Redis timeout/입장 정책을 변경하지 않는다.
이번 검증 종료 container0/volume0·service inactive를 확인했다. 실제 지연/GC/rotation PASS는 아직 아니다.

### 실제 GC/Redis 수치와 rotation 보완 발견

`4851b23` VM backend102/runner·CI183개는 모두0실패/error/skip였다. 실제 ON fixture는 GC pause23/
cycle37·loop max175.6ms·Redis first response max494.2ms·의도한 timeout1개와 native delegate6개를
관측했고 선택 event만 활성·synthetic canary 없음·repository max224276B/close 후0B·소유 폴더 제거를 확인했다.
GC/loop/Redis 지연을 fixture로 구분할 수 있다는 근거이며 1250VU 단독 원인 확정은 아니다.
OFF 대비 CPU/RSS는 별도 안전 summary에 보존하며 cold start를 포함한 짧은 fixture 결과다.

Collector 리허설은 `remaining_unread_bytes` 대신 실제 reader `remaining_bytes` 계약을 참조해야 하는
fixture 오류에서 중단했다. 원래 전체 FAIL·컨테이너/volume0·서비스 복원을 보존한다.
고정 Collector0.159.0 [go.mod](https://github.com/open-telemetry/opentelemetry-collector-contrib/blob/v0.159.0/exporter/fileexporter/go.mod)는
**timberjack1.4.6**을 사용하며 [writer](https://github.com/DeRuina/timberjack/blob/v1.4.6/timberjack.go)는
close 후 `trace-<timestamp>-size.jsonl`로 rename한다. 기존 Pod adapter regex가 이 suffix를 거부하는
문제도 코드 대조에서 발견해 fixed `size`만 허용하고 다른 임의 suffix는 계속 거부하도록 보완했다.
실제 rotation/ACK/정리 리허설의 최종 통과는 후속 VM 재검증으로 확인한다.

## 2026-10-14 A→B VM 후보 검증 완료

[전체 안전 근거·실패/수정·정리·다음 경계](evidence/phase7-single-pod/numeric-retention-validation-20261014/README.md)를 따른다.
최종 source `6ec10e3` runner/CI187개·backend102개·Helm·실제 선택 JFR/Redis·Boot+agent·
pinned rotation/ACK/소유 정리 리허설을 검증했다. backend/fixture가 바뀌지 않은 단계는 bytes 동일성을
확인해 선행 결과를 재사용했으며 실제 실행 SHA와 최종 검증 SHA를 구분했다. 원래3회 FAIL도 보존했다.

reader60초 window·개별 정제 row evidence·sticky 관측 실패·재열기 schema/고정 code를 보완했다.
Boot 로그 tail은 전체 sequence coverage가 아니다. live fetch/source/clock fence·실제 JRE image/JFR mount,
실행 중 Collector 동시 reclaim/불완전 crash 자동 복구는 다음 경계에서 해결할 미완료 사항이다.
VM 검증 완료를 dev 고부하 준비 완료나 과거1250VU exclusive cause 확정으로 쓰지 않는다.

소유 container/volume/worker/JFR/archive/generated directory0·service inactive를 확인하고 VM RUNNING을 유지했다.
활성 dev profile/values/publisher candidate·실제 runner는 그대로이며 PR/push·dev 적용/계정·부하는 수행하지 않았다.
다음은 C의 구체 적용안을 설명한 뒤 수락 범위에서 진행한다.

## C 적용 준비 계획 작성 — 2026-10-14

[다음 C1~C6 순서·변경/검증/복구 경계](PHASE7_NUMERIC_DEV_ROLLOUT_PLAN.md)를 작성했다.
현재 dev Spring production profile에서는 수집기가 비활성이고, live seq baseline·clock 입력/flush coverage·
JRE repository/권한·publisher evidence 연결이 아직 부족함을 실제 코드와 대조했다.
다음 수락은 C1 구현/기존 VM 검증이며 실제 게시/dev/계정·부하/파일 정리는 뒤의 개별 범위다.
이번에는 문서/정적 검토와 develop fetch만 수행했다. 선행 VM PASS를 새 연결의 완료로 표현하지 않는다.
