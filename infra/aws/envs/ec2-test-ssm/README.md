# 임시 SSM 전용 테스트 EC2

[EC2-SPLIT-02E 명세](../../../../docs/AWS_EC2_TEST_SPEC.md#ec2-split-02e-임시-ssm-전용-호스트)에 따른 별도 Terraform root다. 공개 HTTPS 배포 root는 [ec2-test](../ec2-test/README.md)에 있다.

- Free 플랜·크레딧·만료, USD 10 예산, AL2023 소유자·아키텍처·Free Tier 적격, 선택 AZ의 offering을 AWS에서 확인한다. 별도 S3 버킷의 버전 관리·암호화·퍼블릭 액세스 차단·HTTPS 강제를 검증한 뒤 이 root의 state key와 lock만 사용한다.
- 새 테스트 실행 역할로 plan의 생성 목록, 태그, 인바운드 0개, 암호화 gp3 20+30 GiB와 EIP 한 개를 검토한 뒤 동일 plan을 적용한다. 호스트는 SSH 없이 SSM으로 관리한다. 비밀번호는 마운트된 EBS에서 생성하므로 배포 입력이나 state에 전달할 값이 없다.
- AWS의 인스턴스 상태, SSM Online, 메타데이터 설정, EIP·SG·볼륨 태그를 대조한다. 전용 대상에 한정한 SSM에서 `cloud-init status`, `findmnt --mountpoint /opt/virtual_room`, `systemctl is-active virtual-room-test-data.service`와 Compose 서비스 이름·health·포트 바인딩 수를 확인한다. 인증한 PostgreSQL 조회와 Redis PONG, 빈 public 스키마 여부만 정제해 기록한다.
- 종료 승인을 받으면 인벤토리의 전용 인스턴스, root/data EBS, EIP, VPC와 부속 네트워크, IAM 프로필과 역할, S3 state/lock/버전의 소유 관계를 먼저 대조한다. 중지는 컴퓨트만 멈추며 EBS와 EIP는 보존 비용이 남는다. 만료 태그는 종료 시점을 표시한다.

## 2026-11-29 서울 2b 적용

생성 전 Free 플랜은 ACTIVE, 잔여 크레딧은 USD 133.07, 만료는 2026-12-02 15:19:37 KST로 확인했다. 서울 공개 단가 `c7i-flex.large` USD 0.09576/시간, gp3 USD 0.0912/GiB·월, IPv4 USD 0.005/시간으로 만료까지 약 USD 6.8, 추가 예비비 USD 1을 포함해 약 USD 7.8로 추정했다. 중지 후 두 볼륨과 EIP를 보유하는 표준 단가 추정은 월 USD 8.21이다. [서울 리전 가격표](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonEC2/current/ap-northeast-2/index.csv) · [공인 IPv4 요금](https://aws.amazon.com/vpc/pricing/)

AWS OIDC 실행 역할은 전용 작업 브랜치와 제한 시간에만 수임할 수 있고 실제 적용 세션은 30분이었다. 생성 전 plan의 15개 주소를 확인했고 기존 자원 update/delete는 0건이었다. AWS 읽기에서 기존 호스트 2대의 running/SSM Online, 기존 VPC와 인스턴스 프로필을 대조했다. 실행 역할이 운영 인스턴스 중지·종료·속성 수정·SSM 명령에 암시적으로 거부되는 것도 확인했다. [적용 실행](https://github.com/daven-park/virtual_room_test/actions/runs/46274330356)

| 종료 확인 대상 | 식별자 |
| --- | --- |
| 인스턴스 | `i-0ffa726a155252f0c` |
| 암호화 root 20 GiB / data 30 GiB | `vol-022c0f7389603de35` / `vol-08add1ab34dc0dee1` |
| EIP | `eipalloc-0176467288bb2cee4` |
| VPC / subnet / security group | `vpc-08c575541345fca06` / `subnet-0fbcc088e09a1f50d` / `sg-04fe238979b1e335d` |
| route table / internet gateway | `rtb-07d9cb57058d7ece0` / `igw-04816422568c4e79d` |
| 전용 host IAM 역할·프로필 / 실행 역할 | `virtual-room-ec2-test-ssm` / `virtual-room-ec2-test-ssm-executor` |
| 비공개 state 버킷과 key | `vr-ec2-split02e-762108242355-apne2` / `virtual-room/aws-ec2-test-ssm/terraform.tfstate` |

인스턴스는 IMDSv2 hop 1과 EC2 키 페어 없음, 인바운드 0개와 TCP 443 아웃바운드로 확인했다. 만료 태그는 자동 중지를 예약하지 않는다. 별도 삭제 승인 시 state 버킷의 현재·이전 state/lock 버전을 포함하고, data volume의 `prevent_destroy`를 해제하기 전에 소유를 재확인한다.

인스턴스 상태 검사와 SSM Online 확인 후 제한된 실행 역할이 `AWS-RunShellScript`를 새 인스턴스에 한 번 실행했다. 전용 데이터 마운트, root 소유 600 비밀번호 파일, 공개 포트 없는 PostgreSQL·Redis 두 서비스의 healthy 상태, 인증된 PostgreSQL 조회에서 public 스키마 객체 0개, 인증된 Redis PONG을 확인했다. 공개 HTTPS, 첫 CD, 부하, 자원 삭제는 미실행이다.
