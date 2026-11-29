# AWS EC2 운영·테스트 환경 분리 계획

2026-11-29 기준 조사 및 설계다. GitHub Actions job과 AWS 서울 리전의 EC2·ECR을 읽기 전용으로 조회했고 현재 공개 서비스의 `/health`와 `/api/concerts`에서 각각 HTTP 200을 확인했다. 인프라 생성, 권한 변경, 배포, 데이터 이동, 부하 실행은 적용 단계에 남아 있다.

## 확인한 배포 상태

| 대상 | 확인 결과 |
| --- | --- |
| `origin/main` `473f09d` | GitHub 기본 브랜치. AWS workflow는 `workflow_dispatch` 이미지 빌드와 선택적 ECR 게시만 정의한다. AWS EC2 배포 job이 없다. `main`의 backend 기본 설정에는 `ddl-auto: create`가 있고 Flyway V1~V7 파일은 `develop`에 있다. 현재 `main` 이미지를 기존 DB에 연결하면 데이터 손실 위험이 있다. |
| `origin/develop` `25075c7` | `main`을 조상으로 포함하며 `main` 고유 커밋 0개, `develop` 고유 커밋 654개다. AWS 앱 배포, UX, 연습 게임(#162), 외부 공연 수집 코드(#163), 관측성(#165·#166)이 병합됐다. 외부 공연 수집과 화면은 기본 OFF로 승인된 활성화 조건을 따른다. |
| 현재 AWS CD | `develop` push → PR CI 재사용 및 저장소 검사 → backend/frontend ECR 게시 → 두 digest로 기존 EC2에 SSM 배포 → 선택적 관측성 배포. 현재 앱·관측성 자동 배포 플래그가 켜져 있다. GCP workflow는 GitHub에서 수동 비활성화 상태다. |
| 최신 Actions | [25075c7 #46211142118](https://github.com/daven-park/virtual_room_test/actions/runs/46211142118)은 테스트·저장소 검사·이미지 게시·앱 `deploy` 성공, 관측성 적용 단계 실패다. 관측성 job의 정제된 분류는 `ValueError`이며 원인은 미확정이다. 두 ECR 태그도 조회됐다. 직전 [ea2d189 #46208400490](https://github.com/daven-park/virtual_room_test/actions/runs/46208400490)은 앱·관측성 모두 성공했다. 최신 실행 이후 실제 호스트의 digest 및 migration 버전은 운영 전환 사전 점검에서 대조한다. |
| 서울 리전 EC2 | `ticketing-aws-baseline-app`(t3.small), `ticketing-aws-observability`(t3.small), `booking-queue-validation-ac48300e`(c7i-flex.large)가 실행 중이었다. 세 번째는 별도 검증 이름의 인스턴스로, 지속 테스트 앱 배포 대상으로 등록된 근거는 없다. |
| GitHub 배포 보호 | 비공개 저장소에서 두 브랜치 `protected=false`, Environments 목록은 비어 있다. Rules API는 플랜 제한으로 403을 반환했다. 보호된 `main`이나 Environment 승인에 의존하는 운영 자동 배포는 사용 가능 여부를 먼저 확인해야 한다. [GitHub Environment 제약](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments) |

현재 스크립트는 `develop` ref, 해당 브랜치의 최신 SHA, IAM 역할, ECR 경로, 대상 EC2, HTTPS origin을 고정한다. 관측성 배포도 기존 앱과 관측 호스트에 연결된다. 현재의 앱 교체 helper는 이미 기동된 Compose와 공개 health를 전제로 하며, 첫 설치 경로가 별도로 필요하다. [현재 develop 배포 계약](AWS_DEVELOP_CI_SPEC.md) · [기존 EC2 릴리스](AWS_EC2_RELEASE.md)

## 제안 구성

| 항목 | 운영 | 테스트 |
| --- | --- | --- |
| 브랜치와 배포 | `main`. 최초에는 검증된 SHA를 운영자가 승인해 배포. `main` 병합 후 자동 배포는 브랜치 보호와 승인 통제가 확인된 뒤 활성화 | `develop`. 검증을 통과한 push에서 자동 배포. 기능 테스트와 승인된 부하 실험에 사용 |
| 앱 EC2와 주소 | 기존 `ticketing-aws-baseline-app` 및 공개 HTTPS 주소 유지 | 별도 앱 EC2, 별도 보안 그룹과 HTTPS 주소. 기능 테스트 사용자와 부하 발생기의 접근만 허용하는 구성을 우선 검토 |
| 런타임·데이터 | 기존 PostgreSQL/Redis 및 볼륨을 보존. 운영 전용 시크릿, 백업과 복구 절차 | 별도 PostgreSQL/Redis·볼륨·시크릿·JWT 키, 합성 테스트 데이터. 기존 DB 스냅샷과 운영 Redis는 테스트에 연결하지 않는다 |
| 이미지와 권한 | 운영 전용 ECR 저장소 쌍, `main` 전용 ECR 게시 권한과 운영 EC2만 대상으로 하는 배포 권한 | 기존 immutable ECR 저장소 쌍은 테스트 게시에 재사용하는 방안을 우선 검토. 기존 운영 이미지의 복귀용 digest와 pull 권한은 초기 전환 중 보존. `develop`의 SSM 대상은 새 테스트 EC2로 제한 |
| 부하와 관측 | 기존 관측 EC2의 운영 지표·경보 유지 | 테스트 대상·대시보드·알림 분리. 부하 발생기는 앱 EC2와 별도 승인된 원격 실행 환경에서 실행. 환경, SHA/digest, 인스턴스 유형과 실험 결과를 함께 기록 |

Vite API 주소는 빌드 시 주입한다. 동일 커밋이라도 환경별 HTTPS 주소에 맞춰 이미지를 빌드하고, 각 실행에서 게시한 backend/frontend digest 쌍을 배포한다. 실험 중에는 테스트 SHA를 고정하고 자동 배포를 일시 차단한다. 재개 시 최신 `develop` SHA를 다시 확인한다. [부하 명세](LOAD_TEST_SPEC.md) · [테스트 데이터 정책](PHASE6_TEST_DATA_POLICY.md) · [원격 실행과 중단 기준](../scripts/load/PHASE7_RUNNER.md)

## 변경 순서와 수락 기준

EC2-SPLIT-02 적용 전 구현·원격 결과는 [테스트 호스트 명세](AWS_EC2_TEST_SPEC.md)에서 확인한다.
신규 자원 승인과 실제 수락 판정은 [테스트 EC2 실행 절차](AWS_EC2_TEST_RUNBOOK.md)를 따른다.
EC2-SPLIT-03의 고정 소스, 기존 근거, 다음 단계에 앞선 수락 기준은 [첫 main 릴리스 후보](AWS_EC2_MAIN_RELEASE_CANDIDATE.md)를 따른다.

1. **EC2-SPLIT-01 — 배포 조건과 테스트를 먼저 고정한다.** `aws-images.yml`의 테스트·보안 검사를 재사용하고 `develop` 테스트 배포와 `main` 운영 배포 진입점을 분리한다. `scripts/aws/deploy-from-ci.py`와 `deploy-ec2-release.py`는 ref·역할·리전·실대상·origin·저장소를 환경별 허용값으로 검증하도록 수정한다. 다른 환경의 입력, 뒤늦은 SHA, 출처가 다른 digest, PR에서의 배포, 동시 교체, 잘못된 인증/health를 거부하는 회귀를 `scripts/ci/tests/test_aws_develop_ci.py` 등에 먼저 추가한다. 첫 설치와 교체를 구별하고 기존 rollback·정제 로그·백업 조건을 유지한다. 선언은 스펙 → 원격 red → 구현 → 원격 green 순으로 적용한다. [테스트 정책](TEST_POLICY.md)
2. **EC2-SPLIT-02 — 테스트 EC2를 준비하고 전환 전에 검증한다.** EC2용 IaC 상태를 환경별로 분리해 EC2·EBS·SG·instance profile, SSM, Compose·edge·HTTPS 초기 구성을 선언한다. 기존 EKS 후보와 별도로 관리한다. 비용·인스턴스 유형·주소·접근 방식 승인 후 새 호스트를 구축한다. 빈 DB에서 전체 migration을 검증하고 합성 계정으로 가입·로그인·대기열/SSE·예매·취소를 확인한다. 이어서 기존 데이터 보존, 이미지 교체 실패와 복구, 대상 식별 및 테스트 주소에만 부하를 허용하는 runner 사전 검사를 통과한다. 부하는 별도 승인 후 소규모부터 시작한다. [AWS 후보 인프라](../infra/aws/README.md)
3. **EC2-SPLIT-03 — `main`의 첫 릴리스 후보를 확정한다.** 654개 커밋의 앱 기능·워크플로·migration 영향을 검토한 뒤 검증된 `develop` 스냅샷을 후보로 지정해 릴리스 PR과 전체 CI를 실행한다. 운영용 Spring 설정, 외부 수집 기본 OFF, DB 호환성을 확인한다. 현재 DB의 Flyway 버전·체크섬과 후보의 V1~V7을 대조하고, 접근을 통제한 검증 환경에서 최신 백업 복구와 migration/되돌림을 리허설한다. V2 개발 seed가 운영 DB에 들어가지 않도록 확인한다. 기존 migration 체크섬을 바꾸지 않고, 적용 예정 migration이 이전 이미지와 비호환이면 DB 복원과 쓰기 중단 범위까지 전환 계획에 포함한다. [Flyway 가이드](FLYWAY_MIGRATION_GUIDE.md) · [외부 공연 수집 조건](CONCERT_AGGREGATOR_SPEC.md)
4. **EC2-SPLIT-04 — 운영 대상에서 `develop` 쓰기 권한을 제거하고 첫 `main` 배포를 실행한다.** 기존 앱 배포를 잠시 동결하고 진행 중인 SSM 명령이 끝났는지 확인한다. 개발 앱·관측성 배포 역할이 기존 운영 EC2에 명령을 보낼 수 없도록 권한을 회수하고, 관측성 설정 변경도 운영 경로와 테스트 경로로 분리한다. 이후에만 운영 역할을 활성화한다. 현재 GitHub 플랜에서 브랜치 보호와 Environment 승인을 적용할 수 없다면 테스트 자동 배포를 먼저 열고, 운영은 AWS 측 운영자 승인과 기록이 남는 수동 절차로 유지한다. 보호가 가능해지면 선택 브랜치 제약과 OIDC `sub`를 함께 설정한다. `main`의 SHA와 두 digest가 일치하는지, 두 환경이 상대 EC2에 SSM 명령을 보낼 수 없는지 전환 중 검증한다. [GitHub AWS OIDC](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-aws) · [AWS SSM 권한 범위](https://docs.aws.amazon.com/systems-manager/latest/userguide/run-command-setting-up.html)
5. **EC2-SPLIT-05 — 운영 확인 후 테스트 자동 배포를 정착시킨다.** 운영 HTTPS·로그인·대기열·예매와 운영 모니터링에서 전환 후 이상 여부를 확인한다. `develop` 재실행은 테스트 EC2에만, `main` 릴리스는 운영 EC2에만 도달하는지 digest·SSM·health 근거로 확인한다. 운영 확인이 실패하면 이전 backend/frontend digest로 복귀하고, DB가 비호환이면 사전 검증한 복원 절차를 적용한다. 복원 시 전환 후 쓰기 유실 범위를 확인한다. 현재 운영 주소에 부하 테스트를 보내는 경로는 허용하지 않는다.
