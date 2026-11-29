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

## 2026-11-29 원격 증거

| 단계 | 정확한 소스 | 결과 |
| --- | --- | --- |
| 명세 | `421447c` | 수락 기준과 검증을 코드보다 먼저 커밋했다. |
| Red | `d28c3fb` | 새 helper 6개가 선언·bootstrap 파일·EC2 runner 인자 부재로 오류를 반환했다. Terraform root도 아직 없었다. 정제된 오류 artifact를 보존했다. [원격 red](https://github.com/daven-park/virtual_room_test/actions/runs/46262020639) |
| 첫 구현 | `5252030` | helper가 통과했다. mock plan에서 provider 계산값인 미지정 key pair와 inline ingress를 단언해 Terraform 검증이 실패했다. 두 부재 조건은 선언 검사로 옮겼다. [첫 구현 검증](https://github.com/daven-park/virtual_room_test/actions/runs/46262725432) |
| Green | `ced43a4` | helper 193개, Terraform validate 및 mock plan 2개, 합성 Compose/TLS가 통과했다. [초기 green](https://github.com/daven-park/virtual_room_test/actions/runs/46262839639) |
| 보강 Red | `358b0c3` | 기존 Phase 7 queue suite와 호스트 TLS 검사를 추가했다. 합성 인증서에 대한 OpenSSL 만료 검사가 hostname 검사 출력을 덮어 bootstrap helper가 실패했다. [TLS 보강 red](https://github.com/daven-park/virtual_room_test/actions/runs/46263063815) |
| 보강 Green | `e4020d3` | 만료·hostname 명령을 분리했다. helper 193개, 기존 queue runner 22개, Terraform fmt/init/validate와 mock plan 2개, 빈 public schema·반복 Compose에서 동일 data 컨테이너·합성 TLS/차단 경로 smoke를 통과했다. 두 정제 artifact의 테스트·저장 exit는 0이다. [원격 green](https://github.com/daven-park/virtual_room_test/actions/runs/46263200003) |

실제 AWS 부팅·EBS mount·SSM IAM·공개 DNS/TLS, 처음 앱 설치·기능·복구 및 발생기 observer는 [승인 후 절차](AWS_EC2_TEST_RUNBOOK.md)에 남아 있다.

## EC2-SPLIT-02E 임시 SSM 전용 호스트

Free 플랜의 단기 검증은 별도 Terraform root와 S3 state key를 사용한다. 승인 대상은 서울 2b 또는 2d의 Amazon 소유 Free Tier 적격 AL2023 x86_64와 `c7i-flex.large` 한 대, 암호화 gp3 root 20 GiB와 분리된 data 30 GiB, EIP 한 개다. VPC와 subnet을 별도로 만들고 인바운드 규칙은 0개, 아웃바운드는 TCP 443만 허용한다. 인스턴스는 IMDSv2 hop 1을 요구하고 key pair 없이 부팅한다. AWS 생성 전에 Free 플랜 상태, 크레딧과 만료 시각, 만료까지 USD 10 이하의 공개 단가 추정치를 확인한다. 만료 태그는 관리·종료 확인에 사용한다.

표준 AL2023에서 Docker와 디스크 도구를 준비한 뒤 검토한 전용 EBS가 장착돼야 Docker를 시작한다. 데이터 볼륨에만 임의의 독립 DB/Redis 비밀번호를 root 전용으로 보관하고 재시작에서 재사용한다. 이미지 digest를 고정하고 앱, 엣지, 공개 포트, 운영 DNS, TLS 파라미터에 의존하지 않는다. 호스트 역할은 SSM 등록·채널만 허용하며 실행 역할의 SSM 명령은 전용 인스턴스와 승인 문서에 제한한다.

원격 수락 확인은 `tests/temporary.tftest.hcl`에서 네트워크, 크기, 스토리지, 태그, host IAM, 허용 AZ 및 만료 입력을 검증하고 `scripts/ci/tests/ec2-ssm-compose-smoke.sh`에서 내장 health, 인증된 질의, 빈 PostgreSQL 스키마, 비밀번호 재사용과 공개 포트 부재를 검증한다. 실제 AWS 적용 후에는 EC2와 SSM 읽기 결과와 호스트의 정제된 상태를 대조한다. 기존 공개 HTTPS, GitHub CD, 실제 부하는 별도 실행 단계다.

- 명세 `ee25cb0` 다음의 테스트 `ea2717e`에서 Compose 파일과 Terraform root 부재로 두 새 검증이 실패했다. [원격 red](https://github.com/daven-park/virtual_room_test/actions/runs/46273620248)
- 구현 `5da6bac`에서 새 Terraform mock 2개와 Docker 데이터 smoke가 통과했다. 기존 공개 TLS root의 Terraform mock 2개와 합성 TLS smoke, 공통 helper 193개도 통과했다. [원격 green](https://github.com/daven-park/virtual_room_test/actions/runs/46273984718)

## EC2-SPLIT-02F SSM 전용 첫 앱 설치 수락 기준

| 기준 | 검증 |
| --- | --- |
| develop의 승인 전체 SHA를 확인한 GitHub-hosted amd64 빌드에서 두 이미지의 ID와 전송 아카이브 SHA-256을 계산한다. 프런트엔드 API origin은 `http://127.0.0.1:8080`이다. 테스트 전용 실행 역할과 호스트에서 검증한 전용 비공개 경로가 있어야 설치한다. | `EC2-SPLIT-02F exact build`, `EC2-SPLIT-02F transfer gate` |
| SSM 대상과 암호화 데이터 마운트, 비어 있는 첫 스키마, PostgreSQL·Redis 컨테이너와 전용 Compose 프로젝트를 검증한다. 앱 두 서비스만 기동하고 공개 인바운드를 추가하지 않는다. 기존 데이터 컨테이너 ID와 마운트를 비교하고 Flyway 결과와 localhost health를 확인한다. | `EC2-SPLIT-02F first-install acceptance` |
| 알려진 개발 seed 계정의 로그인 차단, 합성 공연·계정으로 가입·로그인·SSE·예매·취소·로그아웃과 소유 데이터 정리를 검증한다. 주 DB의 쓰기와 연결을 분리한 임시 복원 DB의 fingerprint를 대조한다. 승인한 호환 이전 이미지 쌍의 증거가 있어야 앱 복귀를 검증한다. | `EC2-SPLIT-02F loopback journey and recovery` |

02F의 SSM·루프백 검증 범위에는 공개 HTTPS 브라우저 및 부하 시험이 포함되지 않는다. 기능 검증에는 운영 환경 접근과 운영 데이터가 필요하지 않다. 설치 또는 복구 gate가 실패하면 실패 지점을 기록한다. 전송 권한 변경, 새 유료 리소스 추가, 기존 배포 workflow 전환은 별도 승인 사항이다.

## EC2-SPLIT-02G SSM 전용 이미지 교체와 복귀

| 수락 기준 | 검증 |
| --- | --- |
| 현재 develop은 02F의 설정 digest와 source label로 확인한다. GitHub-hosted runner에서 호환 이전 SHA의 amd64 backend/frontend를 빌드하고 아카이브 설정 digest를 확인한다. 후보 두 digest가 현재와 각각 달라야 한다. | `EC2-SPLIT-02G exact candidate` |
| SSM 한 대에서 Compose lock을 잡고 backend/frontend만 후보로 교체한다. 두 후보 컨테이너가 실제 새 ID로 시작하고 루프백 health를 통과한 뒤 고정 실패를 발생시킨다. 기존 Compose 설정으로 두 앱을 다시 기동하고 원래 이미지 쌍과 루프백 health를 확인한다. 후보 기동 중 오류에도 복귀를 시도한다. | `EC2-SPLIT-02G rollback contract`, `EC2-SPLIT-02G live rehearsal` |
| 데이터 컨테이너 ID·암호화 마운트, Flyway checksum과 합성 fixture 상태는 시작, 후보 기동, 복귀 후 비교한다. 전송은 승인된 전용 S3 객체 한 개와 SSM을 사용하고 객체 버전 및 임시 정책 제거를 검증한다. | `EC2-SPLIT-02G live rehearsal` |

두 앱 컨테이너 ID는 교체 및 복귀 전후 달라진다. 성공 판정은 처음의 두 앱 이미지 ID 복귀를 요구한다. 공개 HTTPS, 운영 리소스 및 실제 부하는 이 시험의 범위 밖이다.
