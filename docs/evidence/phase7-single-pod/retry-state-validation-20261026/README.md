# #134 READY/WAITING 전제 분리 검증

2026-10-26 KST 후속 기록이다. [이전 네 번째 WAITING 전제 실패](../bounded-capacity-validation-20261026/README.md)는 원판정과 하위 상태 UNKNOWN을 유지한다. [현재 재현 계획](../../../PHASE7_BOUNDED_CAPACITY_ENTRY.md#2026-10-26-후속-재현-계획--ready와-waiting-분리)에 따라 동일 VM·고정 이미지/자원/관측 gate에서 READY 가설을 재현하고 WAITING 제어를 검증한다. 현재 실제 통합은 진행 중이며 이 문서는 #134/용량 PASS가 아니다.

[집중 회귀80개](focused-validation-summary.json)는 proxy21/runtime26/경계33개·FAIL/ERROR/SKIP0이다. seed snapshot READY 관측·WAITING 위반 거부·입력 mode 검사·부분 scope와 전체 완료 분리를 확인했다. 기존 runner/백업 hash/inode/mode·worker0·서비스 inactive3 전후는 불변이다. 단위 stub/socket 검증과 실제 앱 재현을 구분한다.

변경은 VM fixture의 명시 옵션뿐이다. natural 기본값은 scheduler 기본 동작을 유지한다. ready는 실제 HTTP snapshot을 기다린 뒤 기존 guard를 arm하고, waiting은 소유 VM 앱에만 QUEUE_SCHEDULER_ENABLED=false를 전달한다. 코드·실제 GKE 정책/배포·오류 및 보존 gate를 바꾸지 않는다. scope retry는 보존 후 종료하되 전체 fixture 완료를 false로 기록한다. 원시 상태/UUID·JWT·응답·명령 stderr는 기록하지 않는다.


## 실제 READY 재현

[READY 전제 재현과 원래 FAIL](ready-reproduction-summary.json)은 전체 VM 회귀458개 PASS 후 기본 scheduler ON의 같은 앱/자원에서 수행했다. 실제 seed snapshot은2회·0.226406초에 READY를 관측했다. 그 뒤 proxy의 WAITING guard는 attempt1·zrank_seen=false·session_status=NOT_READ에서 실패했다. 아직 snapshot 전달·삭제/재생성은0이며, 앱은503·CONTROLLER/REDIS_TIMEOUT을 기록했다. 실제 QueueService는 READY에서 WAITING 전용 ZRANK를 생략한다. 이 경로가 원래 증상과 같은 proxy 거부/연결 종료를 만들 수 있음을 재현했다.

원래 integration은 `fixture_retry_http_status` FAIL이고 예상 guard 재현 검증만 별도 true다. 과거 네 번째 실행의 누락된 상태를 READY로 소급 확정하지 않는다. 실제 GKE/Cloud SQL/Redis 병목, capacity 또는 저장 경계 검증으로 환산하지 않는다.

실패 후 bounded drain·68표본/910span/226,547B·미보존0·독립 보존 PASS와 소유3container/2process·연결/세션 정리를 확인했다. 기존 runner/백업·image/volume inventory·worker0·서비스 inactive3는 불변이다. SDK UNKNOWN·ACK/rollout false·trace 삭제0을 유지한다.

다음 WAITING 제어 실험은 VM 앱에만 scheduler OFF를 명시하고 실제 snapshot WAITING을 확인한 뒤 동일 guard를 검사한다. READY 가설 재현·정리 확인 없이 저장 실험으로 자동 넘어가지 않는다. 독립 검토에서 발견한 seed의 응답 후15초 deadline 검사와 HTTP 상태 기록도 보완한다. 늦은 READY 응답은 PASS하지 않는 회귀를 추가했으며 새 source의 VM 검증을 진행한다.

[응답 후 deadline 보완의 VM81개](deadline-validation-summary.json)는 FAIL/ERROR/SKIP0·기존 runner/백업·inactive3 불변이다. 응답이15초 뒤 READY여도 거부하고 seed HTTP 상태와 실제 경과 시간을 남긴다. 앞선80개와 중복 합산하지 않는다. WAITING 제어의 실제 전체 통합은 별도 진행 중이다.
