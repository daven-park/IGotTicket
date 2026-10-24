# Profile2 guard 검증 후보 — unarmed

[검증 계약·사용 순서](../../../scripts/load/PHASE7_GUARD_CHECK.md)를 따른다.
활성 values/profile/Pod를 변경한 파일이 아니며 apply/sync하지 않았다.

- `values.yaml`: 현재 profile2 + 게시 guard digest. fresh binding 부재로 render FAIL이 정상이다.
- `contract.json`: baseline SHA/target·게시 근거, 실제 검증 revision/binding 미준비 상태.
- `application.json`: 검토할 별도 검증 commit을 요구하는 placeholder, retry0·prune false.
- `project-dev.yaml`: SA/Job/Role/RoleBinding 허용 후보. namespace/echo/종료 환경을 생성하지 않는다.

음성 fixture를 develop에 merge하거나 CI에서 확인한 positive receipt로 사용하지 않는다.
실제 권한/Argo 변경·fresh trace 회수·full sync는 후속 실행 범위다. profile3 후보/rollback은 별개다.

2026-10-24 수정 guard [게시40088977896](../../../docs/evidence/phase7-single-pod/guard-ci-publication-40088977896/README.md)의 immutable digest/proof로 갱신했다. 이전 게시 이미지는 과거 근거로 보존하고 실제 UID/fresh 재검증은 새 기준을 사용한다.
