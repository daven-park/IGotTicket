# 실제 Argo guard 차단 검증·UID 접속 실패와 복구 (2026-10-17 KST)

사용자가 앞선 실행 범위를 수락해 Project/한 Pod exec 권한·검증 source·전체 Sync·종료 복구를 수행했다.
UTC 실행일은2026-10-16, 한국 날짜는2026-10-17이다. **전체 gate는 UID 단계 FAIL**이며 fresh 정상 검사는 미실행이다.
기준 develop `68461eb01481cc6e5f6561f76bcd9411b9de5368`, 로컬 준비 `3ce3f922e2b6f00e8eb144036fd0a0ab5149e6ab`였다.

## 실제 단계와 타임라인

| 단계 (UTC) | 관측·판정 | 근거 |
| --- | --- | --- |
| 16:34 사전/VM 준비 | 같은 backend Pod·두 앱 Synced/Healthy·worker0/runner18개·backup 유지 | [baseline](baseline-summary.json), [VM 전](vm-before-summary.json) |
| 16:34 VM 렌더링 | 누락 render 차단·guard5종 외 전체 byte 동일·같은 target/profile | [VM render](vm-render-summary.json) |
| 16:38:19 Project/Application 변경 | Project4종 허용, immutable missing revision/후보 values·retry0 | [첫 실행 단계/명령 metadata](missing-stale-execution-summary.json) |
| 16:38:23 missing | 새 comparedTo source/reconcile와 binding 누락 오류 연결, Job 없음·기존 Pod 유지 | [missing](missing-case-summary.json) |
| 16:38:26–45 stale operation | Argo Failed, guard exit2·`rollout_guard_expired`/binding 단계로 예상 차단 | [정확한 operation·Job/Pod·image/exit](stale-observation-summary.json) |
| 16:38:52–56 첫 복구 | Application/Project 전체 spec 복구·소유 hook5종 UID 삭제·동일 backend | [첫 recovery](recovery-summary.json) |
| 16:40:54–16:41:05 UID operation | Argo Failed, guard exit2·`rollout_guard_source`/source 단계, 내부 명령 exit1·stderr1168bytes·connection_failed | [UID 관측](uid-observation-summary.json) |
| 16:41:08 중단 | 예상 UID code에 도달하지 못해 FAIL. fresh 정상 case로 진행하지 않음 | [UID 실행/최초 실패](uid-execution-summary.json) |
| 16:41:10–15 두 번째 복구 | 원래 App/Project spec·소유 hook 정리·같은 Pod | [UID recovery](uid-recovery-summary.json) |
| 16:44 격리 VM 진단 | 같은 native kubectl의 timeout 유무에 따른 endpoint 선택 차이 재현 | [A/B/정리](isolated-reproduction-summary.json) |
| 16:46 최종 점검 | 두 앱 develop Synced/Healthy, 같은 Pod/Deployment·Argo/Project·정책·VM runner/backup 보존 | [최종 baseline](baseline-final-summary.json), [전체 비교](final-comparison-summary.json), [VM 후](vm-after-summary.json) |

관측기의 `passed=true`는 실행 identity·안전 근거·최종 fence 일관성이다. UID 차단 성공이나 전체 gate 성공이 아니다.
stale의 `rollout_guard_expired`와 뒤따른 `argo_unknown`을 함께 보존했고, UID에서도 첫 구체 실패와 뒤따른 Argo 지표를 지우지 않았다.

## 검증 source와 고정 조건

- missing은 위 develop 병합 SHA의 unarmed 후보다.
- [stale 준비](fixture-preparation-summary.json)는 검증한 과거 receipt의 원래 시각/TTL을 유지했다.
  [별도 validation ref](validation-push-summary.json) `0e48bbd2fd0be7eaf7db02a8aa000d3fb98e216e`로 게시했다.
- [UID 음성 fixture](uid-fixture-summary.json)는 schema/파생 identity가 일관된 다른 UID와 가짜 receipt hash를 사용했다.
  실제 영수증이 아니며 [별도 ref](uid-publication-summary.json) `7f7084447b227f80f97beebdd760f2ec708d3882`로 게시했다.
  [UID VM render](uid-vm-render-summary.json)도 전체 일반 리소스/profile 동일성을 통과했다.
