# 새 진단 values 준비 — 2026-10-14

구현 PR #102의 develop 병합 `9259063a33d5a211c6c20bf47b68007a68449a28`을 확인했다.
[게시 검증된 새 이미지](../ci-publication-38269001485/README.md)의 profile과 dev backend image를 같은 변경 단위로 준비한다.
VM Helm/회귀 검증과 별도 values PR은 준비 중이다. 실제 배포·VM 실제 runner 교체·idle/5VU·부하는 미실행이다.

## 복구 기준

[기존 request ON profile](rollback-request-profile.json)과 [복구 revision·SHA·대상 경로](rollback-summary.json)를 보존한다.
기존 image는 `f587c2b3…`, request ON과 tracing ON을 유지하는 복구이며 과거 request OFF rollback과 구분한다.
복구는 새 values 변경을 GitOps에서 되돌리거나 baseline revision의 두 대상 파일을 함께 복원하는 변경으로 준비한다.
원래 tools rollback lock은 변경하지 않는다. 이 기록은 Git 선언 기준이며 실제 live 상태 재검증은 아니다.
