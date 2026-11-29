# 임시 SSM 전용 테스트 EC2

[EC2-SPLIT-02E 명세](../../../../docs/AWS_EC2_TEST_SPEC.md#ec2-split-02e-임시-ssm-전용-호스트)에 따른 별도 Terraform root다. 공개 HTTPS 배포 root는 [ec2-test](../ec2-test/README.md)에 있다.

- Free 플랜·크레딧·만료, USD 10 예산, AL2023 소유자·아키텍처·Free Tier 적격, 선택 AZ의 offering을 AWS에서 확인한다. 별도 S3 버킷의 버전 관리·암호화·퍼블릭 액세스 차단·HTTPS 강제를 검증한 뒤 이 root의 state key와 lock만 사용한다.
- 새 테스트 실행 역할로 plan의 생성 목록, 태그, 인바운드 0개, 암호화 gp3 20+30 GiB와 EIP 한 개를 검토한 뒤 동일 plan을 적용한다. 호스트는 SSH 없이 SSM으로 관리한다. 비밀번호는 마운트된 EBS에서 생성하므로 배포 입력이나 state에 전달할 값이 없다.
- AWS의 인스턴스 상태, SSM Online, 메타데이터 설정, EIP·SG·볼륨 태그를 대조한다. 전용 대상에 한정한 SSM에서 `cloud-init status`, `findmnt --mountpoint /opt/virtual_room`, `systemctl is-active virtual-room-test-data.service`와 Compose 서비스 이름·health·포트 바인딩 수를 확인한다. 인증한 PostgreSQL 조회와 Redis PONG, 빈 public 스키마 여부만 정제해 기록한다.
- 종료 승인을 받으면 인벤토리의 전용 인스턴스, root/data EBS, EIP, VPC와 부속 네트워크, IAM 프로필과 역할, S3 state/lock/버전의 소유 관계를 먼저 대조한다. 중지는 컴퓨트만 멈추며 EBS와 EIP는 보존 비용이 남는다. 만료 태그는 종료 시점을 표시한다.
