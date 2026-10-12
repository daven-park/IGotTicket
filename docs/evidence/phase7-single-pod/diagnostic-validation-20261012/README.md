# 고정 실패 코드·trace 회수 VM 검증 — 2026-10-12

## A 완료

- [backend 전체·bootJar](a-backend-summary.json): source0545460,95tests PASS, failure/error/skip0.
- [최종 Python 전체 회귀](a-python-summary.json): source46765ad,126tests PASS, failure/error/skip0.
  0545460의125개 중간 결과와 합산하지 않는다. backend 소스는 두 snapshot 사이 동일하다.
- JWT/controller503·Retry-After 유지, 타입 기반 고정 분류·cyclic/deep cause UNKNOWN,
  nonce OFF/invalid/clear·privacy·최초 stop 보존·late corroboration·timeout 분류를 검증했다.
- VM의 기존 Docker/socket/containerd inactive에서 테스트에만 시작하고 원래 상태로 복원했다.
  새 테스트 컨테이너3개 정리, 다른 자원 삭제 없음. VM RUNNING 유지.
- raw test/Gradle 출력은 메모리에서 폐기했다. JWT/계정/클라우드 부하·새 이미지/registry/배포/PR/push는 없다.
  현재 dev에는 새 FAILURE 소스가 미배포이며 과거FAIL/#96UNKNOWN을 변경하지 않는다.

B 검증은 A 완료 후 진행한다. [범위·gate](../../../PHASE7_DIAGNOSTIC_IMPLEMENTATION_PLAN.md)를 따른다.
