# CI/CD Specification — GitHub Actions Image Build and MVP GCP Deploy

## 목표

MVP 기능을 GCP dev VM에 빠르게 배포해 실제 문제를 발견하고 개선한다. VM 내부에서 Gradle/npm/Docker build를 수행하지 않고, GitHub Actions에서 Docker image를 생성해 Artifact Registry에 push한다. GCE dev VM은 image pull과 container restart만 수행한다.

## 현재 구현 파일

| 파일 | 역할 |
|------|------|
| `.github/workflows/pr-ci.yml` | PR → `develop`/`main` 검증 |
| `.github/workflows/build-images.yml` | `develop`/`main` push 시 backend/frontend image build + Artifact Registry push |
| `.github/workflows/deploy-production-vm.yml` | `main` image build 성공 후(`PROD_DEPLOY_ENABLED=true`인 경우) Production Runtime Contract 검증 + Secret Manager 기반 `.env` 생성 + GCE production VM 배포 |
| `scripts/ci/setup-gcp-mvp-ci.sh` | GCP Artifact Registry, IAM, Workload Identity Federation 준비 |
| `scripts/ci/set-github-actions-vars.sh` | GitHub Actions repository/environment variables 자동 설정 |
| `scripts/ci/check-mvp-ci-config.sh` | 로컬 CI/CD 구성 정적 검증 |
| `scripts/ci/validate-prod-runtime-contract.sh` | production 배포 전 필수 변수/Secret Manager secret 존재 여부 fail-fast 검증 |
| `scripts/ci/templates/prod-github-actions-vars.env.example` | `production` Environment variables 등록용 template |
| `docker-compose.deploy.yml` | VM에서 source build 없이 image pull로 실행하는 compose |
| `frontend/Dockerfile` | React build 결과를 Nginx로 서빙하는 production image |
| `frontend/nginx.conf` | SPA fallback과 `/health` endpoint |
| `backend/Dockerfile` | Spring Boot bootJar 기반 runtime image |

## 브랜치 전략

| 이벤트 | Workflow | 목적 |
|--------|----------|------|
| PR → `develop`/`main` | `pr-ci.yml` | backend test, frontend build, Docker image build 검증 |
| push → `develop`/`main` | `build-images.yml` | Docker image build + Artifact Registry push |
| `develop` image build 성공 | `deploy-dev-vm.yml` | GCE dev VM에 MVP 자동 배포 |

## 이미지 태그

| 브랜치 | 태그 예시 | 용도 |
|--------|-----------|------|
| develop | `develop-a1b2c3d`, `develop-latest` | 개발 서버 배포 |
| main | `main-a1b2c3d`, `main-latest` | 이후 staging/prod 후보 |

## GitHub repository variables

| 이름 | 예시 | 설명 |
|------|------|------|
| `GCP_PROJECT_ID` | `my-gcp-project` | GCP project id |
| `GAR_LOCATION` | `asia-northeast3` | Artifact Registry region |
| `GAR_REPOSITORY` | `virtual-room` | Docker repository name |
| `DEV_VM_NAME` | `ticketing-vm-baseline-app` | dev VM instance name |
| `DEV_VM_ZONE` | `asia-northeast3-a` | dev VM zone |
| `DEV_CORS_ALLOWED_ORIGINS` | `http://DEV_VM_IP:5173` | backend CORS origin |
| `DEV_VITE_API_BASE_URL` | `http://DEV_VM_IP:8080` | frontend build-time API base URL |
| `PROD_VITE_API_BASE_URL` | `https://api.example.com` | main image build 시 사용할 API URL, 없으면 fallback |
| `DEV_POSTGRES_PASSWORD_SECRET_ID` | `dev-postgres-password` | Secret Manager secret id |
| `DEV_REDIS_PASSWORD_SECRET_ID` | `dev-redis-password` | Secret Manager secret id |
| `DEV_JWT_SECRET_SECRET_ID` | `dev-jwt-secret` | Secret Manager secret id |

## Production Runtime Contract

`deploy-production-vm.yml`의 `deploy` job은 `environment: production`을 선언하지만, 어떤 값이 채워지는지는 GitHub Environment 설정에 달려있다. 값이 비어 있거나 잘못돼도 job은 일단 시작되므로, 배포가 원격 VM에 실제 변경을 가하기 **전에** 필요한 값이 모두 존재하는지 확인하는 fail-fast 검증 단계를 둔다.

`scripts/ci/validate-prod-runtime-contract.sh`가 이 계약을 정의한다.

