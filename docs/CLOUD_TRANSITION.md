# 클라우드 실행 기준과 전환 기록

2026-12-11 사용자 변경: Mac 로컬에서도 테스트·빌드를 실행할 수 있다. 머지 판정은 PR CI가 한다. [AGENTS.md 실행 위치](../AGENTS.md#실행-위치-2026-12-09-사용자-변경)를 고쳤다.

2026-12-09 사용자 변경: 배포와 원격 테스트·빌드는 다시 GCP(GKE)를 쓴다. [AGENTS.md 실행 위치](../AGENTS.md#실행-위치-2026-12-09-사용자-변경)를 이에 맞췄고, 아래 AWS 기준은 과거 기록이다.

2026-12-07 사용자 변경: [GKE 테스트 전환 결과](evidence/gke-fresh-start-20261207/README.md)와 [develop CI/CD](GKE_CICD_RUNBOOK.md)가 현재 테스트 실행 기준이다. main 앱은 검증만 하고 AWS 원본은 보존한다. 아래 AWS 전환 내용은 과거 기록이다.

2026-12-07 사용자가 AWS 데이터 이전을 취소하고 새 GCP 데이터로 바로 사용하도록 변경했다. [GKE·DuckDNS 실제 전환](evidence/gke-fresh-start-20261207/README.md)을 완료했으며 igott.duckdns.org는 GKE를 사용한다. AWS 원본은 보존했다. 이 테스트 범위는 과거 Phase 실험 재개나 production 후보 승격이 아니다.

2026-12-06~07 최초에는 AWS 데이터 이전과 igott 전환을 요청해 [GKE 기반](evidence/gke-test-cutover-20261207/README.md)을 생성했으나 인증 만료로 대기했다. 이 문단은 당시 기록이며 이후 데이터 이전 취소와 GKE 주소 전환은 위 최신 결과를 따른다.

2026-12-05 사용자 요청에 따라 별도 [GCP 테스트 VM 배포](evidence/gcp-test-release-20261205/README.md)를 수행했다. 이 실행은 아래 보존된 AWS 기준과 과거 GCP 종료 기록을 대체하지 않는다. 현재 테스트 상태·범위는 해당 결과를 따른다.

2026-12-02 offline proposal for review: [GCP test and production VM placement](GCP_VM_PLACEMENT.md).

## 전환 배경과 보존 원칙

이 프로젝트는 **GCP에서 VM baseline, GKE, Cloud SQL, Memorystore, GitOps와 부하, 장애 실험을 수행한 뒤 AWS로 전환했다.**
2026-11-17 사용자가 GCP 환경 종료와 이후 AWS 사용을 확인했다.
전환은 기존 GCP 구현과 실험을 없애거나 AWS 성과로 다시 이름 붙이는 작업이 아니다.

- GCP Terraform, Helm, workflow 정의, Phase 1~7 문서와 evidence는 보존한다.
- GCP 당시 PASS, FAIL, UNKNOWN과 미완료 항목은 당시 조건 그대로 유지한다.
- GCP의 처리량, replica, 서비스 사양과 운영 권한을 AWS에서 검증한 것으로 간주하지 않는다.
- 새 작업은 AWS 기준으로 계획, 검증, 기록한다. 과거 GCP 명령을 현재 실행 지시로 사용하지 않는다.
- GCP 종료는 사용자 확인이다. 이번 작업에서 GCP 자원 전수 조회나 destroy를 수행한 것은 아니며,
  정확한 종료 시각과 잔존 자원, 비용이 모두 확인됐다고 기록하지 않는다.

과거 검증은 [Phase 6 완료 근거](PHASE6_EXIT_CRITERIA.md),
[Phase 7 GCP 기록](PHASE7_SINGLE_POD_CAPACITY.md), [문서 지도](README.md)에 남아 있다.

## 전환 시작 시 확인한 AWS 상태

이후 사용자 요청으로 검증된 develop 앱을 기존 EC2에 실제 배포했다.
[현재 배포 결과](evidence/aws-ec2-release-20261117/README.md)는 아래 초기 관측과 구분한다.
현재 앱의 이미지 digest, 소스와 실제 검증 범위는 해당 배포 근거를 따른다.

2026-11-17 서울 리전에서 읽기 전용 조회와 기존 EC2의 고정 항목만 확인했다.
다른 리전이나 계정 전체 자원을 조사한 결과는 아니다.

| 대상 | 현재 확인 | 해석 |
| --- | --- | --- |
| 앱 EC2 | `ticketing-aws-baseline-app`, t3.small, running | 현재 AWS 실행 대상 |
| 앱 컨테이너 | backend, frontend, PostgreSQL 16, Redis 7 모두 running | HTTP와 전체 기능 정상 판정을 대신하지 않음 |
| ECR | `ticketing-aws-baseline/backend`, `ticketing-aws-baseline/frontend`, IMMUTABLE | 기존 AWS 이미지 저장소 |
| 배포 이미지 | 두 서비스 모두 `develop-873233efadf1c856ae37d1d5cd4fd7b3371bd66a-1794804656-1` 태그 | 태그 관측값이며 현재 develop 또는 이번 수정 코드와 동일하다는 판정은 아님 |
| EKS | 클러스터 없음 | 현재 서비스가 EKS에서 운영 중인 것은 아님 |
| RDS | DB instance 없음 | 현재 PostgreSQL 컨테이너와 향후 RDS 후보를 구분 |
| 독립 백엔드 검증 | 새 AWS 임시 서버에서 완료, 임시 서버와 디스크 삭제 확인 | [독립 검증 근거](evidence/backend-test-coverage-independent-20261117/README.md). 앱 서버에서 테스트 부하를 실행한 것이 아님 |

관측 시각과 고정 값은 [전환 상태 근거](evidence/cloud-transition-20261117/summary.json)에 기록한다.
이번 작업은 앱 컨테이너 변경, 데이터 이동, 배포, 서비스 부하를 수행하지 않았다.

## 현재 코드와 작업 경로

기존 `daven-park/aws-eks-low-cost`의 커밋된 준비 코드를 백엔드 검증 작업과 통합했다.
기존 AWS worktree와 UI worktree의 파일은 변경하지 않았고, 미공개 Phase 7 로컬 실험 커밋을 합치지 않았다.
AWS 후보의 과거 실패와 원격 검증 기록도 함께 보존했다.

| 작업 | 현재 진입점 | 상태 |
| --- | --- | --- |
| 코드 검증 | [PR CI](../.github/workflows/pr-ci.yml), [저장소 검사](../.github/workflows/repository-checks.yml) | cloud credential 없이 동작하는 검증 경로 |
| 백엔드 테스트 | [커버리지와 독립 검증](BACKEND_TEST_COVERAGE.md) | AWS 원격 실행 기록. 2026-12-11부터 Mac 로컬 실행도 허용 |
| AWS 인프라 후보 | [AWS 실행 진입점](../infra/aws/README.md) | Terraform, Helm, Ansible 후보와 원격 mock 검증. cloud apply는 미실행 |
| EKS 목표 | [비용과 구축 계획](AWS_EKS_MIGRATION_PLAN.md) | 사전 조건과 실제 plan, 서비스 허용, 배포 검증이 남은 계획 |
| 앱 비밀값 후보 | [AWS runtime secret 계약](../scripts/aws/RUNTIME_SECRET.md) | 실제 SSM 값과 Kubernetes Secret 동기화는 별도 실행 경계 |
| AWS 이미지 | [AWS image workflow](../.github/workflows/aws-images.yml) | 수동 실행, 기본 build-only, ECR 게시와 앱 배포는 별개 |

GCP의 `infra/bootstrap`, `infra/envs/dev`, `infra/vm-baseline`, GKE chart와 Argo 선언은 과거 구현 자료다.
AWS 상태와 Terraform backend를 공유하거나 GCP state를 AWS에 재사용하지 않는다.

## GCP 자동 실행 중단

GitHub repository variable `CLOUD_PLATFORM=aws`, `LEGACY_GCP_EXECUTION_ENABLED=false`를 설정했다.
다음 기존 workflow는 GitHub에서 `disabled_manually` 상태로 확인했다.

- `build-images.yml`: 기존 Artifact Registry 게시 dispatcher.
- `deploy-dev-vm.yml`: 기존 GCE 개발 VM 배포.
- `deploy-production-vm.yml`: 기존 GCE 운영 VM 배포.

이 파일들과 GCP Phase 7 reusable workflow의 원본 동작 정의는 남겨 두고 모든 job에
두 변수가 명시적으로 GCP 실행을 허용할 때만 동작하는 조건을 추가했다.
누군가 workflow를 다시 enable하더라도 AWS 기본값에서 GCP 인증이나 배포로 진행하지 않는다.
GCP 준비용 `setup-gcp-mvp-ci.sh`와 기존 변수 설정 helper도 기본값에서 외부 명령 전에 중단한다.
현재 전환 작업은 GCP 재활성화를 승인하지 않는다.

검증 workflow인 PR CI와 Repository safety checks는 유지한다.
그 안에서 GCP HCL, Helm, fixture를 정적으로 검사하는 것은 과거 호환성을 보존하는 검증이며
GCP 인증, 자원 생성이나 배포를 뜻하지 않는다. 건너뛴 job을 cloud 작업 성공으로 기록하지 않는다.

## AWS 이미지 게시 경계

새 workflow는 `workflow_dispatch`만 사용하며 `publish=false`가 기본값이다.
build-only에서는 AWS 인증과 ECR login을 하지 않는다. 게시 요청은 develop 또는 main에서만 허용하며,
고유한 source SHA, run ID, attempt 태그를 사용해 immutable ECR의 기존 이미지를 덮어쓰지 않는다.

| repository variable | 현재 상태 |
| --- | --- |
| `CLOUD_PLATFORM` | aws |
| `LEGACY_GCP_EXECUTION_ENABLED` | false |
| `AWS_REGION` | ap-northeast-2 |
| `AWS_ECR_BACKEND_REPOSITORY` | 읽기로 확인한 기존 backend 저장소 이름 |
| `AWS_ECR_FRONTEND_REPOSITORY` | 읽기로 확인한 기존 frontend 저장소 이름 |
| `AWS_IMAGE_ROLE_ARN` | 미설정. GitHub OIDC와 최소 ECR 게시 권한을 준비해야 함 |
| `AWS_VITE_API_BASE_URL` | 미설정. EC2의 API origin 또는 향후 ALB의 `/api`를 실제 대상에 맞춰 확정해야 함 |

OIDC 역할과 frontend API 값이 없으면 게시 전 단계에서 실패한다. 로컬 AWS 자격 증명을 GitHub에 복사하지 않는다.
현재 frontend Nginx는 `/api` reverse proxy를 제공하지 않으므로 EC2와 EKS의 경로를 혼동하지 않는다.
게시 후보는 문의와 관리자 화면 feature flag를 false로 빌드한다.
새 workflow는 기본 브랜치에 반영되기 전에는 GitHub 수동 실행 목록에 아직 등록되지 않을 수 있다.

설정 방식의 근거는 [GitHub job 조건](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-jobs-with-conditions),
[AWS OIDC action](https://github.com/aws-actions/configure-aws-credentials),
[ECR login action](https://github.com/aws-actions/amazon-ecr-login)을 따른다.

## 다음 작업 순서

1. 통합 변경의 PR CI와 AWS candidate, retired-cloud 차단 회귀를 확인하고 develop 반영을 검토한다.
2. 기존 EC2 baseline 유지와 EKS 후보의 배포 순서를 확정한다. 현재 앱을 EKS 운영 완료로 표시하지 않는다.
3. GitHub OIDC 역할, frontend API 경로와 ECR 태그, digest 게시를 검증한다. 이미지 게시만으로 앱을 재배포하지 않는다.
4. EKS를 진행할 때 계정 서비스 허용, 현재 가격과 예산, provisioning 권한, node 배치와 실제 Terraform plan을 확인한다.
   검증용 EC2 생성 권한이 EKS, RDS, ALB 구축 권한을 대신하지 않는다.
5. 배포할 source와 digest, DB와 Redis 데이터 정책, rollback 경로를 정한 뒤 AWS smoke를 수행한다.
6. 관측과 복구 경로가 준비된 뒤 AWS 기준의 작은 부하부터 새 근거를 만든다.
   GCP의 마지막 VU 단계에서 이어 시작하거나 다중 인스턴스 안전성 gate 전에 backend를 늘리지 않는다.

새로운 infrastructure 생성, 운영 데이터 이동과 삭제, 실제 배포와 부하는 각각의 실행 범위를 확인한다.
이전 준비 계획이나 과거 승인 기록만으로 해당 작업이 이번에 완료된 것으로 취급하지 않는다.

현재 통합 PR은 [#140](https://github.com/daven-park/virtual_room_test/pull/140)이며,
실제 CI 결과와 과거 테스트 fixture에 대한 별도 GitGuardian 분류 상태는
[전환 검증 기록](evidence/cloud-transition-20261117/README.md#통합-ci-결과와-보안-경고-분류)을 따른다.
