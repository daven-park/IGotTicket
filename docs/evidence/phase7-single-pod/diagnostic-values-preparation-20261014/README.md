# 새 진단 values 준비·VM 검증 — 2026-10-14

구현 PR #102의 develop 병합 `9259063a33d5a211c6c20bf47b68007a68449a28`을 확인했다.
[게시 검증된 새 이미지](../ci-publication-38269001485/README.md)의 profile과 dev backend image를 함께 준비했다.
검증 commit `2340a71419b2efc9f9ab261a91d5f725fc3429b0`과 source/baseline archive SHA를 고정해 기존 load VM에서 실행했다.
이후 문서/근거 commit은 검증 commit과 구분한다. [Draft values PR #103](https://github.com/daven-park/virtual_room_test/pull/103)을 develop 대상으로 준비했으며 CI 결과는 PR checks를 따른다. 실제 배포·VM 실제 runner 교체·idle/5VU·부하는 미실행이다.

## 변경·검증 결과

- 활성 request profile의 image/backend source/JAR/image revision과 dev backend image만 변경한다. agent SHA와 request ON은 유지한다.
- VM Helm lint PASS, 렌더 객체9개에서 변경 경로는 backend container image1개다. replica1·Recreate와 request ON을 대조했다.
- 환경/profile·Helm·publisher 회귀33개 PASS, failure/error/skip0이다. backend95개·전체 VM167개는 source 불변을 확인해 선행 검증을 재사용한다.
- production namespace·replica2·tag-only·새 profile/이전 image 혼용·tracing OFF/request ON 조합5개를 거부했다.
- 이전 profile/values 두 파일을 함께 복원한 rollback 렌더는 baseline과 정확히 일치했다.
- VM worker0·Docker/socket/containerd inactive를 전후 확인했다. 이번 소유 archive2개 제거, 실제 runner 파일은 변경하지 않았다.
- Mac에서는 편집/Git·가벼운 정적 검사와 기존 GKE 읽기 관측 예외만 사용했다. 테스트/빌드/mock/부하는 VM 또는 기존 CI 근거다.

[실행 수치·SHA·gate](validation-summary.json), [source/기존 검증 재사용](source-verification.json),
[VM 초기 상태](vm-preflight.json), [정리·실제 runner source 대조](cleanup-runner-summary.json)를 따른다.
raw unittest 출력·렌더 YAML·SSH stderr·credentials·JAR/agent를 Git에 보관하지 않는다.

## 실제 dev의 복구 기준 확인

[Argo 읽기 점검](live-argo-read-summary.json)에서 develop `9259063` Synced/Healthy를 확인했다.
[backend 읽기 점검](live-backend-read-summary.json)에서 Pod1·기존 `f587c2b3…` image·기존 JAR/agent SHA·request ON,
backend/Collector Ready·restart0·HPA0·기존 CPU750m/768Mi limit을 확인했다. 새 image는 실제 dev에 아직 없다.
현재 Pod UID는 과거10-08 기록과 달라 이번에 관측한 UID를 기준으로 남긴다. 교체 시점/원인을 조사한 것은 아니며
이번 준비가 Pod를 교체했다고 해석하지 않는다. 앱 공개 API/Cloud SQL/Redis idle은 이번 점검에서 재검증하지 않았다.

[기존 request ON profile](rollback-request-profile.json)과 [복구 revision·SHA·대상 경로](rollback-summary.json)를 보존한다.
기존 image/request ON/tracing ON으로 복구하는 기준이며 과거 request OFF rollback과 구분한다.
GitOps에서 새 values 변경을 되돌리거나 baseline revision의 두 대상 파일을 함께 복원하는 변경을 준비한다.
원래 tools rollback lock은 그대로다. 복구 렌더 PASS이며 실제 rollback 적용은 미실행이다.

## 다음 적용·실행 gate

별도 Draft values PR 검토/CI 후 사용자 적용 승인/merge가 실제 Argo rollout 경계다. Recreate는 Pod UID 교체와 잠시 중단을 유발할 수 있다.
이후 실제 image/JAR/agent·request ON·replica/자원·Ready/restart/OOM·Argo revision/API를 확인해야 한다.
현재 VM 실제 runner는 기대12개 중3개 SHA만 일치하고 tracing 관련3개 파일이 없다. 실행 준비 PASS로 보지 않는다.
계정 전달/부하 전에 worker0·기존9개 source SHA/복구본을 보존하고 검증된12개 source를 반영해 handshake 전체 일치를 확인한다.
이번에는 실제 runner를 교체하거나 handshake worker를 실행하지 않았다.

그 다음 idle→별도 승인된5 VU tool gate다. GC/Lettuce 직접 관측과 저장 공간 운영 공백도 고부하 전 검토한다.
과거1,250 VU FAIL·#96 UNKNOWN·20MiB gate를 보존하고 이번 검증을 실제 회복 개선/최신 profile1,000 VU capacity PASS로 표현하지 않는다.
