# C4 numeric profile idle → VM5VU — 2026-10-15

사용자 후속 “다음 진행해줘”로 [C4 실행 계획](../../../PHASE7_NUMERIC_C4_EXECUTION_PLAN.md)의
fresh preflight→idle120초→기존VM5VU 한 번→정리/회복·기록 범위를 수락했다.
원래1250VU 단독 원인·old trace 미회수/#108·새 profile1000/1500VU capacity는 UNKNOWN으로 유지한다.

## 고정 조건·실행 위치

[준비 metadata](execution-preparation-summary.json): sourcea128000·develop7b219dd,
정상CA Python3.14.5/CA188로 controller를 명시했다. 비용 금액 상한은 다시 묻지 않았다.
[실제 runtime](live-readonly-summary.json): 두 앱 Synced/Healthy,
같은UID3e39790e…/imagef894…/JAR5fb…·backend/Collector Ready/restart0,
backend1/HPA없음·750m/768Mi·admission max50/rate5를 유지했다.
[사전 점검](preflight-01-summary.json)은 UP/API200·queue0·Hikari pending/timeouts0·SQL/Redis 준비를 통과했다.
[VM](vm-readonly-summary.json)은17/17 SHA·worker0·기존inode/서비스 상태를 유지했고
[시계](vm-clock-summary.json)는 현재Mac 전후 interval±5초 안에서 일치했다.
회귀/mock/빌드는 새로 실행하지 않았다. 실제 반복 부하는 기존 ticketing-k6-load VM,
GKE/SQL/Redis 읽기와 계획에 명시한5개 계정의단계 전 인증 제어만 기존Mac 예외다.

## idle 도구 gate PASS

[원래 idle summary](idle-summary.json): 실제122.045초/환경13표본, 신규계정0·queue lifecycle0.
독립 numeric sampler63회, baseline seq40024→40642·numeric625행을 기록했다.
[정제 JSONL](idle-events.jsonl)·[수치 요약](idle-analysis-summary.json)을 보존한다.
clock consistency max약2.000329ms, CPU0.01968~0.04864core, cgroup memory539447296~542580736bytes,
JFR repository6269247~6375719bytes(<16MiB), trace storage max4KiB(<20MiB),
Redis error reply interval 증가0이다. pause3/cycle3/heartbeat125/native245/loop249를 관측했다.
GC cycle과pause를 더하지 않으며 관측 표본을 전체GC coverage/인과로 해석하지 않는다.
instrumentation 추가 overhead의ON/OFF 대조도 하지 않았다. GC coverage·단독 원인·추가 overhead는UNKNOWN이다.

끝에 follow/sampler·owned port-forward context 종료를 확인했다.
이PASS는 관측의idle 연결 gate이며 용량 성공·원래 장애 해결·durable ACK가 아니다.

## 다음 단일5VU

idlePASS 이후 승인된 기존VM5VU를 진행한다. warmup60초·측정300초·회복최대300초/기존660초hard deadline,
--target-vus5로 자동증량을 차단한다. 이 idle snapshot 작성 시점의 실제5VU 최종 결과는 아직 미확정이다.
부하/관측/cleanup·recovery 결과와 최초 실패는 별도 후속 파일/절에 추가하고 이 idlePASS는 보존한다.
계정7일 보존·JWT 임시 삭제와 서버폐기를 구분하며 원시stderr/JFR/OTLP·비밀번호/JWT·CSV는 Git에 저장하지 않는다.

## VM 5VU 결과: 관측 gate FAIL

[원래 summary](5-summary.json)·[session](session.json)·[실제 manifest](5-manifest.json)·
[부하 baseline](5-baseline.json)·[전체 안전한 JSONL](5-diagnostics.jsonl)을 보존한다.
VM의 17개 SHA를 JWT 전송 전에 검증하고, 전용 계정 5개로 warmup 60초를 수행했다.
측정은 예정 300초 중 **68.468초**에서 끝났다. 실행 시작 후 **128.135초**에
`observer_requests_request_event_coverage_incomplete`가 발생해 `observation_failed`로 중단했다.

| 확인 항목 | 원래 결과 |
| --- | --- |
| stage / recovery / final evidence | 모두 FAIL |
| 전체 HTTP 요청 | 1467; 429·5xx·transport 오류 모두 0 |
| 부분 측정 p95 / RPS | 44.131ms / 11.772req/s; 전체 300초 성공 수치가 아님 |
| enter / snapshot 404 정리 확인 | 296 / 296 |
| pending cleanup / uncertain enter | 0 / 0 |
| 중단 뒤 finally cleanup | 계정 5개 시도·성공 5, 시도 소진 0 |
| 원래 request BEGIN/END 확인 | 296개 중 286개; pending evidence 10개 |
| 서버 trace | nonce 296개·span 2544개; required roles/coverage true, partial/remaining/orphan 0 |

