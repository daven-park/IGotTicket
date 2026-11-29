# 기존 AWS EC2에 검증된 앱 배포

2026-11-17 사용자가 리팩토링은 하위 에이전트에게 맡기고 AWS에 앱을 배포하도록 요청했다.
이 작업은 기존 EC2 baseline을 사용한다. EKS, RDS, ALB 생성이나 서버 사양 증가는 포함하지 않는다.
이전에는 GCP에서 운영과 실험을 수행했으며 그 구현과 근거는 [전환 기준](CLOUD_TRANSITION.md)에 따라 보존한다.
EC2 환경 분리의 첫 main 릴리스는 [별도 후보와 수락 기준](AWS_EC2_MAIN_RELEASE_CANDIDATE.md)을 따른다.

## 배포 기준

- 소스는 PR #140이 병합된 develop `6a410d7df1aba278d90e7502b4ce77e0dd743fb0`이다.
- 미검증 리팩토링 브랜치는 이번 배포에 포함하지 않는다.
- 기존 `ticketing-aws-baseline-app`의 Compose project, network, PostgreSQL과 Redis 볼륨을 유지한다.
- 기본 브랜치에는 PR #141로 수동 AWS 이미지 workflow와 검증기만 등록했다. main 앱 소스를 업그레이드한 것은 아니다.
- 이미 존재하는 GitHub OIDC 게시 역할을 사용하며 장기 AWS 키를 GitHub에 복사하지 않는다.
- frontend origin은 `http://43.200.227.2:5173`, API origin은 `http://43.200.227.2:8080`이다.
  이는 현재 HTTP baseline이며 TLS, 도메인 연결 완료를 의미하지 않는다.

## 실행과 데이터 보존

[EC2 배포 실행기](../scripts/aws/deploy-ec2-release.py)는 EC2에서 실행한다. Mac은 파일 편집과 SSM 제어만 담당한다.
manifest는 source, backend/frontend의 ECR digest, 검토한 이전 이미지와 origin을 고정한다.
기본 실행은 preflight이며 실제 변경에는 `--apply`가 필요하다. 이번 사용자 요청이 실제 앱 배포 범위다.

분리 후보의 CI 실행기는 helper와 [대상 정책](../scripts/aws/ec2_release_policy.py)을 같은 패키지로 전달한다. 현재 수동 릴리스의 manifest를 계속 읽으며, 새 helper를 직접 옮길 때는 두 파일을 같은 디렉터리에 둔다. 테스트 호스트 첫 설치와 기존 이미지 교체의 세부 게이트는 [분리 실행 계약](AWS_DEVELOP_CI_SPEC.md#ec2-split-01-실행-계약)을 따른다.

배포 전 기존 이미지와 Compose 설정, backend health, 디스크 여유를 확인한다.
서버 내부 전용 release 디렉터리는 700, manifest와 DB 백업은 600으로 저장한다.
DB dump는 EC2 밖으로 전송하거나 Git, CI artifact에 저장하지 않는다. 백업은 `pg_restore --list`로 형식을 확인하지만
실제 복원 훈련 완료로 기록하지 않는다. Docker registry 인증은 기존 Python boto3와 IMDSv2의 EC2 역할로 얻으며, 임시 Docker 설정 디렉터리에만 보관하고 제거한다. AWS CLI 추가 설치나 Mac 자격 증명 복사는 하지 않는다.

관측 시 기존 DB는 업무 테이블 5개가 모두 비어 있고 Flyway history가 없었다.
기존 V1과 동등한 컬럼, 길이, nullability, identity, timestamp와 제약을 읽기로 대조한다.
초기 전환은 검토한 schema fingerprint와 빈 테이블 조건을 다시 확인한 경우에만 허용한다.
한 번의 backend 기동에 `baseline-on-migrate=true`, `baseline-version=2`를 명시하여 기존 테이블을 기준으로 삼는다.
V1의 테이블 생성과 V2의 고정 개발 계정 seed는 실행하지 않고 V3의 재고 정합성 migration만 적용한다.
기동 성공 후 baseline을 false로 돌려 backend를 재생성한다. Hibernate는 `validate`, SQL init은 `never`로 고정한다.
기존 schema가 다르거나 데이터가 생긴 경우 자동 baseline을 거부하며 별도 검토가 필요하다.

backend와 frontend만 `up --no-deps`로 교체한다. DB와 Redis 컨테이너를 재생성하거나 볼륨을 삭제하지 않는다.
중간 실패 시 이전 이미지를 명시한 override로 앱을 복구하고 실제 image ID와 양쪽 health를 확인한다.
V3, V4 등 적용된 migration과 Flyway history는 유지하므로 이미지 rollback은 DB를 과거 시점으로 되돌리는 작업이 아니다.
V4 이후 취소 이력과 새 예매가 같은 좌석에 남으면 과거 전체 seat_id UNIQUE를 데이터 삭제 없이 자동 복원할 수 없다.
과거 이미지의 새 schema 호환성은 별도 기능 확인으로 판단하며 health 응답만으로 전체 기능 호환을 주장하지 않는다.
백업을 자동 복원해 새 쓰기를 잃게 하지 않는다.

## 검증 기준과 남은 작업

[2026-11-17 실제 배포 결과](evidence/aws-ec2-release-20261117/README.md)를 확인했다. 최초 도구 누락 실패와 보완 후 성공을 함께 보존한다.

HTTPS 전환 후보는 frontend와 API가 동일한 canonical HTTPS origin일 때만 허용한다.
credentials, query, path와 port가 붙은 origin은 거부하고 DNS가 현재 EC2 IP만 가리키는지 확인한다.
Cloudflare 등 DNS proxy를 사용할 경우 이 직접 연결 계약과 다르므로 별도로 검토한다.
새 origin을 backend CORS에도 명시한다. 인증서와 edge 기동 확인 전에 새 HTTPS frontend를 배포하지 않는다.

- ECR digest로 pull하고 이미지 revision label이 고정 source와 같은지 확인한다.
- backend health UP, frontend health 200, 공개 공연 GET과 frontend origin의 CORS 허용을 확인한다.
- 실제 배포된 JavaScript asset에 검토한 API origin이 포함되는지 확인한다.
- 최종 컨테이너 image ID와 DB, Redis 컨테이너 ID 보존을 대조한다.
- 외부에서 화면과 API 응답을 확인한 뒤 완료로 기록한다. 이 확인은 전체 사용자 흐름 E2E나 부하 검증을 대신하지 않는다.

실제 실행 결과는 [진행 기록](PROGRESS.md)에 근거를 연결한다. 실행 전 문서나 후보 코드만으로 배포 성공을 기록하지 않는다.
기존 DB가 비어 있으므로 새 화면에 공연 목록이 비어 있을 수 있으며 기본 관리자 계정을 자동 생성하지 않는다.
TLS, 도메인, 사용자/관리자 온보딩, 부하와 복구 훈련, EKS 후보는 별도 후속 작업이다.
