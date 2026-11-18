# CI/CD Specification — AWS develop와 이전 GCP 기록

## 현재 AWS 기준

develop 전용 테스트, ECR 게시와 EC2 배포 연결은 [AWS develop CI 계약](AWS_DEVELOP_CI_SPEC.md)을 따른다. main 변경과 승격은 이번 작업에서 제외한다.

이전에는 GCP에서 구현과 운영 검증을 수행했고 2026-11-17 사용자 확인에 따라 현재 작업 기준을 AWS로 전환했다.
실제 AWS EC2 상태, EKS 준비와 미실행 범위, 현재 자동화는 [클라우드 전환 기준](CLOUD_TRANSITION.md)을 따른다.
아래 GCP VM, GKE, Cloud SQL, Memorystore와 당시 운영 명령, 수치는 이전 설계와 검증 기록으로 보존한다.
이를 AWS 배포 완료나 현재 실행 지시로 해석하지 않는다.

## 이전 설계와 실행 기록

> 현재 상태 (2026-10-03): [Phase 6 단일 backend GKE dev baseline](PHASE6_EXIT_CRITERIA.md) 완료.
> 실제 앱은 Cloud SQL/Memorystore와 연결되고 Argo CD는 `phase6-gke`의 Helm 선언을 추적한다.
> 아래 VM 흐름은 기존 배포 경로, MSA/prod 구조는 목표 설계다. PR 병합만으로 Argo 추적 브랜치가 전환되지는 않는다.
> 다음은 [Phase 7 단일 Pod 한계 측정 → 안전한 확장 비교](PHASE7_SINGLE_POD_CAPACITY.md).

## 목표

2026-10-03 전환: [배포 브랜치 기준](DEPLOYMENT_BRANCHES.md)에 따라 develop→VM 자동 배포 연결을 제거했다.
아래 VM 자동 배포 설명은 이전 동작이다. dev는 이미지 빌드 후 고정 태그를 Helm values PR로 승격한다.

MVP 기능을 GCP dev VM에 빠르게 배포해 실제 문제를 발견하고 개선한다. VM 내부에서 Gradle/npm/Docker build를 수행하지 않고, GitHub Actions에서 Docker image를 생성해 Artifact Registry에 push한다. GCE dev VM은 image pull과 container restart만 수행한다.

Phase 7 수동 진단 이미지는 [별도 게시 계약](PHASE7_IMAGE_PUBLICATION.md)을 따른다. 기본 dispatcher는 기존 빌드를 유지하고 명시적 진단 모드에만 전용 경로를 호출한다. 이 경로는 values/배포를 변경하지 않는다.

## 현재 구현 파일

| 파일 | 역할 |
|------|------|
| `.github/workflows/pr-ci.yml` | PR → `develop`/`main` 검증 |
| `.github/workflows/build-images.yml` | `develop` 변경 경로에 따른 선택 image build/deploy, `main`의 matched backend/frontend image build + Artifact Registry push |
| `.github/workflows/deploy-dev-vm.yml` | backend/frontend image를 각각 받을 수 있는 재사용 가능한 dev VM 배포 workflow. Secret Manager 기반 `.env` 생성 + GCE dev VM 배포 |
| `scripts/ci/setup-gcp-mvp-ci.sh` | GCP Artifact Registry, IAM, Workload Identity Federation 준비 |
| `scripts/ci/set-github-actions-vars.sh` | GitHub Actions repository variables 자동 설정 |
| `scripts/ci/check-mvp-ci-config.sh` | 로컬 CI/CD 구성 정적 검증 |
| `docker-compose.deploy.yml` | VM에서 source build 없이 image pull로 실행하는 compose |
| `frontend/Dockerfile` | React build 결과를 Nginx로 서빙하는 production image |
| `frontend/nginx.conf` | SPA fallback과 `/health` endpoint |
| `backend/Dockerfile` | Spring Boot bootJar 기반 runtime image |

## 브랜치 전략

| 이벤트 | Workflow | 목적 |
|--------|----------|------|
| PR → `develop`/`main` | `pr-ci.yml` | backend test, frontend build, Docker image build 검증 |
| push → `develop` | `build-images.yml` | 변경 경로에 필요한 image만 build/push하고, runtime/deploy 변경일 때만 dev VM 배포 |
| push → `main` | `build-images.yml` | production matched pair를 위해 backend/frontend image 모두 build + Artifact Registry push |
| `develop` image build 성공 | `build-images.yml`의 `deploy-dev-vm` job | GCE dev VM에 MVP 자동 배포 |

## 이미지 태그

| 브랜치 | 태그 예시 | 용도 |
|--------|-----------|------|
| develop | `develop-a1b2c3d`, `develop-latest` | 개발 서버 배포 |
| main | `main-a1b2c3d`, `main-latest` | 이후 staging/prod 후보 |


