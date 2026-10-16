# Draft PR #114·게시 OFF guard CI — 2026-10-16

사용자 후속 수락 범위의 **구현 push·Draft PR 생성·게시 OFF 수동 CI 검증**을 완료했다.
[PR #114](https://github.com/daven-park/virtual_room_test/pull/114)는 develop 대상 Draft/Open이며 병합하지 않았다.
검증 구현 SHA는 `a1bc3a389d88b6fa1e650bcf1318c1b52b2ba5c5`, 원격 develop은 `7408b9cf6b26e28b5fe957fdf07c0b9450bb4dbc`다.
후속 문서 commit은 이 구현과 CI 입력/모듈을 바꾸지 않는다. 실제 registry 게시·권한/GKE 적용·계정/부하는 미실행이다.

## 사전 대조·PR 연결

- develop 이후15개 commit·충돌 없음·remote branch의 fast-forward 가능 여부와 clean tree를 확인했다.
- 활성 dev values/request profile·인프라 실행 선언은 기준과 같고 candidate/VM 근거의12개 source SHA가 일치했다.
- push 전 문서 링크1410개·history Gitleaks344개 commit에서 실패/탐지0을 확인했다.
- [원격 source 대조](remote-source-summary.json): dispatcher·child workflow·publisher·candidate4개 Git blob이 검토 SHA와 일치했다.
- [최초 PR 필수 검사](implementation-pr-checks-summary.json)는7개 모두 SUCCESS다. backend/frontend·documents·runner·infra·secrets와 GitGuardian를 포함한다.
- [#108 연결](issue-link-summary.json)을 PR/이슈 본문에서 확인했다. 실제 Argo gate가 남아 있어 부분 구현으로 연결하고 Open을 유지했다.

## 실제 수동 CI·안전 artifact 대조

[실행38848154516](https://github.com/daven-park/virtual_room_test/actions/runs/38848154516)은
`workflow_dispatch`, 정확한 구현 SHA, `phase7_guard=true`, `phase7_guard_publish=false`로 한 번 실행했다.
[수락 입력·시각](dispatch-summary.json), [실제 run/job/step](workflow-summary.json)을 따른다.

| 검사 | 실제 결과 |
| --- | --- |
| context·VM 근거 | candidate/12개 source/불변 입력·VM proof 재열기 PASS |
| 이미지 재빌드/native probe | Python3.12.15·kubectlv1.35.9·uid/gid65532·read-only EROFS·모듈9개/바이너리 SHA PASS |
| synthetic smoke7개 | 정상 exit0, 만료/UID 변경/증가/변조/권한 거부/파일 부재 exit2·고정 code PASS |
| 일반 앱 경로 | metadata/backend/frontend·diagnostic·입력 충돌 job 모두 skipped |
| GCP auth·SDK·registry publish | 세 step 모두 skipped |
| 정리 | private build context 제거·소유 guard tag1개 제거 PASS |
| PR check 상태 | [수동 CI 뒤](pr-post-ci-summary.json): PR 필수7개 SUCCESS와 별도 manual guard run SUCCESS, Draft/Open |

[artifact 검토](artifact-review-summary.json)는 run/attempt·artifact ID/name·ZIP/파일 SHA·모든 runtime/source를 대조했다.
예상한 안전 JSON4개만 회수했고 중복 key/크기/민감 필드/JWT·canary를 검사한 뒤 **받은 byte SHA 그대로** 보존했다.
원시 workflow 로그·인증/환경 출력·OTLP/JFR를 다운로드하지 않았다.

- [context](ci-context-summary.json): checkout/candidate 검증 PASS.
- [preparation](ci-preparation-summary.json): 실제 재빌드·native probe·7개 fixture 결과, pushed/push_attempted=false.
- [cleanup](ci-cleanup-summary.json): 소유 tag1개 제거 PASS.
- [workflow](ci-workflow-summary.json): context/prepare=success, auth/sdk/publish=skipped.

preparation의 `local_image_retained=true`는 cleanup 이전의 상태다. 최종 소유 tag 제거는 별도 cleanup 결과로 판단한다.
native image ID는 로컬 Docker config ID이며 registry manifest digest가 아니다. 게시용 `tag@digest`는 아직 없다.
fixture의 권한 거부는 의도한 음성 검증이며 실제 GKE/DB 권한 오류를 발견한 기록이 아니다.

## PR 본문 갱신 도구 오류·복구

문서 push 뒤 `gh pr edit --body-file`은 GitHub GraphQL의 Classic Projects 폐기 오류로 exit1이었다.
권한/부하/앱 오류가 아닌 PR 편집 CLI 경로 문제이며, 같은 본문을 GitHub REST의 기존 PR PATCH로 반영했다.
응답 본문의 정확한 일치·Draft/Open 유지로 복구를 확인했다. [분류/복구 근거](pr-update-summary.json)에
종료 코드·고정 분류만 기록했고 원시 stderr는 저장하지 않았다.

## 결과 해석·후속 gate

이번 단계에 예상 밖 CI 실패는 없었다. 기존 실제 보존 FAIL·과거 소실7span/SDK loss·capacity UNKNOWN은 유지한다.
검증은 이미지/CLI/CI 경계다. 실제 in-cluster 인증/transport·RBAC와 설치 Argo full-sync 차단/Pod 유지는 아직 검증하지 않았다.
단계별 결과·보안/실행 경계는 [실행 검토](execution-review-summary.json), 상세 순서는
[게시/적용 계획](../../../PHASE7_GUARD_IMAGE_PUBLICATION_PLAN.md)을 따른다.

다음은 Draft PR 검토/병합과 별도 게시 수락 범위의 guard 전용 tag push·manifest/config·불변 pull 검증이다.
그 후 별도 Project/RBAC/Argo 실제 gate→fresh 보존/profile3 적용→runner/idle/VM5VU 순서다.
PR 생성이나 이번 CI 성공만으로 #108을 닫거나 실제 배포/부하로 넘어가지 않는다.
