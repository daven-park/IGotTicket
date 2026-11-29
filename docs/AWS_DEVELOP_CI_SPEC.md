# develop AWS CI와 EC2 배포 계약

현재 단일 EC2 배포 계약을 기록한다. `develop` 테스트·`main` 운영으로 분리하는 후속 변경은 [EC2 분리 계획](AWS_EC2_ENVIRONMENT_SPLIT_PLAN.md)을 따른다.

## EC2-SPLIT-01 실행 계약

| 세부 ID | 관찰 가능한 수락 기준 | 회귀 위치 |
| --- | --- | --- |
| EC2-SPLIT-01A | AWS workflow는 기존 테스트·저장소 검사를 선행한다. `develop` push/명시적 dispatch만 개발 앱 게시·배포가 가능하다. 기본 대상은 현재 live이며 기존 변수·수동 build-only·선택적 관측성에 호환된다. `AWS_EC2_TARGET=test`를 명시하면 테스트 전용 경로를 선택하며 누락·교차·오타 정책에서 live로 대체하지 않는다. 테스트 경로에는 현재 관측성 SSM job이 실행되지 않는다. `main`은 별도의 수동 운영 계획 진입점에서 명시 SHA와 최신 main SHA를 비교한다. 일반 main build-only는 허용하며 main 게시·배포 및 운영 계획 OIDC 권한은 없다. PR·다른 ref·이벤트는 배포를 거부한다. | `test_aws_ec2_split.py`의 `test_EC2_SPLIT_01A_workflow_boundaries`, `test_EC2_SPLIT_01A_live_test_and_production_context`, `test_EC2_SPLIT_01A_publication_context` |
| EC2-SPLIT-01B | 코드에서 검토한 환경별 서울 리전, 계정, 게시·배포·호스트 역할, SSM instance ID, ECR repository 쌍, HTTPS origin 및 DNS IP를 고정한다. 준비되지 않은 테스트 정책은 거부한다. 운영 인스턴스/주소/역할을 테스트 값으로 재사용할 수 없다. controller는 실제 STS assumed role을 확인하고 게시 실행의 source·run ID·attempt·서비스별 digest 영수증을 같은 run에서 읽는다. ECR 조회 결과가 동일 태그 및 digest 하나와 일치해야 하며 SSM 직전 최신 SHA를 다시 읽는다. SSM 호출과 상태 조회는 고정 인스턴스만 사용한다. | 같은 파일의 `test_EC2_SPLIT_01B_controller_uses_only_verified_publication_and_target`, `test_EC2_SPLIT_01B_rejects_digest_role_or_stale_before_ssm` |
| EC2-SPLIT-01C | EC2는 SSM manifest의 환경에 해당하는 패키지 내 정책을 선택한다. IMDSv2 인스턴스 ID, 호스트 역할, origin 문자열 및 DNS의 단일 고정 주소가 일치해야 한다. 공개 health/API는 TLS 확인과 함께 redirect를 거부한다. 교체는 이전 두 앱의 이미지 참조와 실제 ID, Compose project 및 기존 health를 lock 안에서 확인한다. DB 백업과 검증 후 backend/frontend만 교체하며 revision label, 양쪽 health, CORS, 번들 origin, 데이터 컨테이너 및 공개 health/API를 확인한다. 실패 시 이전 두 이미지와 health를 검증하고 DB 복원은 운영자 판단으로 남긴다. | 같은 파일의 `test_EC2_SPLIT_01C_remote_profile_and_public_health`, `test_EC2_SPLIT_01C_remote_checks_serialize_and_recover` 및 `test_aws_ec2_release.py` 기존 복귀·backup 회귀 |
| EC2-SPLIT-01D | 첫 설치는 테스트 전용 명시 dispatch다. IaC가 제공하는 고정 Compose 파일과 준비된 DB/Redis·edge를 사용한다. 앱 컨테이너가 둘 다 없고 public schema가 비어 있어야 하며 baseline은 금지한다. 백업 후 정상 Flyway 초기 migration과 테스트 seed 이력을 검증한다. 기존/부분 설치 및 비어 있지 않은 DB에는 쓰기 없이 거부한다. 이전 이미지가 없으므로 실패 시 이 실행의 앱만 제거하고 DB/Redis와 DB 변경 이력을 보존한다. 재시도 전 실제 상태를 확인한다. 결과는 검증한 필드와 정제된 복귀/제거 판정만 남긴다. | 같은 파일의 `test_EC2_SPLIT_01D_first_install_accepts_only_clean_test_bootstrap`, `test_EC2_SPLIT_01D_first_install_cleanup_and_safe_result` |

기존 live와 분리 테스트 모두 개발 배포 활성화 gate를 사용한다. 테스트 선택이 명시되면 기존 live 게시·배포 설정으로 fallback하지 않는다. 대상 정책을 채우고 테스트 자동 배포를 실제 전환하는 단계는 이후 승인 범위다. 테스트 전환에서 현행 관측성 job은 생략되며 기존 IAM은 여전히 운영 앱에 도달할 수 있다. 권한 회수와 운영·테스트 관측성 경로 분리는 EC2-SPLIT-04에 남긴다.

