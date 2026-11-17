# 게시된 bounded 진단 이미지의 적용 절차

후속 현재 상태: [실제 선언 검증·병합 전 pin](evidence/phase7-single-pod/bounded-rollout-readiness-20261024/README.md)을 완료했다. 아래1~3의 준비는 PASS이며 새 rollout/부하는 아직 미실행이다. 최종 head 검사·사용자 병합 후4부터 실행한다.

이 문서는 [2026-10-24 실행 진입점](PHASE7_20261024_EXECUTION.md)의 실제 다음 변경을 고정한다. [게시 근거](evidence/phase7-single-pod/bounded-image-publication-40095244884/README.md)의 immutable image와 [최종 VM 회귀](evidence/phase7-single-pod/final-vm-validation-20261024/README.md)를 사용한다. 실제 적용 전 검토안이며, 병합·Sync·부하 완료를 뜻하지 않는다.

## 현재와 검토한 변경

| 항목 | 현재 실제 상태 / 적용할 선언 |
| --- | --- |
| Git 기준 | 현재 develop85be4ef, PR122의 최종 head/필수7개와 병합 SHA를 별도로 대조 |
| backend | 현재 profile2·Pod `virtual-room-dev-backend-5f94cc5bfb-nqrkz`, UID `3fa0a5a4-b485-4c18-99db-1ee407d87a1e`·Ready/restart0 |
| 새 image | 게시 sourceabeb779·backend26cb·JARa945f1af, image digest `sha256:058524b0ca3b1647aed3621bc928345d22c9e4d12e1a7dd75163bda197dac571` |
| 진단 설정 | numeric schema3/JFR chunk 보관 수정, 00/01 요청 고정 진단 capability. 모든 enter 오류/HTTP 진단은 유지하며 상세 trace만 opt-in 표본 |
| backend target | VM Helm 계산 `d816c629b2d8449808b6618ce72b530f29e061ecc75eeacd3473044363767a6c` |
| 외부 CM명 | `phase7-preservation-approved-d816c629b2d8-3fa0a5a4b485`, source 전체 UID를 별도 대조. 아직 생성하지 않음 |
| guard | 승인 이미지85be4ef/게시40088977896, source13·TTL300초/한 source Pod get/exec/read-only CM mount 유지 |
| 제어 선언 | [Project](../deploy/argocd/project-dev.yaml)의 SA/Role/RoleBinding/Job 네 kind 추가, [Application](../deploy/argocd/virtual-room-dev.yaml) retry0. echo/기존 source/destination 보존 |
| 유지 조건 | backend1/750m/768Mi, 입장 정책, Cloud SQL/Redis, production/main, VM scope/IAM·기존 runner는 이 배포 변경으로 늘리거나 바꾸지 않음 |

[dev values](../deploy/envs/dev/virtual-room-values.yaml), [profile](../deploy/helm/virtual-room/files/phase7-request-profile.json)의 실제 diff를 기준으로 한다. guard의 source/CM 필드는 backend target 입력에 포함되지 않아 CM명의 순환 hash가 없다. 후보 렌더의 실제 구조/target 검증과 현재 Pod identity를 다시 대조한다.

## 병합 전부터 적용까지

