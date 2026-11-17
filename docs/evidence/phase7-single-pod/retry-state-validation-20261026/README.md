# #134 READY/WAITING 전제 분리 검증

2026-10-26 KST 후속 기록이다. [이전 네 번째 WAITING 전제 실패](../bounded-capacity-validation-20261026/README.md)는 원판정과 하위 상태 UNKNOWN을 유지한다. [현재 재현 계획](../../../PHASE7_BOUNDED_CAPACITY_ENTRY.md#2026-10-26-후속-재현-계획--ready와-waiting-분리)에 따라 동일 VM·고정 이미지/자원/관측 gate에서 READY 가설을 재현하고 WAITING 제어를 검증한다. READY 전제 거부를 실제 재현했고, 이후 controlled WAITING의 전체 VM 선행 검증을 통과했다. 이 결과는 GKE 용량 PASS가 아니다.

[집중 회귀80개](focused-validation-summary.json)는 proxy21/runtime26/경계33개·FAIL/ERROR/SKIP0이다. seed snapshot READY 관측·WAITING 위반 거부·입력 mode 검사·부분 scope와 전체 완료 분리를 확인했다. 기존 runner/백업 hash/inode/mode·worker0·서비스 inactive3 전후는 불변이다. 단위 stub/socket 검증과 실제 앱 재현을 구분한다.

변경은 VM fixture의 명시 옵션뿐이다. natural 기본값은 scheduler 기본 동작을 유지한다. ready는 실제 HTTP snapshot을 기다린 뒤 기존 guard를 arm하고, waiting은 소유 VM 앱에만 QUEUE_SCHEDULER_ENABLED=false를 전달한다. 코드·실제 GKE 정책/배포·오류 및 보존 gate를 바꾸지 않는다. scope retry는 보존 후 종료하되 전체 fixture 완료를 false로 기록한다. 원시 상태/UUID·JWT·응답·명령 stderr는 기록하지 않는다.


## 실제 READY 재현

[READY 전제 재현과 원래 FAIL](ready-reproduction-summary.json)은 전체 VM 회귀458개 PASS 후 기본 scheduler ON의 같은 앱/자원에서 수행했다. 실제 seed snapshot은2회·0.226406초에 READY를 관측했다. 그 뒤 proxy의 WAITING guard는 attempt1·zrank_seen=false·session_status=NOT_READ에서 실패했다. 아직 snapshot 전달·삭제/재생성은0이며, 앱은503·CONTROLLER/REDIS_TIMEOUT을 기록했다. 실제 QueueService는 READY에서 WAITING 전용 ZRANK를 생략한다. 이 경로가 원래 증상과 같은 proxy 거부/연결 종료를 만들 수 있음을 재현했다.

원래 integration은 `fixture_retry_http_status` FAIL이고 예상 guard 재현 검증만 별도 true다. 과거 네 번째 실행의 누락된 상태를 READY로 소급 확정하지 않는다. 실제 GKE/Cloud SQL/Redis 병목, capacity 또는 저장 경계 검증으로 환산하지 않는다.

실패 후 bounded drain·68표본/910span/226,547B·미보존0·독립 보존 PASS와 소유3container/2process·연결/세션 정리를 확인했다. 기존 runner/백업·image/volume inventory·worker0·서비스 inactive3는 불변이다. SDK UNKNOWN·ACK/rollout false·trace 삭제0을 유지한다.

다음 WAITING 제어 실험은 VM 앱에만 scheduler OFF를 명시하고 실제 snapshot WAITING을 확인한 뒤 동일 guard를 검사한다. READY 가설 재현·정리 확인 없이 저장 실험으로 자동 넘어가지 않는다. 독립 검토에서 발견한 seed의 응답 후15초 deadline 검사와 HTTP 상태 기록도 보완한다. 늦은 READY 응답은 PASS하지 않는 회귀를 추가했으며 새 source의 VM 검증을 진행한다.

[응답 후 deadline 보완의 VM81개](deadline-validation-summary.json)는 FAIL/ERROR/SKIP0·기존 runner/백업·inactive3 불변이다. 응답이15초 뒤 READY여도 거부하고 seed HTTP 상태와 실제 경과 시간을 남긴다. 앞선80개와 중복 합산하지 않는다. WAITING 제어의 실제 전체 통합은 별도 진행 중이다.


## 실제 controlled WAITING 전체 통합

[원본 허용 목록 summary](controlled-waiting-integration-summary.json)와 [수락13항목 대조](acceptance-summary.json)를 남겼다. 소유 VM 앱의 scheduler만 OFF로 고정했으며 이미지/JAR/agent/JRE·750m/768Mi·계정8개·Collector/config·기존 오류/보존 gate는 유지했다. `requested_scope=all`, `full_fixture_completed=true`와 실제 프로세스 exit0을 함께 확인했다. 첫 오류/후속 오류는 없으며, 예상 중단/실패는 아래 case별 원판정을 유지한다.

| 단계 | 실제 결과 |
| --- | --- |
| 기본 시간 정책 | 실제3enter에서 표본2/비표본1; 합성 cap clock과 구분 |
| cap72 | 실제 HTTP peak72/선택64·표본64/비표본8·worker 오류0 |
| retry seed | 실제 HTTP snapshot WAITING 확인 후 arm; 성공·소진 각각1회 poll/HTTP200 |
| 최악3attempt | 성공은 REUSED3/HTTP200, 소진은 RETRY_EXHAUSTED3/HTTP503; 실제 Lua 삭제/재생성·WAITING 전제 대조 |
| 실제 budget 중단 | `collector_storage_rotation_risk`, threshold4096KiB, 관측 stop4108KiB·4,201,732B·16,970span, HTTP/선택 HTTP56건 진행 중 |
| 종료 후 drain | HTTP0·동일 file/counter3회/20초 이상, 최종4228KiB·4,319,674B·17,444span, accepted=sent=17,444 |
| stop→final 증가 | logical117,942B·du120KiB·고유 span474개. padding/threshold 완화/중단 후 새 wave 발행 없음 |
| 최종 관측 여유 | logical8MiB 기준4,068,934B; 실제 관측 여유이며 hard byte bound는 false |
| 정상 누적 보존 | 전체1,374표본·17,444span·4,319,674B, source0-offset·미보존0·독립 receipt PASS |
| 별도 JWT epoch | 실제503/JWT_REVOCATION/REDIS_TIMEOUT·DB 도달 전2span/744B. strict `preservation_roles` FAIL을 예상 결과로 확인하고 그대로 보관 |
| 전체 고정 진단 | enter1,400/서버 도착1,400/완료1,400·status 정합, unknown0·numeric1,439개·reader 오류0 |

전체503 두 건은 의도한 retry 소진과 JWT timeout이며, 정상 wave의 자연 장애율이나 운영 실패율로 환산하지 않는다. global sampled1,375개는 정상 epoch1,374개와 JWT epoch1개다. 각 logical wave의 합성 quota를 초기화한 fixture이며 단일 운영 stage의64표본 상한·시간 기반 VU/RPS 측정과 다르다. 전체 약417.917초에는 startup/주입/보존이 포함돼 요청률로 환산하지 않는다.

저장 budget 중단은 `original_stage_passed=false`를 유지하고 예상 중단 검증만 true다. JWT 역할 FAIL도 성공 영수증으로 덮지 않았다. 전체 fixture의 기대 동작 확인과 실제 부하 stage PASS는 다른 판정이다. 모든 보존의 SDK loss UNKNOWN·ACK/rollout false·삭제0을 유지한다.

## 최종 회귀·독립 재검증·정리

[동일 코드의 VM 전체459개](final-regression-summary.json)는 FAIL/ERROR/SKIP0이며 위81개가 포함된다. 앞선458/81/80개와 중복 합산하지 않는다. source-v14는 base `86c6415`와 검증한 overlay이고 실행/테스트6개 SHA는 `c53d095`와 일치한다. archive 전체가 최종 commit이라는 뜻은 아니다.

[새 프로세스의3개 영수증 대조](independent-receipts-summary.json)는 READY 재현의 보존 PASS·WAITING 정상 누적 PASS·JWT `preservation_roles` FAIL을 각각 pinned manifest/payload로 다시 검증했다. 종료된 native 파일의 실제 inode/size/SHA도 영수증의 전체 byte와 일치했다. 실패 판정을 바꾸지 않고 source 무삭제를 확인했다.

[소유 source2개 정리](owned-source-cleanup-summary.json) 전에 모든 파일 SHA/소유권/0700·symlink 및 활성 실행 부재를 대조했다. 임시 source와 생성 Python cache만 제거하고 trace/보존/과거 실패 자료는 남겼다. 소유 SQL/Redis/앱3container·소유3process·세션/연결0 정리 PASS, 기존 runner18개·backup17/18/18 hash/inode/mode·worker0·기존 image/volume inventory는 불변이다. 서비스 inactive3로 돌아갔고 VM은 원래 RUNNING을 유지한다. 실제 GKE/Cloud SQL/Memorystore 상태를 이번에 새로 조회한 것은 아니다.

## 수락 범위와 다음 단계

이 결과는 #134의 **고정 artifact·controlled WAITING 최악 경로·실제4MiB/in-flight stop·관측 drain/증가량·최종 여유/누적 보존** 선행 근거다. 기본 admission ON의 기존 cap/drain은 [이전 결과](../bounded-capacity-validation-20261026/README.md)로 별도 연결한다. READY 기본 정책의 전체 저장/drain 동등성, 수학적 hard byte bound, SDK 무손실·최대 용량·일반 C5 live reclaim을 증명하지 않는다. 실제100VU 이상이나 production 정책/replica/HPA 변경은 실행하지 않았다.

이 기록 시점에 #134는 OPEN이고 이 브랜치의 열린 PR은 없음을 읽기 조회했다. 검토/병합 뒤 해결 범위와 이슈 상태를 대조한다. 다음은 변경사항 검토/병합→현재 Pod/Collector epoch·기존 누적 nonce/실제 저장 여유·관측 gate fresh 점검→한 단계100VU 실행 판단이다. 원래7-04 분산 안전성과7-05 확장 비교·전체 C5는 남아 있다.
