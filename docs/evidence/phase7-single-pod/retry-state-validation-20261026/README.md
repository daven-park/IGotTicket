# #134 READY/WAITING 전제 분리 검증

2026-10-26 KST 후속 기록이다. [이전 네 번째 WAITING 전제 실패](../bounded-capacity-validation-20261026/README.md)는 원판정과 하위 상태 UNKNOWN을 유지한다. [현재 재현 계획](../../../PHASE7_BOUNDED_CAPACITY_ENTRY.md#2026-10-26-후속-재현-계획--ready와-waiting-분리)에 따라 동일 VM·고정 이미지/자원/관측 gate에서 READY 가설을 재현하고 WAITING 제어를 검증한다. 현재 실제 통합은 진행 중이며 이 문서는 #134/용량 PASS가 아니다.

[집중 회귀80개](focused-validation-summary.json)는 proxy21/runtime26/경계33개·FAIL/ERROR/SKIP0이다. seed snapshot READY 관측·WAITING 위반 거부·입력 mode 검사·부분 scope와 전체 완료 분리를 확인했다. 기존 runner/백업 hash/inode/mode·worker0·서비스 inactive3 전후는 불변이다. 단위 stub/socket 검증과 실제 앱 재현을 구분한다.

변경은 VM fixture의 명시 옵션뿐이다. natural 기본값은 scheduler 기본 동작을 유지한다. ready는 실제 HTTP snapshot을 기다린 뒤 기존 guard를 arm하고, waiting은 소유 VM 앱에만 QUEUE_SCHEDULER_ENABLED=false를 전달한다. 코드·실제 GKE 정책/배포·오류 및 보존 gate를 바꾸지 않는다. scope retry는 보존 후 종료하되 전체 fixture 완료를 false로 기록한다. 원시 상태/UUID·JWT·응답·명령 stderr는 기록하지 않는다.
