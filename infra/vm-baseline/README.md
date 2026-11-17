# VM Baseline Terraform

현재 실행 기준은 [AWS 전환 문서](../../docs/CLOUD_TRANSITION.md)를 따른다.
이 문서의 GCP, GKE, GCE 구성과 명령은 이전에 수행한 구현과 검증 이력으로 보존하며 현재 적용 대상으로 사용하지 않는다.
AWS 후보와 실제 운영 상태를 이 과거 선언에서 추정하지 않는다.

단일 GCE VM에 Docker Compose 기반으로 애플리케이션, PostgreSQL, Redis를 같이 올리는 최소 배포 환경이다. 목적은 운영 최종 구조가 아니라 Phase 1 부하 테스트에서 병목을 일부러 드러내고, 이후 Cloud SQL, Memorystore, GKE, HPA로 확장하는 비교 기준을 만드는 것이다.

## 구성

| 리소스 | 내용 |
|--------|------|
| Compute Engine | `e2-micro` 기본값, Debian 12 |
| Network | 전용 VPC + subnet |
| External IP | 고정 IP |
| Firewall | SSH `22`, frontend `5173`, backend `8080` |
| Startup script | Docker, Compose plugin, Git 설치 후 선택적으로 repo clone + `docker compose up -d --build` |

## 사용 순서

```bash
cd infra/vm-baseline
cp terraform.tfvars.example terraform.tfvars
```

`terraform.tfvars`에서 최소한 아래 값을 바꾼다.

```hcl
project_id        = "your-gcp-project-id"
ssh_source_ranges = ["YOUR_PUBLIC_IP/32"]
app_repo_url      = "https://github.com/YOUR_ORG_OR_USER/virtual_room.git"
db_password       = "change-me-postgres"
redis_password    = "change-me-redis"
```

그 다음 실행한다.

```bash
terraform init
terraform plan
terraform apply
```

배포 후 URL은 output으로 확인한다.

```bash
terraform output frontend_url
terraform output backend_url
terraform output ssh_command
```

## 수동 배포

private repository라 startup script가 clone할 수 없다면 `app_repo_url = ""`로 VM만 만든 뒤 SSH로 접속해 repository를 배치하고 실행한다.

```bash
cd /opt/virtual_room
docker compose --env-file .env up -d --build
docker compose ps
docker compose logs -f backend
```

## 부하 테스트 기준

초기 VM baseline은 의도적으로 작게 유지한다.

- backend, frontend, PostgreSQL, Redis가 한 VM에서 경쟁하도록 둔다.
- Phase 1에서는 `docs/LOAD_TEST_SPEC.md`의 Scenario A/B를 실행한다.
- 결과는 `docs/ROADMAP.md`의 부하 테스트 결과 기록 표에 요약한다.
- 병목이 확인되면 VM 증설보다 먼저 DB 커넥션 풀, 락, Redis, 대기열 순서로 애플리케이션 구조 개선 효과를 비교한다.

