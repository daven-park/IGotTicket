# Phase 7 숫자 관측 후보의 dev 적용 준비·검토 순서

> 2026-10-14 사용자 후속 요청으로 작성한 **검토용 계획**이다.
> 작성 당시에는 코드/선언 대조와 계획·정적 검사만 수행했다. 사용자 후속 수락으로 C1 구현/기존 VM 검증을 완료했다.
> [C1 완료 근거](evidence/phase7-single-pod/numeric-dev-c1-validation-20261014/README.md)를 따른다. 사용자 후속 수락으로 C2 CI 게시/구현 PR 준비를 완료했다. 후속 결과는 문서 마지막의 C2 기록을 따른다. 실제 PR/push·CI 게시·dev rollout·계정/부하는 뒤의 개별 경계다.
> 사용자가 요청한 “계획 설명 후 수락하면 구현” 순서를 따른다.

## 목적·계획 작성 당시 사실

실제1250VU 첫 실패의 JWT Redis timeout→503을 GC pause·클라이언트 처리·CPU/loop 대기와
시간 구간으로 대조할 관측 경로를 마련한다. trace 보관 문제도 별도로 해결한 뒤 최신 profile의
1000VU를 재검증한다. 관측 후보를 만들었다는 사실을 처리량 개선이나 단독 병목 확정으로 쓰지 않는다.

`git fetch origin develop`을 성공했고 기준은 `53fe06a33e4df7c69bf9f6d0ed4de32cd32cfa6c`다.
계획 작성 전 HEAD `e612278eaa7421d59f5a9dedff8e39e66c854a2f`는 ahead11/behind0, worktree clean이었다.
이번에는 cloud/VM 상태를 재조회하지 않았다. 마지막 live/5VU와 [A→B VM 검증](evidence/phase7-single-pod/numeric-retention-validation-20261014/README.md)을 구분한다.

| 대상 | 확인한 현재 코드/기록 |
| --- | --- |
| dev 활성 image/profile | [request profile](../deploy/helm/virtual-room/files/phase7-request-profile.json)의 image `84c094ea…`, JAR `6c6ceb4c…`, tracing/request ON |
| 새 A→B 후보 | backend102·runner/CI187·실제 JFR/Redis/Boot+agent·rotation/VM 정리 검증. JAR `0911275b…`는 이 단계의 artifact |
| 실제 발생기 | 마지막 확인은 기존 VM runner12개 source. 저장소 새 handshake는15개이며 실제 설치 미수행 |
| 숫자 관측 | [adapter](../scripts/load/phase7-numeric-observer.py)에 live fetch/flag가 아직 없음. VM Boot 검증은 bounded tail이며 full sequence coverage 아님 |
| trace ACK | safe fsync/reopen과 **종료한 VM writer** 리허설까지. live GKE 동시 reclaim·불완전 crash 자동 복구 미구현 |

## 먼저 연결할 문제

1. [backend template](../deploy/helm/virtual-room/templates/backend.yaml)은 dev에서도
   `SPRING_PROFILES_ACTIVE=production`을 넣는다. [수집기](../backend/src/main/java/com/ticketing/backend/global/observability/Phase7NumericConfiguration.java)는
   production을 제외하므로 flag만 켜면 GC 관측은 시작되지 않는다.
2. JFR repository가 없으며 기존 backend trace mount는 read-only다. raw JFR을 그 volume에 섞거나
   권한을 넓혀 해결하지 않는다. 전용 writable repository와 실제 JRE/UID 검증이 필요하다.
3. [환경 점검](../scripts/load/prepare-phase7-environment.py)은 JAVA_TOOL_OPTIONS의 기존 agent 문자열을
   정확히 비교한다. JFR 옵션을 붙이면 현재 guard가 거부한다. profile/template/reader를 함께 변경해야 한다.