## Docker image build 최적화

> 업데이트: 2026-07-20
> 상세 기록: `docs/DOCKER_BUILD_TROUBLESHOOTING.md`

`Build and Push Images` workflow는 backend/frontend image build를 병렬 job으로 분리하고 Docker Buildx GitHub Actions cache를 사용한다.

| 항목 | 방식 |
|------|------|
| backend cache | `cache-from/to: type=gha,scope=backend-${branch}` |
| frontend cache | `cache-from/to: type=gha,scope=frontend-${branch}` |
| backend Dockerfile | BuildKit cache mount로 `/root/.gradle` 재사용 |
| frontend Dockerfile | BuildKit cache mount로 `/root/.npm` 재사용 |

변경 전 baseline은 develop `Build and Push Images` run `29399435059` 기준 전체 3m07s이며, 최적화 후 cold/warm cache 결과는 Actions 실행 후 `docs/DOCKER_BUILD_TROUBLESHOOTING.md`에 기록한다.

### develop 변경 경로 선택 빌드·배포

`develop` push는 모든 변경을 두 image build와 VM 재배포로 처리하지 않는다. `changes` job이 경로를
분류하고, 변경되지 않은 서비스는 가장 최근의 `develop-latest` image를 재사용한다.

| 변경 경로 | backend build | frontend build | dev VM deploy | 배포 image 조합 |
|---|---:|---:|---:|---|
| `backend/**` | 실행 | 생략 | 실행 | 새 backend + 기존 `frontend:develop-latest` |
| `frontend/**` | 생략 | 실행 | 실행 | 기존 `backend:develop-latest` + 새 frontend |
| backend + frontend | 실행 | 실행 | 실행 | 두 새 image |
| compose, observability, `scripts/ci/**`, dev deploy workflow | 생략 | 생략 | 실행 | 두 `develop-latest` image + 새 배포 파일 |
| 문서, 부하 스크립트, 테스트 결과만 | 생략 | 생략 | 생략 | 없음 |

이 최적화는 `develop`에만 적용한다. `main`의 production workflow는 같은 SHA tag의 backend/frontend
pair를 소비하므로, production 이미지 계약을 별도로 일반화하기 전에는 두 이미지를 항상 build한다.
따라서 dev 피드백 루프와 VM 비용은 줄이되 production 배포의 이미지 조합 규칙은 바꾸지 않는다.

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

## Production 배포 활성화 전제 조건

`Deploy Production VM`은 수동 실행은 항상 가능하지만, main 빌드 성공 뒤 자동 배포는 `PROD_DEPLOY_ENABLED=true`가 명시적으로 설정된 경우에만 실행한다.

자동 배포를 활성화하기 전에 아래를 준비한다.

- GitHub `production` Environment 및 required reviewer 보호 규칙
- `PROD_VM_NAME`, `PROD_VM_ZONE`, `PROD_CORS_ALLOWED_ORIGINS` repository/environment variables
- `prod-postgres-password`, `prod-redis-password`, `prod-jwt-secret` Secret Manager secrets 또는 해당 `PROD_*_SECRET_ID` overrides
- production VM의 IAP SSH, Artifact Registry pull, 방화벽 및 도메인/TLS 설정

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
- PostgreSQL(`5432`)과 Redis(`6379`)는 `docker-compose.deploy.yml`에서 `127.0.0.1` host bind만 사용해 VM 외부에 직접 공개하지 않는다.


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
  → changed-path 분석
  → runtime 변경이면 필요한 backend/frontend image만 build + Artifact Registry push
  → runtime/deploy 변경이면 Secret Manager에서 DB/Redis/JWT secret 조회
  → dev VM에 docker-compose.deploy.yml + generated .env 설치
  → dev VM에서 Artifact Registry login
  → docker compose pull/up
  → backend /actuator/health + frontend /health smoke check
  → 문서·테스트·부하 스크립트만 변경한 경우 image build와 VM 배포 생략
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
- `.env` 설치는 runner temp file을 IAP SSH stdin으로 pipe해 `sudo install -o root -g root -m 600 /dev/stdin /opt/virtual_room/.env`로 수행하며, VM `/tmp`에 secret 임시 파일을 만들지 않는다.
- `.env` 권한 문제와 해결 이력은 `docs/DEV_VM_DEPLOYMENT_TROUBLESHOOTING.md`에 기록한다.
- PR별 preview environment는 아직 만들지 않는다. 우선 `develop` 브랜치가 dev VM 하나를 대표한다.
- GKE/Argo CD 전환 시 `deploy-dev-vm.yml`은 Helm values image tag 업데이트 workflow로 대체한다.

