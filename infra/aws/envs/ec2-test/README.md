# 테스트 EC2 Terraform

[EC2-SPLIT-02 명세](../../../../docs/AWS_EC2_TEST_SPEC.md)와 [실행 절차](../../../../docs/AWS_EC2_TEST_RUNBOOK.md)를 따른다.
이 root의 검증은 backend 비활성화, mock AWS provider, 합성 Compose/TLS smoke로 진행한다.

- 전용 S3 state key와 lockfile을 사용한다. 승인한 비공개 버전 관리 버킷과 접근 정책을 로컬 `backend.hcl`로 지정한다.
- 실제 값은 무시되는 `terraform.tfvars`에 보관한다. 계정, 서울 AZ, 검토한 AMI, test hostname, 승인된 client/runner의 IPv4 /32, ECR prefix, PostgreSQL 16·Redis 7·Caddy 2의 amd64 digest가 필수다. API나 GitHub 정책에 사용할 instance·EIP·IAM 식별자는 적용 후 읽기로 다시 확인한다.
- 데이터 디스크는 instance root와 수명주기를 분리한다. EBS 식별자를 NVMe 이름과 serial로 확인하고 새 디스크만 ext4로 초기화한다. mount가 없으면 Docker를 기동하지 않는다. 데이터 볼륨의 `prevent_destroy` 변경은 소유자와 승인한 폐기 단계에서 따로 검토한다.
- cloud-init은 코드·이미지 참조·parameter 이름만 전달한다. 상태나 user data에 시크릿 값을 두지 않는다. SSM에서 읽은 값은 전용 EBS의 private 파일에 쓰고 재부팅 시 재사용한다. 구성 변경 시 인스턴스 교체가 계획된다. 기존 EBS의 Compose/TLS/환경 설정은 자동 덮어쓰기를 거부하므로 교체·변경 전에 파일 변경과 유지할 데이터의 백업·복귀를 검토한다.
- host의 IAM은 EC2 SSM Agent, 검토한 두 ECR 저장소 pull, 테스트 Parameter Store 경로 세 개에 사용한다. ECR 생성·push 역할과 SSM CI 배포 권한은 이 root의 적용 범위 밖이다.

```sh
terraform -chdir=infra/aws/envs/ec2-test fmt -check -recursive
terraform -chdir=infra/aws/envs/ec2-test init -backend=false -input=false -lockfile=readonly
terraform -chdir=infra/aws/envs/ec2-test validate
terraform -chdir=infra/aws/envs/ec2-test test
```