1. 최종 declaration을 VM에서 렌더해 target/CM명/승인 guard·RBAC·production/OFF 동일성을 검사한다. 최종 PR head의 필수7개를 확인한다. 기존 FAIL/cleanup/UNKNOWN은 별도 근거에 보존한다.
2. 검토한 controller가 old85be의 source13·profile2·tools bytes를 private snapshot으로 고정한다. 현재 checkout의 새 profile을 old Pod의 근거로 쓰지 않는다. 현재 old Pod/두 앱/Project/App spec·UID/resourceVersion·진행 operation 부재를 확인한다.
3. **병합 전에** Application targetRevision만 같은 immutable85be로 pin하고 retry0으로 제한한다. 같은 Pod/template·Ready/restart0·Synced/Healthy 확인 후 pin receipt를 fsync/reopen한다. 이 준비가 실패하면 PR을 적용 가능한 상태로 표시하지 않는다.
4. 사용자 병합 뒤 PR head/필수7개·merge SHA·origin/develop·검토한 chart/dev values의 byte SHA 전체를 대조한다. merge revision은 임의 placeholder로 채우지 않는다.
5. old source의 전체 known nonce/파일·Collector lifecycle/counter를 새 CLI 보존 한 번으로 회수하고 independent receipt를 재열어 검증한다. 과거 영수증·빈 trace·추론한0·시각 갱신은 허용하지 않는다.
6. 실제 binding만 담은 immutable CM을 operator가 create·UID/data/hash 재조회한다. 검토한 Project 네 kind와 App develop/retry0을 조건부 patch하고 full hook Sync 한 번을 회수한다. prune/force/selective Sync·자동 retry는 없다.
7. 같은 operation/App UID/startedAt/request·등록 hook UID·guard digest/exit0/target을 확인한다. guard 이후 old Pod가 Recreate로 사라지는 것과 guard의 source 최종 fence를 구분한다.
8. 새 Pod UID·image digest/JAR/agent/entrypoint/JRE·numeric3/JFR 실제 설정·Ready/restart0/OOM·앱/API·두 앱의 최신 revision을 확인하고 소유 hook/CM만 UID 조건으로 정리한다. 성공하면 새 desired target과 필요한 Project 권한을 유지한다.

controller의 운영 본체 SHA256은 `666cb8b2ae2f164262d482168bee88bd17652340ab286518c9436928163efdc2`이며 독립 정적 검토와 기존 VM mock20개를 통과했다. mock은 실제 rollout PASS가 아니다. 개인 실행 config/원래 제어 spec·receipt는 private0700에 보관하고 비밀값 없이 정제한 실행 결과만 Git에 반영한다.

실패하면 소유 operation의 최초 오류·guard 상태·관측/복구를 먼저 기록한다. old UID/template가 유지된 것이 확인될 때만 원래 immutable85be pin으로 제어를 복구한다. 새 source 또는 UNKNOWN에서는 develop 과거 revision 복원/guard OFF/direct apply/delete로 자동 rollback하지 않는다. 재시도·rollback에는 현재 source의 새 보존/receipt와 검토한 새 선언이 필요하다. [외부 binding의 신뢰/복구 계약](PHASE7_EXTERNAL_BINDING_PLAN.md)을 따른다.

## 적용 후 부하 순서

1. 최종 runner18개를 worker0에서 원자 설치·backup/hello SHA 확인한다. 새 Pod의 fresh preflight와 idle120초를 계정0/enter0으로 검증한다.
2. full5VU(별도 전용 계정5개)·warmup60초/측정300초/정리·회복을 실행해 전체 진단과 실제 lazy Collector counter를 확인한다.
3. 계정 준비 전에 같은 Collector/파일/counter의 실제 양수·accepted=sent·0/10/20초 안정 관측을 요구한다. 이는 SDK loss 무관측/원자적 freeze의 증명은 아니다.
4. 별도 bounded5VU·전체 요청 고정 진단/개별 표본 네 역할·실제 counter delta/unique span·파일/JFR budget·cleanup/회복을 확인한다. 전체 새 Pod의 sampled nonce union(이전 full5 포함)으로0-offset 보존·독립 재열기/C5를 검증한다. stage 시작 offset skip을 ACK로 쓰지 않는다.
5. 통과 뒤100→200→300→500→750→1000→1250→1500 중 한 단계씩 실행하고 매번 회복·보관·용량 수치를 검토한다. 첫 오류/지연·Pod/Redis/SQL·관측 문제에서 중단하며 숫자 전체를 미리 자동 입력하지 않는다. VU/RPS/READY/lifecycle 완료량을 구분한다.

모든 테스트/부하는 기존 VM, Mac은 편집/Git/원격 제어·기존 읽기 관측 예외를 사용한다. pool은 run별 정책으로 관리하고 계정 최소7일 보존·삭제 여부를 기록한다. JWT/CSV/setup_data·원시 로그/OTLP/JFR는 Git에 저장하지 않는다. 단일 Pod 측정과 원래 Phase7의 분산 안전성/다중 Pod·HPA/노드 비교는 별도 완료 조건이다.
