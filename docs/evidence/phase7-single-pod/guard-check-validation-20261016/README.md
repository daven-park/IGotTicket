# Profile2 guard 후보·안전 수집기 준비/VM 검증 — 2026-10-16

사용자 후속 진행 수락 범위인 현재 profile2 검증 후보·안전 수집기 구현·기존 VM 검증을 완료했다.
구현 commit은 `f7b17c5`, UTC 실패 시각 보완은 `24b77d4`다. [원래 계획](../../../PHASE7_GUARD_IMAGE_PUBLICATION_PLAN.md#게시-이후-실제-gate-전-준비)의
준비 단계이며 실제 AppProject/RBAC/Application/Job 적용·Argo Sync·profile3/runner 변경·계정/부하는 실행하지 않았다.

## 구현과 검증 경계

- [수집기/사용 계약](../../../../scripts/load/PHASE7_GUARD_CHECK.md): 실제 baseline 읽기와 향후 operation 관측을 분리했다.
  이미지 pull·스케줄링·권한·deadline·OOM, guard 코드·비정상 JSON, API/identity/마지막 fence 실패를 고정 분류로 기록한다.
  실행 revision/시작 시각·Job/Pod UID/owner/image/target·exit를 대조해 과거 결과를 현재 성공으로 사용하지 않는다.
  첫 구체 실패와 이후 분류·부분 근거를 보존하고 최상위 관측 성공과 실제 배포 차단을 구분한다.
- [unarmed 후보](../../../../deploy/candidates/phase7-guard-check/README.md): 현재 backend/profile2 target과
  게시 guard digest를 고정했다. binding/revision이 미준비여서 render/실행 준비가 차단된다.
  Project는 네 kind만 허용하는 앞선 후보와 같고, Application은 검토할 별도 검증 commit·retry0를 요구한다.
  이 후보를 활성 values 경로에 적용하지 않았다.
- 실제 negative binding/test commit·권한 변경은 아직 만들지 않았다. 음성 자료를 실제 receipt나 CI positive PASS로
  사용하지 않으며, 후속 검증 source는 별도 검토/수락 전환 대상이다. profile3 후보·rollback은 유지한다.

## 실제 사전/종료 읽기

[수정 후 baseline](baseline-verified-summary.json)과 [종료 baseline](baseline-post-summary.json),
[전후 대조](baseline-comparison-summary.json)는 다음을 확인했다.

- `virtual-room-dev`, `echo-dev` 모두 develop `dee1f97` Synced/Healthy.
- Argo server image `quay.io/argoproj/argocd:v3.5.3`; backend replica1.
- backend Pod UID `3e39790e-aea6-40df-892c-357670a7de33` 유지, backend/Collector Ready·restart0·직전 OOM 없음.
- 기존 profile2 image·Deployment/Pod spec hash·Project·Application source/policy와 namespace NetworkPolicy 목록 유지.
  해당 namespace의 NetworkPolicy 목록은 이번 읽기에서0개다. 다른 namespace/VPC의 방화벽 부재를 뜻하지 않는다.
- Project의 guard 네 kind는 아직 허용 전이고 Application retry limit은3이다. 실제 변경하지 않았다.

Mac은 승인된 GKE 읽기 예외 경로만 사용했다. Secret·backend/Collector 로그·trace 본문·SQL/Redis 지표를 조회하지 않았다.
따라서 실제 trace coverage/producer 회복이나 DB/Redis freshness를 이 결과로 새롭게 인증하지 않는다.

## 최초 준비 실패와 원인·보완

| 순서 | 실제 실패 | 확정한 원인·보완 |
| --- | --- | --- |
| VM 상태 shell 준비 | [종료1](initial-control-failure-summary.json) | zsh에서 괄호를 가진 format 값을 인용하지 않아 gcloud 시작 전 실패. 이후 subprocess argv로 조회해 RUNNING 확인 |
| 첫 baseline | [command_failed](baseline-first-summary.json) | 지원하지 않는 `kubectl get --limit` 사용. [CLI 재현](baseline-first-failure-review.json)으로 원인을 확인하고 지원되는 chunk-size와 별도 크기/continuation 검사 사용 |
| 두 번째 baseline | [contract 실패](baseline-second-summary.json) | [고정 함수/줄 진단](baseline-diagnosis-summary.json)으로 Argo container name 가정을 좁힘. [실제 이름](baseline-container-review.json)은 `server`; 승인한 두 이름만 허용하도록 보완 |
| 세 번째 baseline | [backend_count 분류](baseline-final-summary.json) | Pod용 label selector를 Deployment metadata에 적용한 준비 오류. [실제 Deployment](baseline-deployment-review.json)는 replica1이며 label은 Pod template에 있음. 고정 Deployment 이름 조회·selector 검증으로 보완 |

마지막 backend_count는 실제 Pod 부족/증설 필요를 발견한 기록이 아니다. 수집기 가정을 수정한 뒤 사전/종료 읽기가 통과했다.
모든 실패 원문·stderr·env는 저장하지 않았고 고정 분류/종료 코드·기록된 길이·안전한 읽기 근거만 보존했다.
초기 CLI 실패에는 UTC 필드가 빠져 있었다. 최종 보완으로 이후 CLI 성공/실패 모두 UTC를 기록하며, 과거 실패 시각은 소급 생성하지 않았다.
현재 테스트 fixture가 실제 container name·named Deployment와 label 차이를 포함하므로 같은 가정의 회귀를 확인한다.

## 기존 VM 검증

| 소스 단계 | focused / 전체 | 결과·목적 |
| --- | --- | --- |
| [v1](vm-validation-v1-summary.json) | 17 / 344 | 최초 수집기·unarmed Helm/기존 렌더링 대조 PASS |
| [v2](vm-validation-v2-summary.json) | 21 / 348 | Job 실행 계약·실행 image digest·Deployment 변화·첫 실패 보존 보강 PASS |
| [v3](vm-validation-v3-summary.json) | 22 / 349 | Pod 종료 시각·digest 필수/CLI 부분 실패·성공 diagnostic 보완 PASS |
| [v4](vm-validation-v4-summary.json) | 23 / 350 | 별도 검증 Application/Project 후보 포함 PASS |
| [최종 v5](vm-validation-v5-summary.json) | **23 / 350** | CLI 실패의 UTC 시각 보완. 실패0·오류0·skip0 |

Mac에서는 Python syntax parse·문서 링크/보안 같은 정적 검사만 했다. mock HTTP·Helm·전체 회귀는 기존 VM에서 실행했다.
새 source/config 보강에 따라 검증을 반복했으며 최종 결과는 v5다. VM 검증의 synthetic binding은
private sandbox에서만 만들고 finally에서 제거했다. 실제 receipt/negative fixture를 Git에 생성하지 않았다.

검사한 사례는 정상·만료 guard, stale operation, Job/Pod 교체와 다른 owner/image/target/exit,
image pull·container config·scheduling·RBAC·deadline·OOM, JSON 중복 key/비정상 숫자/크기·canary 비노출,
API timeout·출력 덮어쓰기/symlink 거부·같은 Pod인 채 Deployment가 바뀐 경우다.
실제 GKE 인증/exec나 Argo hook을 VM fixture로 통과했다고 기록하지 않는다.

[VM source manifest](vm-source-manifest.json)는 전송307파일의 byte SHA와 archive SHA를 보존한다.
[최종 소스 대조](source-verification-summary.json)는 비문서300파일과 변경6개 구현/config의 VM byte·Git blob 일치를 확인했다.
source manifest는 archive 당시 문서7개의 SHA도 포함한다. 이후 추가한 설명/실행 기록을 VM 테스트 소스로 가장하지 않는다.
안전 manifest의 SHA는 credential이 아니며 원본 archive·원시 test 출력/trace/token은 Git에 넣지 않았다.

## 종료·남은 절차

[VM 사전](vm-before-summary.json)·[중간 종료](vm-after-summary.json)·[최종 종료](vm-final-summary.json)는 worker0·기존 runner18개 SHA/inode와
private backup 전체 SHA/identity를 유지했다. 공유 Collector 바이너리도 같고 Docker/socket/containerd는 계속 inactive다.
기존 RUNNING VM을 사용했고 새 VM/Docker를 시작하거나 기존 VM을 임의 중지하지 않았다.
다섯 번의 소유 source 디렉터리는 각 finally에서 제거했다.

활성 dev values/profile·chart 기본값·기존 workflow/infra 선언과 게시 guard 모듈은 변경하지 않았다.
새 PR/push·실제 권한/Sync·Pod/runner 교체·부하는 미실행이다. #108 Open·원래 FAIL·과거 소실/SDK loss·capacity UNKNOWN은 유지한다.
다음 제안은 **구현 push/Draft PR·정확한 head CI 검토**이며, 이후 별도 검증 commit/권한·Argo의 구체 적용 범위를 제시한다.
실제 full sync 전에는 현재 상태 재확인·fresh receipt와 TTL·Pod 유지·실패 회수/되돌림 조건을 다시 만족해야 한다.

최종 문서 링크1,491개/실패0·staged/history Gitleaks(이력349 commits)·diff 공백 검사를 통과했다.
이번 구현/기록은 미푸시이므로 새 head의 PR CI/GitGuardian는 미실행이다.
