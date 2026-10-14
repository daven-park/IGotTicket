# GC·Lettuce 수치 관측과 durable trace ACK — VM 검증

2026-10-14 사용자 수락으로 [A→B 계획](../../../PHASE7_HIGH_LOAD_OBSERVABILITY_PLAN.md)의
코드·기존 `ticketing-k6-load` VM 검증·소유 임시 파일 정리 리허설을 진행했다.
Mac은 편집/Git/정적 검사/원격 제어만 수행했다. 새 dev 적용·클라우드 계정/부하·확장·PR/push는 수행하지 않았다.

## 실행 source와 artifact

- develop 기준 `53fe06a33e4df7c69bf9f6d0ed4de32cd32cfa6c`, 실제 runner/profile/values는 기존 상태다.
- [사전 점검](preflight.json): 기존 배포와 같은 JAR SHA `6c6ceb4c…`, worker0·service inactive,
  Java21·Boot4.0.6·Lettuce6.8.2·Netty4.2.12·Micrometer1.16.5 actual library/public API를 확인했다.
- backend source commit `e9fc8ad200034905ed5157f27b9aabbcf39a5979`, 새 VM JAR
  `0911275b2156fb28c25df19aefc7b83149005a60d3b706613a9c9e4bceba4f8d`.
- 최종 runner/ACK source `6ec10e3a7dc4265874d2c366334c83d5c7756849`, source archive SHA는
  [최종 검증](validation7.json)을 따른다. SHA 검증 후 safe tar 경로만 추출했다.
- Collector0.159.0 binary SHA `977816fd6c999ba93db76c66fca458d0434175edb1bc220a2c920df418fc8aa0`.
- backend/JVM fixture는 `4851b23`에서 실제 실행했다. 최종 source의 backend/fixture bytes 동일성을
  검증한 뒤 결과를 재사용했다. Boot+agent 조합은 `3d011ae`에서 실제 실행하고 관련 fixture/trace code의
  동일성을 확인해 재사용했다. 새 reader/ACK 코드는 최종 VM suite/Collector 리허설에서 다시 실행했다.

## 변경·통과 근거

[후보 계약](../../../../scripts/load/PHASE7_NUMERIC_RETENTION.md)을 기준으로 다음을 구현했다.

| 범위 | 실제 VM 결과 |
| --- | --- |
| backend 회귀 | 102개, failure/error/skip0·bootJar 완료 |
| 최종 runner/CI 회귀 | 187개, failure/error/skip0·Helm lint 통과 |
| GC 선택 stream | pause23/cycle37·selected event만 활성·canary 없음·repository max224276B, close 후0B/소유 폴더 제거 |
| 기존 Redis/loop | native Micrometer delegate meter6개 유지·loop lag max175.602ms·GET first-response max494.192ms·의도한 timeout1개 |
| Boot+실제 agent | 요청6개/6개·span48개/48개·required role/정리·JWT_REVOCATION/REDIS_TIMEOUT/503 경로와 stop 연결 유지 |
| Boot 숫자 로그 | bounded tail122개 검증, heartbeat33/pause20/Redis window24/loop26·고정 producer 실패 없음 |
| pinned rotation | 실제 `-size.jsonl` backup2개·closed16743576B 전체 재검증·durable span80896개 |
| 점진 회수/ACK | stream81024 span/coverage·partial tail0·늦은 nonce 도착 확인·dry-run 삭제0 |
| VM 정리 리허설 | writer 종료 후 closed2개만 회수·active bytes 유지·완료 journal 재실행 idempotent |

정제된 GC pause는 최상위 구간만 union한다. native 표본은 flush 이후 응답/처리 구간이며
API span/Redis server INFO와 다르다. 이번 fixture에서 client timeout250ms 이후 native completion
표본이 늦게 관측될 수도 있었다. aggregate 표본을 실패 요청 nonce에 직접 귀속하지 않는다.

수치 callback은 bounded buffer/aggregate에만 넣고 별도 scheduler에서 출력한다. parser는 금지/중복
field·NaN·음수·sequence/clock/heartbeat gap·overflow를 거부한다. 메모리 이력은60초 window이며
검증된 개별 row를 별도 evidence sink로 남긴다. 관측 실패는 sticky stop이다.
ACK는 nonce artifact SHA·source epoch/UID·byte range·inode/content/span-key SHA를 고정하고
safe evidence fsync/reopen→checkpoint rename/dir fsync/reopen 이후에만 DURABLE이 된다.
VM fixture의 UID/counter epoch와 nonce는 synthetic 소유 식별자다. 실제 GKE Pod UID/counter epoch를 읽어 fence하는 경로는 아직 검증하지 않았다. 실행 Git/archive SHA는 위 검증 summary의 실제 값을 따른다.
EOF baseline skip은 ACK로 간주하지 않는다. 재열기에서도 safe span/파일 schema를 다시 확인한다.

## ON/OFF 비용 — 단일 짧은 fixture, 고부하 성과 아님

