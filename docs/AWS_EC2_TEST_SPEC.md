# EC2-SPLIT-02 테스트 호스트 명세

[환경 분리 계획](AWS_EC2_ENVIRONMENT_SPLIT_PLAN.md)과 [첫 설치 계약](AWS_DEVELOP_CI_SPEC.md#ec2-split-01-실행-계약)에 이어 적용 전 후보를 만든다.

| ID | 수락 기준 | 자동 검증 |
| --- | --- | --- |
| EC2-SPLIT-02A | 서울 리전, 계정 allowlist, 전용 S3 state key/lock, VPC/subnet/SG/EIP/instance profile, 암호화한 독립 gp3 데이터 디스크를 사용한다. SSH·DB·Redis·앱 포트는 공개하지 않는다. ingress는 승인된 IPv4 단일 주소의 HTTPS와 자체 EIP probe만 허용한다. 인스턴스는 IMDSv2 hop 1, ECR pull과 테스트 전용 SecureString 읽기 및 SSM 관리 권한으로 제한한다. 실제 ID, 비밀값과 기존 state는 입력으로 복제하지 않는다. | `infra/aws/envs/ec2-test/tests/isolation.tftest.hcl`, `test_EC2_SPLIT_02A_state_and_identity` |
| EC2-SPLIT-02B | 고정된 빈 데이터 디스크의 실제 장치 ID를 확인해 초기화하고, mount를 검증한 후 DB와 Redis만 Compose project `virtual_room`으로 시작한다. 검토한 이미지 digest, 로컬 앱 health 포트, 운영 데이터와 다른 임의 시크릿, Flyway baseline OFF, TLS 인증서/키와 same-origin edge를 사용한다. 처음에는 public schema가 비어 있고 backend/frontend가 없어야 한다. 재실행은 기존 디스크·데이터를 보존한다. 부분 상태나 다른 파일시스템은 중단한다. | `test_EC2_SPLIT_02B_compose_and_https`, `test_EC2_SPLIT_02B_secret_validation_and_mount_guard`, Actions 합성 TLS·Compose smoke |
| EC2-SPLIT-02C | 부하 발생기에서 검토된 test 정책의 HTTPS origin·단일 DNS IP·TLS 및 두 health 경로를 확인한다. 다른 환경·DNS 변경·redirect를 거부한다. 실행 경로에서도 연결을 검토한 IP로 고정하고 TLS hostname 검증을 유지한다. 사전 점검은 credential/부하 없이 수행 가능하다. Phase 7의 기존 GKE gate와 local mock을 유지하며 EC2 후보는 별도 승인과 5 VU 단계만 지원한다. | `test_EC2_SPLIT_02C_preflight_rejects_other_target_or_unhealthy_edge`, `test_EC2_SPLIT_02C_transport_binds_tls_connection`, `test_EC2_SPLIT_02C_manifest_fails_closed` |
| EC2-SPLIT-02D | 첫 설치·실제 기능·이전 이미지 복귀·별도 DB 복원은 테스트 대상 승인 후 수행한다. 합성 fixture만 만들고 소유 범위와 정리 판정을 남긴다. 실험 승인과 의미 있는 회복 지표가 없으면 부하를 시작하지 않는다. | 수동 수락. 적용 전에 실행 절차, 접근, 비용 및 정리 조건을 검토한다. |

원격 red/green은 `validation/aws-ec2-split-02` push의 읽기 전용 Actions에서 실행한다.
AWS 인증, 실제 Terraform backend/plan/apply, 앱 이미지 게시 및 외부 부하는 실행하지 않는다.