4. [numeric reader](../scripts/load/collect-phase7-numeric.py)는 sequence1부터 기대한다. 이미 실행 중인
   JVM 로그를 tail로 읽으면 seq gap이 된다. 준비 시점의 명시적인 baseline과 이후 연속 수집을 연결해야 한다.
5. 현재 clock error는 caller 입력이다. 실제 시각 근거 없이 0 또는 임의 수를 넣어 PASS하지 않는다.
   또한 `jfr_flush_epoch_ms`는 callback에서 얻은 **관측 시각**이다. 이것만으로 과거 요청까지 모든 GC가
   전달된 watermark라고 증명하지 않는다. [Java21 onFlush/ordering 설명](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html)에
   맞춰 표본 신선도와 event-time coverage를 구분한다. 이는 API/코드 대조에서 도출한 보완 요구다.
6. [publisher](../scripts/ci/publish-phase7-diagnostic-image.py)는 Oct12 고정 evidence 경로/기존 source·JAR을
   요구한다. 새 후보와 검증 evidence를 같이 갱신해야 하며 활성 profile을 게시 전에 덮어쓰지 않는다.

위 사항은 이번 코드 대조로 확인한 연결 조건이다. 실제 dev에서 새 GC profile을 실행해 실패했다는 보고가 아니다.

## 제안하는 실행 조건 — 아직 미적용

GKE 환경 이름은 이미 dev다. Spring profile `production`은 현재 runtime 설정 이름이며 GKE가 production이라는 뜻이 아니다.
숫자 후보는 **dev 전용 profile `dev`**를 사용하고 기존 production logging 수준을 명시적으로 보존한다.
현재 source에는 다른 `@Profile("dev")` 기능이 없지만 구현/적용 전 다시 대조한다.
`production,dev` 혼용으로 기존 비활성 guard를 우회하지 않는다.

```yaml
# 후보 형태의 예시. 실제 dev values를 지금 변경하는 명령이 아니다.
phase7Tracing:
  numericEnabled: true
```

| 후보 설정 | 검증할 의미 |
| --- | --- |
| `SPRING_PROFILES_ACTIVE=dev` | namespace dev·single Pod·승인된 numeric image에서만 선택. 기본/production 렌더는 기존 production/OFF |
| `PHASE7_NUMERIC_ENABLED=true` | image/profile/runner opt-in 모두 일치해야 함 |
| `PHASE7_NUMERIC_REPOSITORY=/var/lib/phase7-jfr/repository` | 전용 disk-backed emptyDir mount 아래 private 빈 디렉터리. trace volume과 분리 |
| `JAVA_TOOL_OPTIONS` | 기존 agent 옵션 + 정확한 JFR repository 옵션만 허용. 다른 JVM/config override·별칭 env는 거부 |
| JFR volume 후보32Mi | backend만 mount, Collector 접근 없음. 기존 stream8MiB/60초·물리16MiB stop 유지 |
| process/flag identity | 실제 UID/GID·JVM epoch·Pod UID·container start/restart·artifact SHA로 source를 고정 |

