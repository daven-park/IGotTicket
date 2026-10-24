# bounded rollout 병합 전 준비

검토 선언 commit은 `5040f5519c7fa8b73d51d0276cbf7c45f145720a`다. [실제 VM 선언/실패/회귀](declaration/README.md)와 [Git object 대조](intent-git-verification-summary.json)로 chart 전체/dev values·Project/App·fixture byte를 연결했다. [게시 이미지](../bounded-image-publication-40095244884/README.md)를 사용하며, 정적 intent의 runtime binding은 NOT_VERIFIED다.

## 실제 준비와 pin

2026-10-24T13:05Z에 검토한 controller가 old85be의 source13/profile2/tools를 [고정 snapshot](pin/preparation-summary.json)으로 보존한 뒤 [prepare](pin/prepare-execution-summary.json)와 [same-target pin](pin/execution-summary.json)을 통과했다. Application은 같은 immutable `85be4ef5b81e3b70cd9ff166f8f31297c11ee389`·retry0이며 새 backend target을 아직 적용하지 않았다.

[독립 후속 읽기](pin/post-pin-observation.json)는13:08:11Z에 다음을 확인했다.

- backend UID `3fa0a5a4-b485-4c18-99db-1ee407d87a1e`·두 containerID 동일, Ready/restart0.
- virtual-room-dev와 echo-dev는85be에서 Synced/Healthy. echo는 develop/retry3을 유지한다.
- 새 이미지 rollout·계정/부하 시작 없음. CM/새 receipt/guarded Recreate는 아직 미실행이다.

[안전한 pin receipt](pin/receipt-summary.json)는 개인 경로를 제외하고 원래 private receipt SHA를 기록한 투영이다. 다른 JSON은 정제된 원본 bytes다. 원래 전체 제어 spec/config/개인 경로·로그/비밀값은 Git에 넣지 않았다. pin은 새 배포나 용량 PASS가 아니며, 사용자 병합 뒤 exact PR head/필수7개·merge/develop/선언을 대조하고 **새 실제 보존·독립 receipt**를 발급해야 한다.

현재 pin을 유지해 PR 병합보다 새 Pod 적용이 먼저 진행되는 것을 막는다. 성공한 rollout은 새 desired target을 유지하며, old source가 달라졌거나 UNKNOWN이면 자동 과거 revision 복원을 하지 않는다. [구체 적용/복구 절차](../../../PHASE7_BOUNDED_ROLLOUT_EXECUTION.md), [현재 실행 상태](../../../PHASE7_20261024_EXECUTION.md)를 따른다. 이 기록으로 전체 Phase7·C5·최신1000VU 검증을 완료했다고 쓰지 않는다.