| 단계 | 실행 시점 | 확인 대상 |
|------|-----------|-----------|
| `check-vars` | Checkout 직후, GCP 인증 전 | `GCP_PROJECT_ID`, `GCP_WORKLOAD_IDENTITY_PROVIDER`, `GCP_SERVICE_ACCOUNT`, `GAR_LOCATION`, `GAR_REPOSITORY`, `PROD_VM_NAME`, `PROD_VM_ZONE`, `PROD_CORS_ALLOWED_ORIGINS`가 비어 있지 않은지 |
| `check-secrets` | GCP 인증 직후, VM 변경 전 | `prod-postgres-password`, `prod-redis-password`, `prod-jwt-secret`(또는 `PROD_*_SECRET_ID` override)이 Secret Manager에 실제로 존재하는지 |

누락된 값이 있으면 어떤 이름이 빠졌는지 명시하고 job을 즉시 실패시킨다. `check-secrets`는 해석한 secret id를 `$GITHUB_OUTPUT`으로 내보내, 뒤의 "Build production env file" 단계가 기본값 결정 로직을 중복하지 않고 그대로 재사용한다.

```bash
scripts/ci/validate-prod-runtime-contract.sh check-vars
scripts/ci/validate-prod-runtime-contract.sh check-secrets   # gcloud 인증 이후 실행
```

`scripts/ci/check-mvp-ci-config.sh`는 로컬에서 이 스크립트의 문법과 fail-fast 동작(값이 채워졌을 때 통과, 비었을 때 실패)을 정적으로 검증한다.

### Production 변수 template

`scripts/ci/templates/prod-github-actions-vars.env.example`는 `production` Environment에 등록할 변수 목록과 설명을 담은 template이다. dev와 달리 prod 인프라는 자동 스크립트가 아니라 수동 검토를 거치므로, `setup-gcp-mvp-ci.sh`처럼 값을 생성하지 않고 사람이 직접 채운다.

```bash
cp scripts/ci/templates/prod-github-actions-vars.env.example /tmp/prod-vars.env
# /tmp/prod-vars.env 값을 실제 production 값으로 채운 뒤

scripts/ci/set-github-actions-vars.sh \
  --repo OWNER/REPO \
  --env production \
  --file /tmp/prod-vars.env
```

`set-github-actions-vars.sh`는 `--env <name>`을 받으면 repository variable이 아니라 해당 GitHub Environment에 scope된 variable을 설정한다(`gh variable set --env`). 값이 비어 있는 줄은 건너뛴다. 이 명령은 대상 GitHub Environment가 이미 존재해야 동작한다.

## Production 배포 활성화 전제 조건

`Deploy Production VM`은 수동 실행은 항상 가능하지만, main 빌드 성공 뒤 자동 배포는 `PROD_DEPLOY_ENABLED=true`가 명시적으로 설정된 경우에만 실행한다.

이 저장소의 코드 변경만으로는 끝낼 수 없고 GitHub/GCP 콘솔 접근 권한과 승인이 필요한 항목이다. 자동 배포를 활성화하기 전에 아래를 순서대로 준비한다.

1. **[외부 승인 필요]** GitHub repo Settings에서 `production` Environment 생성 및 required reviewer 보호 규칙 설정 — repo admin 권한 필요
2. **[외부 승인 필요]** 위 template으로 `PROD_VM_NAME`, `PROD_VM_ZONE`, `PROD_CORS_ALLOWED_ORIGINS`, `PROD_VITE_API_BASE_URL` 등 environment variables 등록 — 1이 끝난 뒤에만 가능
3. **[외부 승인 필요]** GCP Secret Manager에 `prod-postgres-password`, `prod-redis-password`, `prod-jwt-secret` secret 값 생성 — 실제 운영 비밀값이므로 사람이 직접 생성
4. **[외부 승인 필요]** GitHub Actions service account에 위 prod secret에 대한 `secretmanager.secretAccessor`와 Artifact Registry pull 권한을 **최소 범위로** 부여 — 기존 dev 권한을 재사용하지 않고 prod 전용으로 검토
5. **[외부 승인 필요]** 실제 HTTPS 도메인 발급/DNS/TLS 구성 후 그 값 기준으로 2번의 CORS/API URL 확정
6. **[외부 승인 필요]** 위 1~5를 모두 마친 뒤에만 `PROD_DEPLOY_ENABLED=true` 설정 — 이 저장소는 절대 자동으로 켜지 않는다

완료 기준(모두 위 전제 조건이 끝난 뒤에만 성립):