운영 계획은 AWS 호출과 image publish가 없는 사전 검증이다. 운영 대상은 기존 서버이며 운영용 ECR과 역할 식별자는 후보 계약이다. 현재 GitHub에서 브랜치 보호와 환경 승인을 사용할 수 없는 상태이므로 운영 권한 부여 및 실제 배포는 AWS 측 운영자 승인 절차를 정의하는 후속 단계에서 다룬다.

원격 red/green은 지정 검증 브랜치의 GitHub-hosted Linux에서 mock 단위 회귀로 판정한다. 검증 workflow는 contents 읽기만 사용하며 클라우드 credential, ECR 게시, SSM, 앱 배포를 호출하는 job이 없다. 실제 AWS 권한·인프라·TLS·앱 검증은 후속 단계다.

[환경 정책](../scripts/aws/ec2_release_policy.py)에는 현재 live와 운영 계획의 고정값을 기록했다. 테스트 정책은 준비 전까지 비어 있으며 `AWS_EC2_TARGET=test`만 설정해도 인증 전에 차단된다. 테스트 호스트는 `/opt/virtual_room/compose.test.yml`의 `virtual_room` 프로젝트로 데이터 서비스를 준비하고 `/opt/virtual_room/.env`와 같은 origin의 HTTPS edge를 갖춘다. 초기 앱 설치에서 개발 seed가 적용되므로 테스트 HTTPS 접근 제한과 합성 데이터 조건을 먼저 확인한다. 호스트 선언과 실제 주소 등록 조건은 [EC2-SPLIT-02 명세](AWS_EC2_TEST_SPEC.md)와 [실행 절차](AWS_EC2_TEST_RUNBOOK.md)를 따른다.

운영 계획은 이후 해당 workflow가 main에 반영된 시점에 `production_plan=true`, `expected_main_sha=<40자리 SHA>`로 요청한다. 계획 출력의 고정 호스트, 주소와 저장소는 검토 대상이다. 실제 main 이미지 게시와 digest 공급·검증은 이후 운영 승인과 함께 정의한다. 기존 기본 브랜치에 등록된 workflow에는 아직 이 진입점이 없다.

### EC2-SPLIT-01 원격 검증