emptyDir는 memory medium을 지정하지 않는 후보로 검증한다. memory medium은 작성한 container의 메모리
사용량에 포함되고, Pod 제거 시 emptyDir 자료는 사라진다. [Kubernetes volume 계약](https://kubernetes.io/docs/concepts/storage/volumes/#emptydir).
32Mi 설정을 정확한 순간별 hard cap으로 간주하지 않는다. physical monitoring/eviction·node storage 상태도 확인한다.
기존 backend/Collector CPU·memory, DB/Redis, admission, replica/HPA와 trace20MiB 위험 gate는 그대로다.

## C1. 관측 연결·적용 후보 구현과 VM 검증 — 후속 수락/완료

### 코드·schema·runtime

- 기본 OFF인 Helm `numericEnabled`를 준비한다. true는 dev namespace·1 replica·tracing/request ON·
  승인된 published profile·전용 mount/옵션/profile 일치가 필수다. 별칭 env·임의 args/config는 계속 거부한다.
- backend heartbeat에 검증할 JVM epoch/monotonic 시각을 숫자로 추가하고 strict reader schema를 함께 갱신한다.
  BEGIN epoch/END elapsed와 GC는 같은 JVM domain에서 비교한다. cross-host 추정 오차와 stream 전달 지연을 구분한다.
- UTC/monotonic delta가 맞지 않거나 시각 근거가 없으면 관측 gate를 실패시킨다. 기존100ms 계약을
  Mac/GKE RTT 때문에 임의 완화하지 않는다. 요청 구간 경계 오차의 근거와 보수적 범위를 VM에서 검증한다.
- flush callback 시각은 event coverage 증명이 아니다. 실제 Java21 전달/ordering 경계가 증명되지 않으면
  `observed overlap`만 보고하고 전체 GC coverage/0 pause·단독 원인은 UNKNOWN으로 남긴다.
  현재 가정에 기반한 overlap/0 pause tests도 이 실제 의미에 맞게 수정하고 과거 VM PASS는 보존한다.
- pinned JRE image에서 UID/JFR module·filesystem을 확인한다. 필요한 고정 entrypoint는 numeric ON에서만
  전용 repository를 private/빈 상태로 준비하고 exec java한다. 기존 chunk가 있으면 삭제/재사용 없이 거부한다.
  default OFF 동작·프로세스 signal/finally를 보존하고, script/hash/entrypoint도 image 검증 대상에 포함한다.
- 이 변경은 새 backend source/JAR을 만든다. A→B의 `0911275b…`를 최종 게시 artifact로 미리 고정하지 않는다.

### 숫자 로그 연결

후보는 새 public endpoint나 listener를 추가하지 않고 기존 backend의 `phase7_numeric` 로그를 읽는 방식이다.
[kubectl logs](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_logs/)의 snapshot/follow를 실제 VM mock/fixture에서 검증한다.

- read-only log source는 namespace/container·Pod UID·start/restart·image SHA를 before/after fence한다.
  log prefix는 검증된 producer를 식별하고 버린다. raw 로그/stack/본문은 bounded memory에서만 다룬다.
- follow를 먼저 준비하고 bounded snapshot과 겹치는 seq를 동일 row로 대조한다. 현재 heartbeat를
  baseline으로 명시하고 이전 범위는 미수집으로 기록한다. 시작 seq가1이 아니어도 임의 gap skip으로 처리하지 않는다.
- baseline 이후 중복은 동일 row만 허용, gap/conflict·reconnect/회전·UID/JVM 변경·EOF/새 heartbeat 없음은 중단한다.
  끝없이 tail을 늘리거나 누락을 무시해 관측 PASS를 만들지 않는다.
- 후보 raw byte/line/buffer/time 상한을 정하고 marker parser의 batch/row/60초 window 상한과 독립적으로 검증한다.
  수치 전달 시각·수집 지연·freshness를 남기며 callback 시각을 GC event 시각으로 바꾸지 않는다.
- `GkeObserver`·session에 numeric opt-in을 연결한다. profile 요구와 flag가 다르면 계정 생성/부하 전 거부한다.
  read-only GKE/SQL/Redis는 현재 Mac 예외 경로를 사용한다. Mac 서버/빌드/부하·VM IAM/scope 확대·credentials 복사는 없다.
- 요청별 nonce의 BEGIN/END·FAILURE와 숫자 시간 구간을 대조해 최초 중단 event에 연결한다.
  부족한 구간은 UNKNOWN, callback 순서·중첩은 union, native aggregate는 요청별 인과로 바꾸지 않는다.
- numeric 실패도 component·고정 code·검증 source 위치·actual/limit·수집/복구 상태를 기록한다.
  producer flag가 OFF인데 행이 없다는 이유로 numeric-ready PASS하지 않는다.

### 게시 준비와 검증

- VM 새 source/backend 테스트·bootJar 결과를 새 **고정 경로**의 backend-summary로 준비하고 publisher/후보가
  같은 source/JAR/test 결과를 검증하게 한다. arbitrary evidence 경로/인증 전 source 검사를 완화하지 않는다.
- 활성 request profile/values/tools rollback lock은 이 단계에서 유지한다. numeric profile 확장 schema는
  VM 임시 후보에서 ON 렌더/검증하고 기존 profile은 numeric OFF로 명확히 해석한다.
- 기존 VM에서 실제 **JRE 컨테이너**+agent/Collector·전용 mount/UID/권한을 검증한다.
  같은 backend750m/768MiB 조건의 소유 Docker fixture에서 OFF/ON 비교·startup/health·GC/native·503/정리/회복을 대조한다.
  실제 cluster resources를 변경하는 것이 아니다. 낮은 host 부하의 짧은 JDK fixture 수치를 dev overhead로 이월하지 않는다.
- baseline/follow race·로그 회전/truncation·늦은 GC·시각 jump·stale/producer 종료·출력/fsync 실패·정제된 prefix 보존을 검증한다.
  clock jump는 fake clock으로 시험하고 VM/GKE의 시스템 시각을 바꾸지 않는다.
- related backend/전체 runner/CI/Helm 회귀 failure/error/skip0, production/OFF 렌더 보존을 확인한다.
  VM 소유 컨테이너/volume/process/JFR/trace·raw 테스트 report를 정리하고 service 초기 상태를 복원한다.
- 작은 로컬 task commit·safe evidence·PROGRESS/ROADMAP 갱신이 C1 완료다. PR/push/registry 인증·실제 runner 교체·dev/계정/부하는 포함하지 않는다.

## C2. 구현 PR·CI 이미지 게시 — C1 결과 이후 별도 범위

최신 develop과 diff·source/검증·publisher 고정 후보를 대조해 구현 PR/push 범위를 정한다.
문서만의 독립 PR은 만들지 않는다. 기존 CI WIF·수동 workflow의 실행 SHA/인증 전 guard를 사용한다.
registry digest·pulled JAR/agent/entrypoint/hash·linux/amd64를 확인해 새 image를 확정한다.
실패 시 단계/고정 코드·인증/agent 정리·불변 artifact 근거를 기록한다. 새 values/실제 Pod는 이 단계에서 바꾸지 않는다.

## C3. 별도 dev values/rollout·runner 교체 — digest 확인 뒤

같은 values PR에서 image@digest·profile/numeric flag·dev Spring profile·전용 JFR mount/옵션을 묶는다.
main/default production 경로는 유지하고 실제 적용 대상은 `virtual-room-dev` backend1이다.
Argo의 single-Pod Recreate로 Pod UID/emptyDir가 바뀌므로 서비스 중단 가능성과 이전 자료 보존 경계를 명시한다.
선행123초 Ready 소요를 이번의 확정 downtime으로 복제하지 않는다.

- 적용 전 이전 Pod의 trace/counter·known nonce/evidence SHA와 미회수 범위를 검토한다.
  baseline EOF skip을 회수 완료로 보지 않는다. 불명확한 자료가 있으면 삭제/강제 rollout으로 해결하지 않는다.
- GitOps 적용은 검토된 values 병합 후 Argo로 수행한다. IaC apply/직접 helm upgrade·replica/HPA·DB/Redis reset은 없다.
- Ready/restart/OOM·actual image/JAR/entrypoint/JFR UID/권한·numeric source/sequence·API 응답을 확인한다.
  app UP만으로 numeric ready를 대신하지 않는다. startup 경고도 고정 코드/시각으로 보존한다.
- worker0에서 기존 VM runner 전체 source를 backup하고 원자적으로 교체한다. 현재15개 목록에 C1 신규 모듈이
  생기면 실제 import/handshake를 함께 갱신한다. JWT stdin 전에 모든 SHA가 일치해야 한다.
- rollback은 기존 `84c094ea…` request tracing ON image/profile, production runtime profile,
  기존 agent-only 옵션과 Pod template을 **함께** 복원하는 reviewed values 변경이다.
  이전 tools-lock의 legacy OFF image로 임의 변경하지 않는다. 새 Pod UID/ephemeral 자료 손실도 기록한다.

## C4. idle → 기존 VM5VU 도구 gate

#109 병합 후 현재 구체 범위·실행 위치·TLS 사전 점검·수락 조건은 [C4 실행 계획](PHASE7_NUMERIC_C4_EXECUTION_PLAN.md)을 따른다.

실제 적용 뒤 별도 실행 조건을 확정하고 idle baseline을 수집한다. numeric source/clock·GC/native·
sequence/collector/storage·Cloud SQL sample freshness·잔여 세션·memory/CPU를 대조한다.
5VU는 warmup60/측정300초의 기존 lifecycle·중단/정리/회복 계약을 사용하고 자동 증량하지 않는다.
계정7일 보존·JWT 임시 삭제/서버 폐기 구분과 [테스트 데이터 정책](PHASE6_TEST_DATA_POLICY.md)을 유지한다.
수치/trace/failure nonce·관측 실패·post-load SQL sample·정리 actual/limit·unknown을 모두 기록한다.
여기는 capacity 결과가 아니라 새 관측 연결의 도구 gate다.

## C5. live trace 보관 gate — 고부하 전 별도 구현/적용안

2026-10-26 후속: [유한 무삭제 실험의 별도 진입 조건](PHASE7_BOUNDED_CAPACITY_ENTRY.md)을 준비했다. bounded5·관측 안정 snapshot/독립 보존은 이 절의 전체 live reclaim 구현과 구분한다. #134의 실제 cap/drain/최악 경로/저장 여유 검증이 미완료이므로100VU 이상은 아직 실행하지 않는다.

ACK dry-run은 저장량을 줄이지 않으며 현재 리허설은 writer가 종료된 VM만 대상으로 한다.
따라서 C4 PASS만으로100~1000VU를 실행해 관측 실패를 반복하지 않는다. 20MiB gate를 유지한 상태에서
live 저장량이 관리될 **실제** 근거가 먼저 필요하다.

다음 별도 설계에는 sole pinned writer·closed/partial file·in-flight rotation/rename race, actual
Collector UID와 실행 actor의 UID/권한, 실제 Pod UID/counter epoch, nonce/evidence fsync/reopen·
quarantine/inode 재확인·crash 전/후 복구·감사/복구를 포함한다. 현재 VM의 `os.getuid()`/Popen proof를
GKE proof로 그대로 사용하지 않는다. backend trace mount를 writable로 바꾸는 것도 별도 승인 변경이다.
actor/tool·대상 UID·명시한 backup만의 irreversible unlink·권한 변화가 검증된 뒤에만 별도 실제 쓰기 범위를 정한다.
active truncate/wildcard rm·전체 volume reset·guard 제거·근거 없는 volume/gate 확대는 하지 않는다.
현재 Mac read-only 관측 예외는 파일 쓰기 권한을 포함하지 않는다.

## C6. 최신 profile 용량·확장 판단

C1~C5 준비/적용·도구/보관/회복 gate 후100→200→300→500→750→1000VU를 각각 검토한다.
첫 app/Redis/DB/observer/생성기 문제에서 증량을 멈추고 safe 실패 경로·영향·증거·정리/회복을 보존한다.
1250/1500은 직전 실패 근거/복구를 검토한 뒤이며 원래 UNKNOWN을 삭제하지 않는다.
1000을 못 버티는 검증된 병목은 확장 근거가 되지만, 다중 Pod 안전성 gate 전에 replica/HPA를 늘리지 않는다.
VU/RPS/READY·예매 성공량을 구분하고 기술 선택을 문제→수정→검증 수치로 기록한다.

## 계획 작성 당시 완료·수락 제안 (과거 기록)

이번은 이 계획과 코드/공식 계약 대조·링크/보안 검사·로컬 문서 commit까지만 수행했다.
최신 develop fetch 외에 VM/클라우드 조회·빌드/테스트·새 실제 부하는 수행하지 않았다.
앞선 VM PASS102/187은 과거 검증 근거이며 이 계획의 새 변경/실제 적용을 검증한 숫자가 아니다.

다음 추천 수락은 **C1: live numeric 연결·clock/coverage 의미 보완·dev/JFR/image 후보/게시 준비 코드,
기존 VM 회귀/소유 JRE 컨테이너·ON/OFF 검증/정리·문서/로컬 task commit**이다.
C2 게시/PR·C3 dev/runner 쓰기·C4 계정/부하·C5 실제 파일 정리·C6 고부하는 이 수락에 포함하지 않는다.
비용 금액 상한을 다시 묻지 않으며 사용자 VM/기존 자원·ended redis-fault·production 경로를 유지한다.

## 2026-10-14 C1 구현 진행 기록

사용자 “다음 진행해줘”로 C1 구현·기존 VM 검증을 수락했다. heartbeat schema2의 JVM 시작 epoch와
UTC/monotonic bracket, 현재 heartbeat baseline 이후 연속 수집, 고정 실패 코드와 오류 요청의
observed GC union/UNKNOWN 구분을 구현 중이다. Helm numeric는 기본 OFF, 전용 disk32Mi mount와
고정 entrypoint private repository 준비를 후보에 추가했다. 현재 활성 profile/values는 유지한다.
이 시점은 VM 검증 전이며 성공·배포·용량 증명으로 기록하지 않는다. 후속 실행 근거는 아래에 추가한다.

첫 고정 소스 `45ad522` VM 검증에서 backend103과 이미지 내부 app/agent/entrypoint SHA·OFF fixture는 통과했다.
runner/CI196 중 새 계약의 기대값2곳이 실패했고 수정했다. ON은 fixture100초 cold-start deadline에서
멈췄으며 cleanup 중 root-owned private JFR bind directory의 PermissionError가 겹쳤다.
서비스 실패/GC 병목으로 확정하지 않는다. backend750m/768Mi와 agent 조건을 유지하며 실제 GKE startupProbe의
300초와 fixture startup deadline을 맞추고, 전용 anonymous disk volume을 컨테이너 finally로 제거하도록 보완한다.
첫 raw 소유 임시 경로는 owner/private mode·실행 시각·단일 JFR 경로를 확인한 뒤 정확한 경로만 정리한다.
재검증의 startup/container/fixed failure와 cleanup 결과를 따로 남기며 첫 FAIL을 삭제하지 않는다.

## C1 완료·다음 C2 수락 범위

[최종 근거](evidence/phase7-single-pod/numeric-dev-c1-validation-20261014/README.md)에 원래 FAIL과
수정/회복·안전한 수치·artifact/source SHA를 보존했다. `45ad522` backend103 PASS와
`67fe7a0` JRE ON/OFF·기존750m/768Mi·continuous baseline210→286·오류 요청 대조/UNKNOWN·정리 PASS,
`41c7905` 최종 runner/CI201 fail/error/skip0·actual local image publisher 검사·entrypoint 거부7개·Helm lint PASS다.
backend source/JAR와 fixture 동일성 확인으로 재사용한 결과는 재실행 숫자로 기록하지 않았다.
source/archives/JAR의 owned VM 경로3개와 local image tag를 제거했고 container0/volume0·worker0·owned JVM/Collector0·
원래 Docker/socket/containerd inactive를 확인했다. VM은 RUNNING으로 유지하며 shared tool/Gradle/Docker build cache를 보존한다.
active dev values/profile/tools lock·실제 VM runner는 이번 변경 대상이 아니며 실제 kubectl/GKE protocol은 후속 idle gate다.

다음 추천 수락은 **C2**다. 현재 브랜치를 최신 develop과 충돌/CI 계약 대조하고 구현 Draft PR/push를 준비한 뒤,
명시된 CI 게시 경로에서 고정 candidate의 source/JAR/agent/entrypoint SHA 검증→고유 tag 게시→registry digest/pull 재검증→
게시 근거/문서·작은 task commit→구현 PR 검토/병합 순서로 진행한다. 문서만의 별도 PR은 만들지 않는다.
C2는 registry 쓰기/CI 실행·브랜치 push/구현 PR을 포함하므로 C1 수락에 이어 자동 실행하지 않았다.
활성 dev values/profile·VM runner 교체와 GKE 적용(C3), idle/계정/VM5VU(C4), 실제 파일 정리(C5),
1000VU 용량 재검증/후속 확장 판단(C6)은 후속 수락 범위다. 비용 상한을 다시 묻지 않는다.

## 2026-10-14 C2 게시·구현 PR 준비 완료

사용자 후속 요청으로 최신 develop `53fe06a`와 충돌 없음·C1 검증 source 동일성·active values/profile/workflow 보존을
대조하고 [구현 PR #104](https://github.com/daven-park/virtual_room_test/pull/104)를 만들었다.
실행 SHA `b53f388`의 PR CI/보안7개 PASS 후 기존 수동 CI 게시 경로를 실행했다.
[run38572890377 게시·manifest/pull/artifact/정리 근거](evidence/phase7-single-pod/numeric-ci-publication-38572890377/README.md)를 따른다.
registry digest `f894979a…`, JAR `5fb23b47…`, entrypoint `85c3cbf5…`를 확인했다.
실제 dev values/profile·Pod·VM runner·계정/부하·확장은 미변경이다. 새 이미지 게시를 capacity PASS로 기록하지 않는다.

다음은 사용자 구현 PR 검토/병합 뒤 C3의 별도 values/runner 적용 범위다. 적용 전에 이전 image/profile rollback과
Pod trace 미회수/삭제 경계, VM source/복구본·worker0을 대조하고 numeric image/profile/options/mount를 같은 단위로 준비한다.
실제 rollout·VM 교체는 C3 수락 범위이며 C4 idle/5VU·C5 live retention·C6 고부하는 뒤의 gate다.

C2 후속 PR 본문 CLI 갱신은 Projects(classic) deprecated GraphQL 오류로 실패했다.
[REST PATCH 복구·본문 대조 근거](evidence/phase7-single-pod/numeric-ci-publication-38572890377/pr-body-update-summary.json)를
남겼다. 이미지 게시 실패와 구분하며 최종 PR head CI/검토 후 사용자 병합 순서를 유지한다.

## 2026-10-14 #104 병합·C3 구체 계획

사용자 후속 요청으로 #104 develop `9ea7784` 병합과 현재 worktree fast-forward를 확인했다.
[C3 구체 순서·S0 접근 복구/C3-A 준비·C3-B 실제 적용 경계](PHASE7_NUMERIC_C3_ROLLOUT_PLAN.md)를 정리했다.
GKE 현재 읽기는 timeout이며 현재 egress가 authorized CIDR에 없다는 조건을 확인했다. live health/trace는 UNKNOWN이다.
기존 VM은 worker0·실제12개/새17개 중5개 일치다. 다음 수락은 제한된 관리 API 복구와 C3-A 후보/VM 검증/Draft PR이며
실제 rollout/runner 쓰기·계정/부하는 포함하지 않는다. 이번은 read-only 조사·계획/문서 commit이다.

## 2026-10-15 S0·C3-A 준비 완료

[S0·C3-A 구현/VM223개·실패/복구 근거](evidence/phase7-single-pod/numeric-c3a-validation-20261015/README.md)를 따른다. 사용자 수락 범위의 제한된 ACL 복구·새 values/profile/정확 ON rollback·atomic source helper·기존 VM223개 검증을 완료했다. 실제 dev/runner 적용·계정/부하는 미실행이며 기존 trace UNKNOWN으로 C3-B gate는 보류다. C3 구체 순서의 후속 완료 기록을 현재 기준으로 따른다.
