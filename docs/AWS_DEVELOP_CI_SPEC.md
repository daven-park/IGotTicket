# develop AWS CI와 EC2 배포 계약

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