- 두 ref는 develop/main에 병합하지 않고 재현 근거로 보존한다. 변경은 고정 binding 파일과 test marker2개다.
  각 commit의 Gitleaks를 통과했다. [원격 check 조회](validation-checks-summary.json)는 check0개였으므로
  validation ref에 PR CI/GitGuardian이 성공했다고 쓰지 않는다. 문서 브랜치 push/새 PR·이미지 게시는 하지 않았다.
- 게시한 guard의 digest는 실제 Job/Pod 관측과 같았다. backend image/profile·replica1·입장 정책은 바꾸지 않았다.
  두 case 종료 후 원래 Project의 네 kind 불허·Application develop/retry3/backoff를 복구했다.

## 원인과 확인 한계

직접 실패는 guard 내부 `kubectl`의 접속 실패다. RBAC 거부·DB/Redis 오류·Pod 용량 실패로 집계하지 않는다.
현재 [InClusterSource](../../../../scripts/load/phase7-rollout-guard.py)는 빈 kubeconfig와 projected identity에
`--request-timeout=3s`를 사용한다. 동일 SHA의 v1.35.9 바이너리로 아래를 격리 재현했다.

| 가짜 ServiceAccount 파일은 모두 readable | localhost:8080 선택 | 가짜 in-cluster 주소 선택 | exit |
| --- | --- | --- | --- |
| 현재 guard와 같은 timeout 옵션 있음 | true | false | 1 |
| timeout 옵션 없음 | false | true | 1 |

네트워크 none의 컨테이너에서 의도적으로 listener가 없는 주소를 사용했다. 따라서 두 exit1은 API 성공을 뜻하지 않는다.
이 재현의 PASS는 **client endpoint 선택 차이**와 fake 자료 가독성·소유 자료/daemon 정리 확인이다.
실제 kubeconfig/ADC/클러스터 토큰은 사용하거나 VM으로 복사하지 않았다. 원래 실패 Pod는 계획대로 안전 근거 회수 후 정리했으며
원래 subprocess stderr/접속 endpoint 원문은 남기지 않았다. 원래 출력에서 localhost를 직접 관측한 것처럼 소급 기록하지 않는다.

[버전 소스 대조](upstream-source-review-summary.json)에서 client-go의
[merged loader](https://github.com/kubernetes/client-go/blob/v0.35.9/tools/clientcmd/merged_client_builder.go)와
[IsDefaultConfig/DeepEqual](https://github.com/kubernetes/client-go/blob/v0.35.9/tools/clientcmd/loader.go)을 확인했다.
Timeout이 기본 rest.Config와의 동일성 판단을 바꿔 in-cluster fallback 전에 merged config를 반환하는 명령 구성 결함을 확인했다.
[Kubernetes 공식 이슈 #93474](https://github.com/kubernetes/kubernetes/issues/93474)의 재현과도 일치한다.
원래 클러스터의 모든 네트워크/권한 조건이 정상이라는 주장까지 확대하지 않는다. 실제 인증/exec 성공은 후속 gate다.

## 복구·보안·다음

[진단 사전 조건](reproduction-preflight-summary.json)에서 VM container 저장소0·Docker3서비스 inactive를 확인한 후에만
격리 진단용 daemon을 시작했다. 가짜 token/CA·일회용 인증서 개인키·바이너리를 VM private 디렉터리에서 사용했다.
종료 후 디렉터리/컨테이너0·Docker/docker.socket/containerd inactive를 확인했다. 공유 public base/cache는 임의 prune하지 않았다.
[범위 요약](scope-summary.json)에 실제 권한/Sync와 미실행 항목을 구분했다. 원시 stderr·본문·Secret/JWT·OTLP/JFR는 Git에 넣지 않았다.
전체350개 회귀를 재실행한 결과로 쓰지 않으며 이번 VM 검증은 Helm 대조와 native endpoint 진단2개다.

[버그 #116](https://github.com/daven-park/virtual_room_test/issues/116)을 생성하고 #108 본문에 연결·Open을 확인했다.
다음은 [client 보완 범위](../../../PHASE7_GUARD_LIVE_VALIDATION_PLAN.md#uid-실패-후-제안하는-client-보완) 검토다.
실제 client 수정·native 회귀·새 guard 이미지 검증/게시 전 UID 재실행이나 정상 case·profile3/runner·부하로 넘어가지 않는다.
원래 C4/C4R1 FAIL·1250VU 단독 원인/capacity UNKNOWN도 유지한다.