- main 배포는 Environment 승인 없이는 시작되지 않음
- dev/prod secret·변수 이름과 값이 분리됨
- production 설정 누락 시 Production Runtime Contract 검증 단계에서 배포가 사전에 중단됨

## Secret 관리

`deploy-dev-vm.yml`은 DB/Redis/JWT 값을 GitHub Secrets가 아니라 **GCP Secret Manager**에서 조회한다.

| Secret ID | 설명 |
|-----------|------|
| `dev-postgres-password` | dev PostgreSQL password |
| `dev-redis-password` | dev Redis password |
| `dev-jwt-secret` | 32바이트 이상 JWT secret |

secret id를 바꾸고 싶으면 GitHub repository variables의 `DEV_*_SECRET_ID` 값을 수정한다.

`GCP_WORKLOAD_IDENTITY_PROVIDER`, `GCP_SERVICE_ACCOUNT`는 민감정보가 아니므로 `scripts/ci/set-github-actions-vars.sh`가 GitHub repository variables로 설정한다.

## 자동 준비 스크립트

수동 Secret 입력을 제외한 GCP/GitHub 설정은 아래 순서로 준비한다.

```bash
GCP_PROJECT_ID=your-gcp-project GITHUB_REPOSITORY=OWNER/REPO DEV_VM_NAME=ticketing-vm-baseline-app DEV_VM_ZONE=asia-northeast3-a DEV_VM_IP=YOUR_DEV_VM_EXTERNAL_IP   scripts/ci/setup-gcp-mvp-ci.sh

scripts/ci/set-github-actions-vars.sh   --repo OWNER/REPO   --file .omx/generated/github-actions-vars.env
```

첫 번째 스크립트가 준비하는 항목:

1. 필수 GCP API enable
2. Artifact Registry Docker repository 생성
3. GitHub Actions용 service account 생성
4. image push와 dev VM 배포에 필요한 IAM role 부여
5. GitHub Actions OIDC Workload Identity Pool/Provider 생성
6. repository-scoped `workloadIdentityUser` binding 추가
7. GitHub Actions variables 파일 생성

두 번째 스크립트는 생성된 variables 파일을 `gh variable set`으로 GitHub repository에 반영한다.

## GCP 사전 조건

- dev VM은 이미 존재해야 한다.
- dev VM에 Docker Compose가 설치되어 있어야 한다.
  - VM에 `gcloud` CLI가 없어도 배포 workflow가 runner에서 발급한 access token으로 `docker login`을 수행한다.
- dev VM firewall에서 MVP 확인용 port가 열려 있어야 한다.
  - frontend: `5173`
  - backend: `8080`


## 로컬 구성 검증

```bash
scripts/ci/check-mvp-ci-config.sh
```

이 스크립트는 workflow YAML 파싱과 `docker-compose.deploy.yml` config 생성을 확인한다.

## 배포 흐름

```text
PR 생성
  → backend test
  → frontend build
  → backend/frontend Docker image build 검증

merge to develop
  → backend/frontend image build
  → Artifact Registry push
  → Secret Manager에서 DB/Redis/JWT secret 조회
  → dev VM에 docker-compose.deploy.yml + generated .env 설치
  → dev VM에서 Artifact Registry login
  → docker compose pull
  → docker compose up -d
  → backend /actuator/health + frontend /health smoke check
```

## 수동 배포

특정 image tag를 다시 배포하려면 `Deploy Dev VM` workflow를 수동 실행하고 `image_tag`를 입력한다.

예:

```text
develop-a1b2c3d
```

비워두면 기본값으로 `develop-latest`를 배포한다.

## MVP 한계와 다음 개선

- 현재 dev VM은 PostgreSQL/Redis/backend/frontend가 한 VM에 같이 올라간다. 병목 재현과 MVP 확인 목적이다.
- `VITE_API_BASE_URL`은 frontend image build 시점에 주입된다. dev VM IP/domain이 바뀌면 image rebuild가 필요하다.
- `/opt/virtual_room/.env`는 Actions가 Secret Manager 값을 조회해 생성하고, VM에는 root-owned `600` 파일로 설치한다.
- `.env` 권한 문제와 해결 이력은 `docs/DEV_VM_DEPLOYMENT_TROUBLESHOOTING.md`에 기록한다.
- PR별 preview environment는 아직 만들지 않는다. 우선 `develop` 브랜치가 dev VM 하나를 대표한다.
- GKE/Argo CD 전환 시 `deploy-dev-vm.yml`은 Helm values image tag 업데이트 workflow로 대체한다.
