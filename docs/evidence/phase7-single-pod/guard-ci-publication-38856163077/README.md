# Guard 전용 이미지 CI 게시·불변 pull 검증 — 2026-10-16

사용자 후속 진행 지시에 따라 [게시 계획](../../../PHASE7_GUARD_IMAGE_PUBLICATION_PLAN.md)의 다음 단계를 실행했다.
PR #114 병합을 확인하고 **guard 전용 이미지 게시·manifest/config·immutable pull 검증**까지 완료했다.
GKE/RBAC/AppProject/Application·활성 values·Pod·VM runner 적용과 계정/부하는 실행하지 않았다.

## 병합·입력·실행

- [PR #114](https://github.com/daven-park/virtual_room_test/pull/114)는 2026-10-16 04:59:29 UTC에 develop으로 병합됐다.
  PR head `2cc3ebf66408bff1521eb8d97101e890e40f8004`의 검사7개가 모두 SUCCESS이며,
  merge `dee1f979f3d8afb6216c11d40cbb1bb51c004104`의 Git tree도 동일했다.
- [실행 전 대조](preparation-review-summary.json): source12개·VM native/smoke 근거와 candidate SHA가 일치한다.
  dispatcher/child workflow/publisher/registry helper는 [앞선 게시 OFF CI](../guard-ci-pr-114/README.md)의 구현과 같았다.
  원격 파일5개의 Git blob과 workflow active·기존 manual 실행 중복0도 확인했다.
- merge의 자동 image workflow와 아래 수동 guard 실행은 별개다. merge workflow의 앱 image job 성공을 guard 검증으로 쓰지 않았다.
- [실제 실행38856163077 / attempt1](https://github.com/daven-park/virtual_room_test/actions/runs/38856163077)은
  `workflow_dispatch`, ref `develop`, 정확한 merge SHA, `phase7_guard=true`, `phase7_guard_publish=true`다.
  [요청](dispatch-summary.json)은 한 번이며 자동 재시도하지 않았다. 진단/일반 앱 job은 이 수동 실행에서 모두 skipped다.

## 검증한 결과

| 경계 | 근거·결과 |
| --- | --- |
| 인증 전 입력 검사 | [context](ci-context-summary.json): source/VM proof/candidate PASS |
| CI 재빌드 | [preparation](ci-preparation-summary.json): 불변 Python/kubectl 입력·모듈9개 SHA·native probe PASS |
| 격리 smoke | 정상 exit0, 만료/UID 변경/파일 증가/동일 크기 변조/권한 거부/파일 부재 exit2의7개 PASS |
| 새 tag | [publication](ci-publication-summary.json): 사전404, push_attempted/pushed=true, stage complete |
| 게시 후 일치 | tag/digest manifest 본문 SHA와 config digest=image ID·불변 pull/RepoDigest·내부 native probe PASS |
| 인증 정리 | 임시 Docker config 제거 true·CI WIF auth post-cleanup SUCCESS |
| 로컬 산출물 정리 | private build context 제거·[cleanup](ci-cleanup-summary.json)의 소유 tag2개 제거 PASS |
| 단계별 결과 | [CI 단계 요약](ci-workflow-summary.json)과 [전체 job/step metadata](workflow-summary.json): context/prepare/auth/sdk/publish SUCCESS, 최초 실패 없음 |

Python3.12.15·kubectlv1.35.9, uid/gid65532·read-only EROFS·빈 kubeconfig와 모듈/바이너리 SHA를 검사했다.
native probe는 `kubectl version --client`이며 실제 Kubernetes 인증/exec·Argo gate 검증이 아니다.
권한 거부 smoke는 synthetic 음성 검증이며 실제 GKE/Cloud SQL 권한 오류가 아니다.
새 회귀 suite를 실행한 것은 아니다. 전체327개 회귀는 [앞선 VM 근거](../guard-image-validation-20261016/README.md)를 따른다.

## 게시된 불변 이미지

- 전용 tag: `phase7-preservation-guard-dee1f979f3d8-ci-38856163077-1`.
- registry manifest digest: `sha256:c35940d42f0ae88d7c7ccb891adc1f9a1cd0e06cad558c6abadbb3074a5205e4`.
- Docker config/image ID: `sha256:2ba7ec152a396f012b39a264dc4ce3d9b806423fb027c9c0ff110b6ca9f9cefb`.
- 전체 `guard_image=tag@digest`는 [publication](ci-publication-summary.json)을 기준으로 한다.

manifest digest와 config ID는 다른 대상이다. VM/OFF CI와 image ID의 바이트 재현성을 주장하지 않는다.
검증한 입력/소스와 runtime 계약·이번 게시 config/manifest의 일치를 확인했다. backend 최신 tag를 변경하는 경로는 실행하지 않았다.
preparation의 `local_image_retained=true`는 게시 전 상태이고, cleanup의 `pushed=false`는 **정리 작업 자체**의 기본 필드다.
최종 게시 여부는 publication의 `pushed=true`를 따른다. 로컬 tag 정리는 GAR 이미지 삭제가 아니다.

## 보관·남은 경계

[artifact 검토](artifact-review-summary.json)는 안전 JSON5개만 RAM에서 ZIP 해제해 크기·중복 key·비정상 숫자·민감 필드·JWT/canary를 검사했다.
artifact 서비스 ZIP digest와 파일별 SHA를 대조하고 **받은 원본 byte 그대로** 보존했다.
원시 ZIP/명령 로그·인증정보·환경 출력·OTLP/JFR/trace 본문은 받거나 저장하지 않았다.
CI artifact는7일 보존이며 Git에는 검토한 안전 summary만 둔다.

[종합 대조](completion-verification-summary.json)는 source12개·runtime9개·smoke7개·게시/정리와 #108 Open을 확인했다.
활성 dev values/profile·인프라 선언과 unarmed profile3/rollback 후보는 그대로다.
이번 단계에서 live Pod UID/Argo·SQL/Redis freshness는 재조회하지 않았으므로 실제 health/관측 회복을 새로 인증하지 않는다.
기존 보존 FAIL·과거7span 소실·SDK loss/capacity UNKNOWN은 보존한다. 예상 밖 CI 실패는 없었다.

다음은 [실제 gate 전 준비 순서](../../../PHASE7_GUARD_IMAGE_PUBLICATION_PLAN.md#게시-이후-실제-gate-전-준비)다.
현재 profile2 target을 유지한 후보/VM 검증과 안전한 결과 수집을 먼저 준비하고, 별도 권한/Argo 적용 범위에서
실제 인증/exec·missing/stale/UID 차단과 같은 Pod 유지를 확인한다. #108은 그 전까지 닫지 않는다.
실제 GKE 적용·profile3/runner·idle/5VU·고부하로 바로 넘어가지 않는다.
기록은 로컬 task commit으로 보관하며 문서만의 독립 PR은 만들지 않는다.

문서 링크1,451개/실패0·staged/history Gitleaks(이력346 commits)·diff 공백 검사를 통과했다.
이번 기록은 미푸시이므로 새 문서 commit의 PR CI/GitGuardian 검사는 미실행이다.
