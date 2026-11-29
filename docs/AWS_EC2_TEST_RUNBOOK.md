# 테스트 EC2 승인과 검증 절차

Free 플랜의 임시 SSM 전용 구성을 선택한 경우 [별도 Terraform root](../infra/aws/envs/ec2-test-ssm/README.md)의 실행 절차를 사용한다.

[EC2-SPLIT-02 명세](AWS_EC2_TEST_SPEC.md)와 [테스트 EC2 선언](../infra/aws/envs/ec2-test/README.md)의 적용 절차다. 실제 인스턴스·주소·역할과 테스트 정책 등록은 적용 승인과 읽기 검증 이후에 진행한다.

## 승인에 필요한 선택

2026-11-29 기존 AWS 인증으로 서울 리전에서 실행 중인 EC2 2대와 SSM Online 노드 2대를 조회했고 `t3.medium`·`t3.large`의 리전 offering을 확인했다. 기존 호스트에는 명령을 보내지 않았다. 후속 가격 조회 시 해당 AWS CLI 세션이 만료되어 공개 AWS 가격표로 단가를 확인했다. 실제 선택 AZ의 capacity·quota, AMI, 현 계정의 크레딧·결제 플랜과 생성 권한은 재확인해야 한다.

| 서울 Linux On-Demand, USD | EC2 시간당 | gp3 월 | EIP 월 | 730시간 기준 월 |
| --- | ---: | ---: | ---: | ---: |
| 권장 최소 `t3.medium` x86 2 vCPU/4 GiB, root 20 GiB + data 30 GiB | 0.052 | 4.56 | 3.65 | **46.17** |
| 메모리 대안 `t3.large` x86 2 vCPU/8 GiB, root 20 GiB + data 50 GiB | 0.104 | 6.38 | 3.65 | **85.95** |
| 최소안에서 월 80시간만 실행, EIP와 디스크 유지 | 0.052 | 4.56 | 3.65 | **12.37** |