[완료 장부](run-completion-summary.json)와 [controller exit1](five-vu-controller-summary.json)을 따른다.
미확인 request event 10건이 계속 남아 중단 후 300초의 회복 gate도 FAIL이었다.
서버 trace의 성공을 request event 또는 전체 run PASS로 바꾸지 않는다. SDK loss는 UNKNOWN이다.

numeric는 2363행·258sample, 실패 0이었다. heartbeat 440·native 992·loop 875·pause 28·cycle 28을 기록했다.
준비 baseline 40897과 실제 stage baseline 40991은 별도 구간이다. stage 40991→43348의 2358행은
reader가 연속 검증했다. baseline 사이의 skip·전체 GC coverage·단독 원인은 UNKNOWN이다.
clock consistency의 최대값은 약 2.000747ms였다. 원시 JFR/OTLP·kubectl/Cloud Logging 원문은 저장하지 않았다.

## 직접 중단 원인과 서버 처리 교차 검증

[원인 요약](request-source-root-cause-summary.json), [첫 누락 10건](request-coverage-initial-diagnosis.json),
[snapshot 범위](request-log-window-diagnosis.json), [동일 nonce trace](missing-request-trace-corroboration.json),
[기존 Cloud Logging 정제 회수](cloud-logging-missing-request-diagnosis.json)를 대조했다.

1. 누락된 10건의 client 시작은 epoch 1792027721.409~1792027724.841이다. 응답은 모두 201, 지연은 약 20~62ms였다.
2. `--since-time=01:27:20Z`로 조회했지만, 실제 현재 log의 첫 CRI 시각은 **01:28:45.668Z**였다.
   누락된 요청은 모두 이 시작 시각보다 앞이다. 읽은 493699bytes는 2MiB 상한보다 작았다.
3. 기존 WORKLOADS Cloud Logging에서 같은 Pod/container의 01:28:40~46Z를 조회해
   **BEGIN 10건·END 10건·RETURNED 201**을 strict reader로 회수했다.
   같은 nonce의 http.request span 10개·전체 span 86개도 보존돼 있었다.
4. 직접 원인은 **snapshot의 노출 범위가 앞으로 이동하면서 polling 사이의 미수집 request event를 잃은 것**이다.
   해당 10건은 backend가 처리하고 로그를 남긴 요청이었다. 같은 실행의 numeric follow는 실패 0을 유지했다.

회전된 이전 파일을 반환하지 않는 [Kubernetes 최신 log 파일 동작](https://kubernetes.io/docs/concepts/cluster-administration/logging/#log-rotation)과 일치한다.
node의 실제 회전 파일/inode·rotation 설정값은 직접 조회하지 않았으므로 물리 환경 상세까지 확정하지 않는다.
사후 결합하면 BEGIN/END 296/296을 확인할 수 있지만 이는 **사후 회수**다.
원래 40초 grace의 실시간 관측·회복 FAIL을 소급 PASS로 바꾸거나, 회수한 행을 원래 JSONL에 끼워 넣지 않는다.
[bug #110](https://github.com/daven-park/virtual_room_test/issues/110)을 등록했으며 다음 실제 수정 PR에서 연결한다.
기존 1250VU exclusive cause, 이번 profile의 1000/1500VU capacity, Pod 증설 필요는 미확정이다.

## 종료 후 서비스 확인과 정리

[종료 후 runtime](post-run-runtime-summary.json)·[환경](post-run-preflight-summary.json)·
[독립 서비스 점검](post-run-service-checks.json)에서 두 앱의 7b219dd Synced/Healthy,
같은 UID/image·Ready/restart0/OOM0·UP/API200·waiting/active0·Hikari pending/timeouts0을 확인했다.
Cloud SQL 연결은 8개(앱 6/관리 2)였고, 종료 후 SQL 표본과 pool-aware-v2의 앱/관리 pool limit을 별도로 대조했다.
이는 원래 회복 deadline 뒤의 점검이며 원래 recovery FAIL을 바꾸지 않는다.

[VM 점검](post-run-vm-summary.json)은 worker0·17개 SHA·inode 보존·Docker/socket/containerd inactive를 확인했다.
VM은 RUNNING을 유지한다. [소유 프로세스/임시 JWT 점검](owned-process-cleanup-verification.json)은
대상 Pod의 follow/port-forward 0개·소유 임시 JWT directory 0개다.
계정 5개는 삭제하지 않고 7일 보존한다. 임시 JWT 파일 삭제는 서버 JWT 폐기와 다르다.
trace active 파일 663926bytes를 유지했으며, 서버 파일 삭제/ACK/reclaim은 0이다.
기존 backup·공유 cache, IaC·replica/HPA·DB/Redis·image/values는 변경하지 않았다. 부하 재시도·증량도 하지 않았다.

후속은 [#110 request 수집 보완 계획](../../../PHASE7_REQUEST_EVENT_STREAM_PLAN.md)이다.
#108의 이전 Pod 자료 보존·C5 동시 retention은 별도 gate로 남는다.
이번은 기존 runtime의 실제 실험이며 새 회귀 테스트/빌드는 추가하지 않았다.
정적 링크·비밀정보 검사는 commit 전에 별도로 수행한다.
