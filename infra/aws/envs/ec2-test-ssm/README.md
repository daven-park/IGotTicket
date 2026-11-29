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

## EC2-SPLIT-02F 첫 앱 검증

[SSM 전용 수락 기준](../../../../docs/AWS_EC2_TEST_SPEC.md#ec2-split-02f-ssm-전용-첫-앱-설치-수락-기준)을 `fc243db`에서 기록한 뒤 테스트를 `97ead78`에 작성했다. [원격 red](https://github.com/daven-park/virtual_room_test/actions/runs/46277392694)에서 원격 develop `25075c7f7604c3107c4792f9aa020bdf0bd2c569`의 두 이미지가 빌드됐고 전용 실행 역할 수임은 성공했다. 호스트 역할에 전송 경로의 읽기 권한이 없어 전송 gate는 실패했다. 빌드 검증용 아카이브는 해당 runner에만 머물렀다.

후속 승인된 일회성 전송은 SHA 및 실행 ID가 포함된 S3 키 한 개에 한정한다. 이 객체는 같은 테스트 버킷을 사용하고 state/lock 경로와 분리한다. 기존 실행 역할의 해당 버킷 정책 권한을 확인하고, 25분 만료를 적용한 업로드·소유 버전 삭제와 대상 EC2 인스턴스 역할의 다운로드만 일시 허용한다. 호스트는 AWS 읽기 결과와 IMDSv2 instance ID, 아카이브 SHA-256, 두 이미지 ID를 확인한다. 두 앱 포트는 루프백에 게시하고 데이터 서비스 포트 게시를 사용하지 않는다. 기존 공개 HTTPS 게이트 및 운영 배포 helper의 변경은 없다.

[첫 적용 시도](https://github.com/daven-park/virtual_room_test/actions/runs/46278171413)에서 아카이브 SHA-256을 SSM 호스트에서 확인한 뒤 이미지 로드·신원 검사 단계에서 실패했다. 앱 기동과 Flyway 이전 단계에서 중단했다. 해당 객체 버전의 삭제 API는 성공했고 기존 TLS-only 버킷 정책은 readback으로 확인했다. 버전 목록을 통한 삭제 확인은 미확인이다.

첫 설치 경로는 이전 앱 컨테이너와 이미지 이력이 없는 상태를 전제로 한다. 이전 develop 후보 `ea2d189d72401c2ad1333d05b176b11b88023f93`와 승인 SHA의 backend·frontend 트리는 동일하다. 이 비교로 마이그레이션 차이가 없음을 확인했으며 이전 후보 테스트 전용 이미지 실행과 앱 복귀 리허설의 증거는 별도로 필요하다.

[재시도](https://github.com/daven-park/virtual_room_test/actions/runs/46278662783)에서는 runner의 이미지 저장소 식별자와 아카이브 안의 OCI 설정 SHA-256을 구분해 검증했다. SSM에서 아카이브와 두 이미지 설정 digest가 일치했다. Flyway V1–V7의 원본 checksum과 성공 결과, 루프백 backend/frontend health, 두 개발 계정 삭제 및 로그인 거부가 통과했다. 합성 사용자 1명으로 가입·로그인·대기열/SSE·예매/취소 2회·로그아웃을 검증하고 계정과 예매를 정리했다. 합성 공연 2개와 32석은 검증용으로 유지한다.

| 설치 근거 | 결과 |
| --- | --- |
| 소스 SHA | `25075c7f7604c3107c4792f9aa020bdf0bd2c569` |
| Backend 설정 digest | `sha256:95cb1a909f2fbcf63307702d4aa9a749d6e2c0f86ac8a9a1b14d3fc2941e2780` |
| Frontend 설정 digest | `sha256:23b00333cb1a9f850a262011c8e7e0f37e41b4d9ab519ccef08077afde35013c` |
| 전송 아카이브 SHA-256 | `60f4ebecdb7a09bc538cb909b6f8b557d6db2c9dac7c389b06e04aeda9923176` |
| 데이터 보존과 복원 | 두 데이터 컨테이너 ID와 암호화 볼륨 유지, 비공개 25,627바이트 백업을 임시 DB로 복원해 테이블 5개와 Flyway 이력 대조, 임시 DB 삭제 |

백업은 테스트 EC2의 암호화 데이터 볼륨에만 있다. 기존 앱 이미지 복귀, 공개 HTTPS 브라우저 및 부하는 미실행이다. 새 유료 인프라와 만료 변경은 없다.

두 아카이브의 버전 목록 readback에는 기존 실행 역할의 기본 권한이 부족했다. 최초 readback workflow는 YAML 파싱 단계에서 중단됐다. [수정 후 정리 검증](https://github.com/daven-park/virtual_room_test/actions/runs/46279578447)에서 두 객체 키의 버전과 삭제 마커가 각각 0개임을 확인했다. 해당 두 키의 전체 prefix와 실행 세션에 한정한 목록 권한을 회수하고 기존 TLS-only 정책을 다시 읽어 확인했다. 이번 일회성 workflow를 비활성화했다.

## EC2-SPLIT-02G 앱 이미지 교체와 복귀

[복귀 수락 기준](../../../../docs/AWS_EC2_TEST_SPEC.md#ec2-split-02g-ssm-전용-이미지-교체와-복귀) `fcd7ca0` 이후 테스트 `2fce98d`를 작성했다. [원격 red](https://github.com/daven-park/virtual_room_test/actions/runs/46281019661)는 아직 복귀 코드가 없어 실패했다. 원격 테스트는 정상 후보에서 검증 후 실패 주입, 후보 기동 실패, 원래 앱 복귀 실패의 세 경로를 평가한다.

이 리허설은 동일한 backend/frontend 소스 트리의 이전 SHA를 별도로 빌드한다. 후보 두 이미지의 설정 digest와 출처 label을 확인하고 기존 SSM 프로젝트의 두 앱 서비스만 후보로 교체한다. 두 후보가 healthy이고 데이터가 보존된 뒤 시험 스크립트에서만 실패를 반환한다. 원래 Compose 파일에 따라 두 앱을 다시 기동하고 앱 이미지·컨테이너 ID, 루프백 health, Flyway, fixture와 데이터 컨테이너를 대조한다.

[첫 실행](https://github.com/daven-park/virtual_room_test/actions/runs/46281304969)에서 원격 테스트와 후보 빌드는 통과했다. 만료값을 승인 기록과 정확히 일치시키는 조건에서 전송 전에 중단했다. 수정은 최초 자원 적용 시 사용한 1초 미만의 정밀도 비교를 재사용한다.

[재시도 원격 실행](https://github.com/daven-park/virtual_room_test/actions/runs/46281632508)에서 계약 테스트와 실제 SSM 리허설을 통과했다. 기존 앱의 전체 SHA는 `25075c7f7604c3107c4792f9aa020bdf0bd2c569`, 별도 빌드한 후보의 전체 SHA는 `ea2d189d72401c2ad1333d05b176b11b88023f93`이다. 두 소스의 backend 및 frontend 트리가 각각 일치했고 후보 이미지 설정 digest는 기존 쌍과 모두 달랐다.

| 단계 | Backend 컨테이너 ID 앞 12자리 | Frontend 컨테이너 ID 앞 12자리 | 결과 |
| --- | --- | --- | --- |
| 시작 | `7c912db405c8` | `9f9697a67702` | 첫 설치의 develop 이미지 쌍과 루프백 health 확인 |
| 후보 교체 | `7265c962ad91` | `a8b9d7034ff6` | 후보 이미지 두 개로 교체, 루프백 health 통과 후 고정 실패 주입 |
| 복귀 | `b7e1faef7f316` | `41185653910a` | 원래 develop 이미지 두 개로 재기동, 루프백 health 통과 |

- 후보 backend 설정 digest `sha256:49a8120df80bd25b2b3766c39661fc1cb438239a65d69108ab0b9f92d9e2b80d`
- 후보 frontend 설정 digest `sha256:7992408b02bbbca31ae588953eb4e004a490a3b5461949952734026985ba312c`
- 전송 아카이브 SHA-256 `45942ffd733861dda78717a874437a47b82c58ce23f5e62f76d63b4db98858fd`

세 단계에서 Flyway V1–V7 checksum, 다섯 테이블의 지문, 합성 공연 2개와 가용 32석, PostgreSQL·Redis 컨테이너 및 암호화 볼륨이 보존됐다. 복귀 후 원래 두 앱의 loopback 게시 주소를 확인했고 후보 태그를 제거했다. 전송 키의 S3 버전 및 삭제 마커가 0개임을 읽어 확인했고 기존 TLS-only 정책을 복원했다. 일회성 workflow를 비활성화했다. Free 플랜, 예산과 기존 만료를 확인했다. 이번 결과는 동일한 애플리케이션 소스 트리에서 이미지 교체와 복귀를 입증한다. 스키마가 달라지는 릴리스, 공개 HTTPS 및 부하는 별도 검증 범위다.