gp3 기본 3,000 IOPS/125 MiB/s에서 USD 0.0912/GiB-month, EIP는 사용·유휴 모두 USD 0.005/시간이다. T3는 Standard CPU credit 설정으로 동작하므로 지속 실행에서는 credit 소진 후 CPU 처리량이 내려갈 수 있다. 2 GiB `t3.small`은 테스트 앱, DB, Redis, edge의 선언된 메모리 한도와 OS 여유를 동시에 제공하기 어렵다. 위 금액은 세금, 트래픽, 인증서·도메인·DNS, S3 버전·요청, ECR 저장/스캔, AMI/백업 스냅샷, 별도 부하 발생기의 비용과 크레딧을 제외한다. [AWS 서울 리전 SKU](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonEC2/current/ap-northeast-2/index.csv) · [AWS T3 사양](https://aws.amazon.com/ec2/instance-types/t3/) · [AWS 공개 IPv4](https://aws.amazon.com/vpc/pricing/) · [AWS EBS](https://aws.amazon.com/ebs/pricing/) · [AWS SSM](https://aws.amazon.com/systems-manager/pricing/)

승인할 입력은 다음과 같다.

1. 서울의 가용 AZ 하나, 크기·월 상한·실행 일정, 상태 버킷과 prefix별 권한, gp3 기본 사양, 전용 EIP 한 개 및 정리 기한. 버킷은 Block Public Access, 버전 관리, 기본 암호화, HTTPS 강제를 확인하고 test key와 lock 객체에만 접근을 부여한다. 기존 EKS state key를 사용하지 않는다.
2. 소유자와 digest가 확인된 amd64 Linux AMI. cloud-init, SSM Agent, AWS CLI v2, Docker Engine와 Compose v2, Python 3·boto3, openssl·util-linux·e2fsprogs가 필요하다. SSH listener 비활성화와 빈 Docker 상태를 확인한다. 기존 운영 AMI나 운영 데이터 스냅샷을 가져오지 않는다. AMI가 준비되지 않았으면 검토한 OS의 별도 이미지 준비와 임시 비용을 승인받는다.
3. 사용자가 관리할 테스트 FQDN과 DNS 변경권, EIP를 가리키는 단일 A 레코드, 인증서 발급/갱신 담당자, 브라우저와 독립 runner의 고정 IPv4 /32. 기존 운영 FQDN, proxy DNS, AAAA, 동적 주소 허용은 제외한다. 공개 신뢰 TLS 인증서를 DNS-01 또는 승인된 외부 발급으로 받고 full chain과 key를 준비한다. 443은 검토한 주소와 host 자체 EIP probe에 열고, AWS/Docker registry에 필요한 외부 TCP 443을 허용한다. 관리 접속은 SSM Session Manager로 한다.
4. Terraform 실행자는 이 root의 EC2·EIP·EBS·VPC·SG·instance profile 생성/삭제와 host role에 한정한 `iam:PassRole`을 별도로 받아야 한다. 관리자는 테스트 EC2 태그 또는 실제 instance ARN과 승인된 SSM 문서로 Session Manager/필요 시 Run Command를 제한한다. 이후 배포 활성화 시에는 별도 테스트 build OIDC와 deploy OIDC 역할에 두 ECR 저장소 또는 한 테스트 EC2만 허용한다. 현재 live 배포 역할을 재사용하지 않는다.
5. 승인한 test Parameter Store의 `/virtual-room/ec2-test/runtime`, `/virtual-room/ec2-test/tls-chain`, `/virtual-room/ec2-test/tls-key` 세 개를 SecureString으로 발급한다. runtime은 `POSTGRES_PASSWORD`, `REDIS_PASSWORD`, `JWT_SECRET`을 독립 난수 base64url 값으로 전달한다. 서로 다른 32바이트 이상의 무작위 입력으로 만들며 실제 값을 화면·로그·Terraform에 출력하지 않는다. 기본 `aws/ssm`으로 처리하는 후보이며, 4 KB를 넘는 PEM 또는 고객 관리 키 사용 시 tier·KMS 접근과 비용을 승인 단계에서 다시 검토한다. 새 ECR 두 개 또는 기존 immutable baseline 두 개를 고른다. 재사용 시 운영 복귀 digest 보존 및 test publish/pull 범위를 먼저 확인한다.

## 승인 후 첫 설치 확인

1. 전용 state를 초기화하기 전에 bucket/계정/AZ를 확인한다. 저장소의 mock 검증 SHA와 승인한 AMI·pg16/Redis7/Caddy2 digest를 고정한다. 변경 계획은 사용자와 검토하고 비밀이나 plan/state 원문을 Git에 넣지 않는다. 적용 후 테스트 EIP/태그·역할·SSM Online, A 레코드와 인증서를 대조한다. 정책 값은 Terraform output과 AWS 읽기 결과를 서로 확인한 뒤 후속 리뷰에서만 채운다.
2. 새 인스턴스의 SSM Session Manager에서 `systemctl is-active virtual-room-test.service opt-virtual_room.mount`, `findmnt --mountpoint /opt/virtual_room`을 확인한다. `docker compose --project-directory /opt/virtual_room -p virtual_room --env-file /opt/virtual_room/.env -f /opt/virtual_room/compose.test.yml ps --services --status running` 결과는 `postgres`, `redis` 두 개여야 한다. inspect는 이름·ID·health·Compose label만 형식 지정해 조회한다. host root와 data mount의 free space, 22/5432/6379/8080/5173 외부 비접근, 인증서 유효기간을 확인한다. PostgreSQL public의 relation/procedure/type 수가 각각 0이고 Flyway history와 앱 컨테이너가 없어야 한다. 앱 설치 전 TLS는 정상이고 edge `/health`는 502가 예상된다. 검토한 test client와 테스트 EC2 자체에서 모두 같은 A 레코드와 인증서로 연결한다.
3. 승인한 시점에만 [단계 1 계약](AWS_DEVELOP_CI_SPEC.md#ec2-split-01-실행-계약)의 `first_install` dispatch를 검토한다. 안전한 테스트 target pin과 GitHub 변수 입력을 별도 승인하고, 기존 live 자동화가 실험 중 새 교체를 시작하지 않게 조율한다. 최신 승인 develop SHA와 같은 실행의 두 ECR digest를 확인한다. 첫 설치 결과에 앱 image ID, DB·Redis ID 유지, local/public health 및 Flyway 성공 버전을 확인한다. 승인 source의 migration 목록과 실제 적용 순서·체크섬을 대조한다. 현재 기준 V1~V7 SQL 성공, V2 개발 seed 적용, BASELINE 0건이 기대값이다. 부분 실패 시 테스트 앱만 제거하고 DB 변경 이력을 보존한다. public schema가 비어 있지 않으면 first-install을 다시 실행하지 않는다.
4. `user@test.com`·`admin@test.com`은 V2의 알려진 합성 계정이다. 제한된 CIDR에서만 첫 설치하고 기능/부하 전에 해당 두 계정의 로그인 가능성을 제거한다. 비밀번호를 출력하지 말고 정확한 두 ID·email·role과 서비스 참조가 없는 것을 확인한 뒤 별도 승인한 transaction으로 삭제하거나 난수 자격 증명으로 교체한다. Flyway checksum과 마이그레이션 소스는 변경하지 않는다.

## 기능·복구 리허설

1. 승인한 test EC2에서만 [합성 공연 fixture](../scripts/aws/demo/seed.sql)를 `python3 scripts/aws/demo/operations.py seed --apply`로 생성한다. V2 고정 날짜 대신 미래 날짜의 Stage A/B와 16석씩을 사용한다. 기존 마커와 일치하고 재고가 맞아야 한다. 먼저 로컬에서 `python3 scripts/aws/demo/journey.py --output /opt/virtual_room/<private-run-directory>/journey.json --repeat-booking`으로 가입·로그인·SSE·READY·예매·취소·로그아웃을 순차 검증한다. approved HTTPS 브라우저에서도 별도 합성 계정으로 동일 흐름을 재현하고 SSE 실제 이벤트와 예매 전후 좌석 수를 기록한다. 브라우저는 임의 비밀번호와 고유 `example.invalid` 주소를 메모리에서 쓰고 인증 헤더·원본 응답·HAR는 보존하지 않는다.
2. 브라우저 fixture는 run ID, 계정 PK와 이메일 SHA-256만 private 소유 장부에 기록한다. 종료 시 해당 계정의 booking 취소, 좌석 원복, logout과 queue exit/snapshot 404를 확인한다. 승인한 단발 기능 fixture는 [journey의 소유 확인 cleanup](../scripts/aws/demo/journey.py)을 재사용하고 해당 PK·digest와 정확히 한 행만 정리한다. 런타임이 중단되면 장부를 보존해 같은 소유 범위만 확인한다. 공유 합성 공연과 부하 계정의 정리에는 [테스트 데이터 정책](PHASE6_TEST_DATA_POLICY.md)의 참조 및 7일 보존 기준을 적용한다. Redis 전체 초기화나 prefix 일괄 삭제는 피한다. 기초 기준선으로 공연별 재고와 waiting/active, 잔존 계정·예매 수만 보존한다.
3. 이미지 복귀는 첫 설치 이후의 승인 test-only SSM 작업이다. SHA·digest 쌍, 기존 앱 image ID, Postgres/Redis ID와 fixture 재고를 기록하고 쓰기 및 CD를 일시 중지한다. 이전 앱과 호환되는 승인 후보를 두 번째 release로 준비한다. 검토한 release helper의 테스트 전용 복사본을 초기화한 후, `remote_profile`·`ci_manifest`가 test를 확인하고 원래 `main`의 lock·deadline을 사용하는 경로에서만 fault를 주입한다. `wait_frontend`를 첫 호출에서만 고정 예외로 실패시키고 rollback 안에서의 호출은 원본으로 위임하면 앱 교체 뒤 복귀를 관찰할 수 있다. ECR 태그나 실제 개발 앱 이미지에 고장 설정을 게시하지 않는다. 실패와 함께 `recovery=rollback`, 이전 두 image ID, 원래 data container ID, local/public health, 동일 fixture 재고를 확인한다. 복귀가 불확실하면 쓰기를 재개하지 않는다. 복귀 뒤 fault 없는 승인 후보 실행은 별도 기록한다.
4. DB 복구는 test host의 별도 임시 DB에 연습한다. 작업 시간 동안 쓰기를 멈추고 backup/dump 디렉터리 700, dump 600, 충분한 디스크 여유를 확인한다. `python3 scripts/aws/demo/operations.py restore-check --apply --backup-directory /opt/virtual_room/<private-run-directory>`는 새 dump를 만들고 5개 테이블의 count/fingerprint 및 임시 DB 삭제를 확인한다. 추가로 리허설 대상 release의 `database.dump`를 `pg_restore --list`로 검사하고 별도 고유 `vr_restore_<uuid-hex>` DB를 `TEMPLATE template0`에서 만든 뒤 `pg_restore --exit-on-error --no-owner --no-privileges`로 복원한다. `ticketing` DB에는 연결을 전환하지 않는다. 주 DB와 복원 DB에서 승인한 해당 시점의 Flyway history·checksum, 테이블 카운트와 fixture/좌석 정합성을 대조하고 자신이 만든 임시 DB만 삭제한다. release backup 시점 이후 쓰기를 복원하면 유실될 수 있으므로 실제 교체는 별도 승인과 복원 시점·정합성 검토가 필요하다.
5. 최종 근거에는 각 단계 판정, SHA·digest, 정제된 보존/복구 결과만 남긴다. 비밀번호·토큰·세션 ID·비밀 조회 출력·dump는 Git/CI에 올리지 않는다.

## 부하 사전 점검과 종료

별도 승인된 AWS 발생기에서 다음 점검을 사용할 수 있다. 정책이 비어 있으면 닫히며 검토된 test origin, DNS의 단일 EIP, TLS와 두 GET만 확인한다.

```sh
python3 scripts/load/run-phase7-queue.py --preflight-ec2-origin "$REVIEWED_TEST_ORIGIN"
```

실제 실험은 별도 승인 후 [Phase 7 runner](../scripts/load/PHASE7_RUNNER.md)의 고정 입력으로 검토한다. `--execute-approved-ec2-stage`는 `ec2-test`, 5 VU, 검토된 test EIP의 직접 TLS, 고정 SHA·backend digest, 승인·비용 정보와 독립 observer를 요구한다. observer는 대상 EC2와 backend 컨테이너 신원을 확인하고 호환 필드 `pod_uid`에 backend 컨테이너의 고정 ID를 넣는다. 컨테이너 재시작/OOM·CPU·메모리, Hikari, DB/Redis, 대기열·fixture 재고 및 발생기 포화 상태의 실제 읽기를 제공해야 한다. EC2 observer의 배치·접근·정확성은 승인 단계에 남아 있다. 배포·스케일 변경은 실험 동안 동결하고 승인 만료·비정상 health·유실된 관측 또는 cleanup 이상이면 중단한다.

검증 종료 시 테스트 EC2를 멈추면 EC2 컴퓨트 과금은 멈춘다. 20+30 GiB gp3와 EIP를 월 내내 보존하면 기본 **USD 8.21/월**이 남고 보존 중인 별도 EBS snapshot·AMI, ECR 레이어, S3 state 이전 버전, DNS 및 로그는 각각 별도 과금될 수 있다. 폐기가 승인되면 test DNS·EIP, data EBS와 snapshot, AMI, 전용 ECR 이미지, Parameter Store 값, IAM 및 S3 state/이전 버전의 보존 기간과 소유권을 확인한다. 전용 data EBS의 파괴 방지는 승인 목록을 대조한 후에만 해제한다.