- `a9cfc5d` 스펙 후 `e6930f7`에서 ref·이벤트, 역할·origin, digest, 교체 상태 확인 회귀를 실행했다. 기존 코드의 거부 누락으로 assertion이 실패했고 새 진입점과 첫 설치 경계의 사전 구현 오류도 정제 결과에 남겼다. `102a220` 구현에서 저장소 helper 186개가 통과했다. [첫 red](https://github.com/daven-park/virtual_room_test/actions/runs/46260255246) · [첫 green](https://github.com/daven-park/virtual_room_test/actions/runs/46261048362)
- `53002f8`에서 DNS가 달라졌을 때 공개 health가 통과하는 회귀를 재현했다. `0c277b5`는 DNS를 다시 확인하고 TLS SNI와 인증서 확인에 원래 호스트명을 유지하면서 고정 IP에 직접 연결한다. 저장소 helper 187개가 모두 통과했고 정제 결과에 원시 출력과 예외 메시지가 없음을 확인했다. [TLS red](https://github.com/daven-park/virtual_room_test/actions/runs/46261161152) · [최종 코드 green](https://github.com/daven-park/virtual_room_test/actions/runs/46261264590)
- GitHub-hosted mock, 문서 상대 링크, 변경 workflow 정적 검사와 스테이징 Gitleaks를 확인했다. 실제 OIDC 역할, ECR 게시, SSM, 현행 앱·관측성 배포 연속성, 새 테스트 호스트의 TLS/Compose/Flyway 및 운영 복원은 적용 단계의 검증으로 남아 있다. GitHub 보호 설정, AWS IAM과 변수는 이 단계에서 변경하지 않았다.

2026-11-18 사용자 요청에 따라 main을 변경하지 않고 develop 통합 브랜치에서 진행한다.
새 UX PR #151은 최신 develop 병합으로 반영하며 다른 기능 브랜치의 이력을 재작성하지 않는다.
이전 GCP 구현과 실행 결과는 보존한다. 실제 AWS 앱은 기존 단일 EC2를 사용한다.

| ID | 수락 기준 | 검증 위치 |
| --- | --- | --- |
| AWS-CI-01 | develop push는 backend/frontend 테스트와 coverage gate, 저장소와 보안 검사를 먼저 수행한다. 실패하면 ECR 게시와 배포를 실행하지 않는다. main push는 이 workflow를 실행하지 않는다. | `test_aws_develop_ci.py`, PR CI, workflow needs |
| AWS-CI-02 | 수동 build-only와 명시적 게시를 유지한다. 자동 게시는 `CLOUD_PLATFORM=aws`, `AWS_DEVELOP_DEPLOY_ENABLED=true`, develop에서만 허용한다. 앱 배포는 같은 실행에서 게시한 두 digest를 사용한다. | context와 ECR digest 경계 테스트 |
| AWS-CI-03 | 배포는 고정 EC2, 리전, 계정, HTTPS origin만 허용한다. 이전 commit의 지연 배포는 최신 develop SHA 비교로 거부한다. deploy OIDC 역할을 게시 역할과 분리하고 권한은 사용자가 연결한다. | context 거부 테스트, IAM template 검토 |
| AWS-CI-04 | SSM으로 검증한 release helper를 전달한다. 초기 DB baseline은 금지한다. 현재 이전 이미지 snapshot과 source/digest, DB/Redis 보존, 백업, 실패 시 앱 이미지 복귀를 검증한다. CI 강제 종료보다 먼저 협력적 제한 시간이 예외를 발생시켜 rollback을 허용하고, rollback 명령과 health 대기에도 한도를 둔다. raw SSM 출력과 credential은 CI 로그나 artifact에 저장하지 않는다. | remote payload, 응답 정제 테스트, mock SSM/ECR controller, `test_AWS_CI_04_deadline_after_change_allows_rollback` |
| AWS-CI-05 | main의 소스, workflow와 보호 규칙을 변경하지 않는다. Conventional Commit으로 작업을 보존한 뒤 최신 develop을 merge하고 새 UX의 E2E와 coverage gate를 유지한다. | Git ancestry와 최종 PR CI |

배포 활성화 변수는 기본 비활성이다. 새 서버나 IAM 권한을 자동 생성하지 않는다.
실패 재시도는 이미지 게시를 포함한 전체 workflow를 다시 실행한다. deploy job만 재실행하면 증가한 attempt의 이미지가 없어 배포 전에 거부된다.
권한이 준비되기 전에는 코드와 mock 검증 완료, 실제 CI 배포 미실행을 구분한다.
현재 배포 스크립트는 migration을 되돌리지 않으므로 임의 과거 이미지의 호환성을 보장하지 않는다.
수동 dispatch는 기본 브랜치에 이미 등록된 AWS image workflow를 `--ref develop`으로 실행한다.
새 workflow를 main에 등록하는 변경 없이 develop push 경로를 사용한다.

## 활성화 절차

2026-11-18 사용자 명시적 승인을 받아 역할 생성과 정책 readback, 변수 설정을 완료했고 [실제 CI 배포](evidence/aws-develop-ci-20261118/live-deployment.json)를 통과했다. main을 변경하지 않았으며 develop push는 활성화된 상태다.

1. `ticketing-aws-develop-deploy` 역할을 [신뢰 정책](../infra/aws/iam/develop-deploy-trust.json)과 [권한 정책](../infra/aws/iam/develop-deploy-permissions.json)으로 사용자 승인 후 운영자가 생성한다. 기존 게시 역할은 변경하지 않는다. 이 역할은 대상 EC2 한 대에 root SSM 명령을 실행할 수 있으므로 신뢰 주체는 해당 저장소 develop으로 고정한다.
2. `AWS_DEPLOY_ROLE_ARN`을 위 역할 ARN으로 설정한다. 현재 코드와 CI 검증을 통과한 후에만 `AWS_DEVELOP_DEPLOY_ENABLED=true`로 활성화한다. 비활성 시 자동 게시와 배포는 생략한다.
3. 기존 AWS workflow를 `gh workflow run aws-images.yml --ref develop -f publish=true -f deploy=true`로 실행하거나 다음 develop push를 사용한다. 별도 역할 준비 전에는 실제 배포 성공으로 기록하지 않는다.
4. 실행 source와 digest, HTTPS health/API, DB/Redis 보존을 확인한다. 실패 시 helper는 이전 앱 이미지를 복귀하며 DB migration을 자동 되돌리지 않는다.

관측성 배포는 같은 workflow에서 앱 배포 성공 뒤 실행되는 선택 job이다. 관측 호스트·전용 OIDC 역할·사설 수집을 준비한 후 [AWS 배포 실행 순서](AWS_OBSERVABILITY_SPEC.md#aws-배포-실행-순서)에 따라 활성화한다.

재사용 workflow는 [GitHub 공식 계약](https://docs.github.com/en/actions/how-tos/reuse-automations/reuse-workflows), SSM 대상 권한은 [AWS 공식 권한 표](https://docs.aws.amazon.com/service-authorization/latest/reference/list_ssm.html)를 따른다.

## 제한 시간과 실패 판정

CI는 helper를 별도 강제 종료하지 않고 같은 원격 process에서 호출한다. forward deadline600초가 Exception을 발생시키면 기존 rollback을 실행하며, signal alarm은 rollback 전에 해제한다. 일반 명령60초, dump120초, backend/frontend health 대기180/60초로 제한하고 SSM1800초와 CI35분 안에 복구 예산을 둔다. rollback 성공은 forward 배포 성공으로 바꾸지 않는다. 네트워크나 강제 외부 종료로 최종 상태를 읽지 못하면 완료로 기록하지 않고 운영자가 source와 health를 재확인한다.

최초 SSM command ID와 source만 CI에 기록해 상태 조회를 가능하게 한다. 응답 원문이나 credential은 출력하지 않는다. 구현의 red와 green, 독립 검토 근거는 [실행 기록](evidence/aws-develop-ci-20261118/README.md)을 따른다.