| 값 | OFF | ON |
| --- | ---: | ---: |
| process CPU | 2.190초 | 4.500초 |
| RSS | 119250944B | 146079744B |
| fixture 구간 | 5.510초 | 6.487초 |
| 숫자 이벤트 | 0 | 73 |

별도 JVM의 시작·JFR 초기화와 의도한 allocation/GC/지연을 포함한1회씩의 값이다.
steady-state overhead나 dev CPU750m/memory768MiB에서의1000VU 보증이 아니다.
실제 적용 후 memory/CPU headroom과 관측 overhead를 다시 gate로 확인해야 한다.
OFF의 `selected_settings_only=false`는 stream 미활성의 결과다.

## 실패·수정 기록 — 원래 FAIL 보존

1. [첫 검증](validation.json), source `e9fc8ad`: backend102/runner173은 모두 통과했지만
   Testcontainers3개·volume2개가 남아 전체 FAIL이었다. 첫 [정리 시도](cleanup-attempt1.json)는
   Ryuk가 자동 제거된 뒤 개수2가 되어 hard-coded 예상3과 달라 ownership_uncertain로 삭제0 중단했다.
   label/생성 시각으로 남은2개의 소유권을 확인한 [후속 정리](cleanup.json)는 container/volume0·service 복원 PASS였다.
2. [두 번째 검증](validation2.json), source `9c5d0b5`: runner183/backend102/compile은 통과했지만
   fixture OFF가 실패했다. [재현 진단](fixture-failure-diagnosis.json)은 `RedisConnectionException`과
   fixture connection 생성41행을 확인했다. 초기 연결에도100ms deadline을 적용한 fixture 조건을
   연결2초·warmup 후 명령250ms로 분리하고 Redis readiness를 확인했다. dev timeout은 바꾸지 않았다.
3. [세 번째 검증](validation3.json), source `4851b23`: GC/Redis ON/OFF는 통과했지만 rotation fixture가
   `remaining_unread_bytes`를 참조해 KeyError로 중단했다. 실제 `remaining_bytes` 계약으로 수정했다.
   동시에 Collector0.159.0의 timberjack1.4.6 소스에서 `-size` suffix를 확인해 기존 Pod reader의
   누락된 allowlist를 보완했다. unknown suffix 거부는 유지했다.
4. [rotation 재검증](validation4.json), source `b6bcced`: 184개·실제 rotation/ACK/리허설 PASS.
   [Boot/agent 재검증](validation5.json), source `3d011ae`: numeric ON·기존 trace/503/회복·정리 PASS.
5. [최종 검증](validation7.json), source `6ec10e3`:60초 window/정제 row sink/재열기 schema·고정 code 보완 후
   187개·실제 pinned rotation·safe ACK/리허설·Helm PASS. 변경 없는 backend/fixture 재사용 근거를 함께 기록했다.

위 실패는 VM 소유 검증 환경의 실패다. 2026-10-08 실제1250VU FAIL·exclusive JVM/Redis/네트워크
원인 UNKNOWN을 수정된 결과로 소급하지 않는다.

## 정리·한계·다음

[최종 정리](final-cleanup.json): worker0·Docker/socket/containerd inactive·raw JFR0·archive0·
소유 generated directory0, 명시한36개 임시 source/library/JAR/archive 경로를 제거했다.
실제 runner/기존 backup·빌린 tool cache·공유 Gradle/공개 image cache는 유지했다. VM은 RUNNING 유지다.
[파일 검토/해시](evidence-review.json)에 safe JSON12개만 보관한다. [선언/적용 범위 확인](scope-verification.json)은 Git의 활성 선언 불변을 확인한 결과이며 live cloud 상태 재조회는 아니다. raw stdout/stderr/OTLP/JFR/JWT는 복사하지 않았다.

live numeric fetch/source fence·전체 sequence coverage·실제 JRE image/mount/권한 검증은 다음 적용 준비다.
Boot 숫자 로그 검증은 bounded tail이며 full sequence coverage가 아니다.
실행 중 Collector와 동시 reclaim, 불완전 crash journal의 자동 복구는 준비 완료가 아니다.
불완전 journal은 recovery_required로 추가 삭제를 중단한다. mutating CLI/GKE 쓰기 경로는 없다.
지표/counter 일치가 모든 SDK 무손실을 증명하지 않으며 SDK loss/exclusive cause는 UNKNOWN이다.

다음은 이 결과를 반영한 C 적용안을 먼저 설명하는 순서다. 새 publication candidate/CI 이미지·
JFR 전용 mount/권한·read-only numeric fetch와 시각 대조·runner15개 source/backup·
idle/VM5VU를 구체화하고, 실제 dev 적용/새 계정·부하/파일 정리는 별도 범위 수락 후 진행한다.
1000VU 최신 profile 재검증과 다중 Pod 안전성/확장 비교는 그 뒤다. 20MiB gate·1 Pod·입장 정책은 그대로다.