---

## Develop / Production 배포 분리

> 업데이트: 2026-07-20

Docker image는 브랜치 기준으로 구분한다.

| 브랜치 | 이미지 태그 | 배포 workflow | 대상 |
|--------|-------------|---------------|------|
| `develop` | `develop-${short_sha}`, `develop-latest` | `.github/workflows/deploy-dev-vm.yml` | GCE dev VM |
| `main` | `main-${short_sha}`, `main-latest` | `.github/workflows/deploy-production-vm.yml` | production VM |

### develop flow

```text
push to develop
  → changed-path 분석
  → 필요한 image만 develop-latest / develop-${short_sha} push
  → runtime/deploy 변경일 때만 same workflow's Deploy Dev VM reusable job
  → 변경되지 않은 서비스는 develop-latest image 재사용
  → optional PostgreSQL-only reset 또는 PostgreSQL+Redis clean dev reset
  → docker compose deploy (기본: App VM core services만)
  → health + API smoke gate
  → 실패 시 compose ps + backend/postgres/redis/frontend logs 출력 후 중단
```

수동 실행 옵션:

| 옵션 | 기본값 | 설명 |
|------|--------|------|
| `image_tag` | `develop-latest` | 특정 develop image tag 재배포 |
| `reset_dev_data` | `false` | 부하 테스트처럼 완전히 깨끗한 상태가 필요할 때 PostgreSQL·Redis volume을 함께 재생성 |
| `reset_postgres_data` | `false` | dev DB 데이터를 버릴 수 있을 때만 PostgreSQL volume 재생성 |
| `deploy_observability` | `false` | 기본 App VM 경량 배포에서는 관측성 컨테이너를 제외한다. 별도 관측성 검증이 필요할 때만 `true` |

### production flow

```text
push to main
  → Build and Push Images
  → main-latest / main-${short_sha} push
  → Deploy Production VM
  → docker compose deploy
  → health + API smoke gate
  → 실패 시 workflow 중단
```

production workflow는 GitHub Actions `environment: production`을 사용한다. Repository/Environment protection rule을 설정하면 main image가 build된 뒤에도 승인 전 production 배포를 멈출 수 있다.

수동 실행 옵션:

| 옵션 | 기본값 | 설명 |
|------|--------|------|
| `image_tag` | `main-latest` | 특정 main image tag 재배포 |
| `deploy_observability` | `false` | production VM에 Grafana/Loki/Promtail 배포. 외부 포트 오픈 대신 IAP 터널 접근을 전제로 한다. |

### production repository variables/secrets

production VM 배포를 사용하려면 아래 GitHub variables/secrets가 추가로 필요하다.

| 이름 | 종류 | 설명 |
|------|------|------|
| `PROD_VM_NAME` | variable | production VM instance name |
| `PROD_VM_ZONE` | variable | production VM zone |
| `PROD_CORS_ALLOWED_ORIGINS` | variable | production frontend origin |
| `PROD_POSTGRES_PASSWORD_SECRET_ID` | variable | Secret Manager PostgreSQL password secret id, 기본값 `prod-postgres-password` |
| `PROD_REDIS_PASSWORD_SECRET_ID` | variable | Secret Manager Redis password secret id, 기본값 `prod-redis-password` |
| `PROD_JWT_SECRET_SECRET_ID` | variable | Secret Manager JWT secret id, 기본값 `prod-jwt-secret` |
| `PROD_GRAFANA_ADMIN_USER` | variable | optional Grafana admin user |
| `PROD_GRAFANA_ADMIN_PASSWORD` | GitHub environment secret | optional Grafana admin password |

### VM 공통 실행 스크립트

배포 workflow의 SSH command quoting을 줄이기 위해 VM에서 실행되는 공통 스크립트를 사용한다.

| 파일 | 용도 |
|------|------|
| `scripts/ci/vm-reset-dev-data.sh` | 명시적 clean dev reset. `reset_dev_data=true`일 때 PostgreSQL reset 후 Redis 컨테이너·volume도 제거 |
| `scripts/ci/vm-reset-postgres-volume.sh` | 명시적 dev PostgreSQL volume reset. `reset_postgres_data=true`일 때만 backend/postgres 컨테이너를 stop/remove 후 volume 삭제 |
| `scripts/ci/vm-deploy-compose.sh` | Artifact Registry login, compose pull/up/ps. `DEPLOY_OBSERVABILITY=false`이면 기존 관측성 컨테이너도 정리 |
| `scripts/ci/vm-smoke-check.sh` | backend health, frontend health, concerts/seats API smoke 검증. 실행 전용 임시 디렉터리를 사용해 이전 `/tmp` 파일 소유권 충돌 방지 |
