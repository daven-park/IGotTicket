# Draft PR #117·게시 OFF CI 실패 — 2026-10-19

수락한 구현 push·[Draft PR #117](https://github.com/daven-park/virtual_room_test/pull/117)·정확한 head CI·게시 OFF 수동 CI를 수행했다.
검증 head는 `d620a640466b65a80df46ec22cccf974003f89af`, develop 기준은 `68461eb01481cc6e5f6561f76bcd9411b9de5368`이다.
PR 필수7개는 PASS지만 **수동 CI는 FAIL**이다. 실패 후 게시/실제 GKE 재검증·부하로 넘어가지 않았고 PR은 Draft/Open이다.

## 검증과 최초 실패

- [소스 사전 대조](source-review-summary.json): source13개/VM proof와 active 선언 diff0 확인, develop은 현재 head의 조상이다.
- [원격 source](remote-source-summary.json): dispatcher/reusable workflow/publisher/candidate4개 byte SHA가 검토 head와 같다.
- [정확한 head 필수 검사](implementation-pr-review.json): backend/frontend·documents·phase7-runner·infrastructure·secrets·GitGuardian7개 SUCCESS.
- push 전 전체357개 commit Gitleaks와 문서 링크1,609개 검사를 통과했다. 원시 로그/Secret/JWT/OTLP/JFR는 저장하지 않았다.
- [관련 이슈 연결](issue-link-summary.json): #116/#108은 부분 구현으로 PR 링크를 연결하고 Open을 재조회했다. 실제 재검증이 남아 닫기 키워드를 쓰지 않는다.

[실행39140091653](https://github.com/daven-park/virtual_room_test/actions/runs/39140091653)은
[입력](dispatch-summary.json)의 정확한 head와 `phase7_guard=true`, `phase7_guard_publish=false`로 한 번 실행했다.
[실제 job/step](workflow-summary.json)과 [실패 분석](failure-analysis-summary.json)을 따른다.

| 검사 | 실제 결과 |
| --- | --- |
| context·VM proof | PASS, candidate/source13개·입력 SHA 일치 |
| 이미지 runtime probe | PASS, module9개·Python3.12.15·kubectl1.35.9/바이너리 SHA·비root/read-only가 VM과 동일 |
| native TLS fixture | FAIL `guard_image_native_output`, case JSON 정제 전 차단, 개별 case 결과 미기록 |
| 기존 synthetic smoke7개 | NOT_RUN, native 실패 뒤 미진입 |
| 일반 앱/diagnostic jobs | 모두 skipped |
| auth·SDK·publish | 모두 skipped, push_attempted/pushed=false |
| 정리 | owned native network/private context 제거, 실패 image 미보존, cleanup PASS |

## 원인 확정 범위와 진단 공백

`verify_native()`의 `response.stderr` 발생, stdout65536bytes 초과, stdout canary 검출 중 하나가 차단 조건이다.
현재 summary는 조건을 하나의 코드로 합치며 returncode/byte count/조건 boolean을 보존하지 않는다.
따라서 **이번 실패의 구체 조건·기저 원인은 UNKNOWN**이다. stderr warning·시작 exception·출력 크기·canary 중 어느 것이라고 단정하지 않는다.
VM의 동일 source TLS15개 PASS를 CI PASS로 바꾸지 않으며 실제 Kubernetes 인증/RBAC·Cloud SQL/Redis·backend 용량 실패의 증거도 아니다.

[bug #118](https://github.com/daven-park/virtual_room_test/issues/118)에 재현 head/run·관측 공백·영향·수정 계획을 등록했다.
다음 구현은 판정 조건을 유지하며 command returncode/stdout·stderr byte count/고정 분류와 부분 case 결과를 보존하는 것이다.
기존 VM에서 정상15개·실패/비노출/finally 회귀와 환경 차이를 검증하고 새 source/VM proof를 묶은 뒤 CI를 재검증한다.
원인 확인 전 무변경 재실행·검사 완화·새 이미지 게시/실제 Argo gate/부하는 진행하지 않는다.

## 안전 근거와 한계

[artifact 검토](failed-artifact-review-summary.json)는 예상한 JSON4개만 메모리 ZIP에서 확인하고 allowlist/크기/민감 패턴 검토 후 받은 byte SHA 그대로 보존했다.
원시 workflow/native stderr 로그는 다운로드하지 않았다. 아래 실패 JSON은 성공한 VM 근거를 덮어쓰지 않는다.

- [context](ci-context-summary.json): 인증 전 source/VM gate PASS.
- [preparation](ci-preparation-summary.json): native_client FAIL·safe contract_error·runtime/source/정리 결과.
- [workflow stages](ci-workflow-summary.json): prepare failure, auth/sdk/publish skipped.
- [cleanup](ci-cleanup-summary.json): PASS. 실패 builder가 이미 소유 tag를 제거해 removed_owned_tags=0이다.

이번 작업은 Git/GitHub와 정적 검사만 사용했고 GKE/VM에 접속하지 않았다. 기존 실제 환경이 현재도 Healthy라고 새로 조회한 결과는 아니다.
실제 UID/fresh 정상 gate는 NOT_RUN, #116/#108은 Open, 기존 실제 FAIL/capacity UNKNOWN은 유지한다.
[실행 범위](execution-review-summary.json)와 [후속 계획](../../../PHASE7_GUARD_IMAGE_PUBLICATION_PLAN.md)을 따른다.
