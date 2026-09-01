# Dev VM Deployment Troubleshooting — `.env` 권한과 Secret 주입

> 목적: GCP dev VM Docker Compose 배포 자동화 중 만난 `.env` 권한 문제와 해결 방향을 기록한다.
> 범위: `.github/workflows/deploy-dev-vm.yml`, `/opt/virtual_room/.env`, GCP IAP SSH/SCP, Secret Manager.

---

## 최종 결정

dev VM 배포의 민감 설정은 **GCP Secret Manager**를 원천으로 사용한다.

```text
GitHub Actions OIDC
→ GCP Secret Manager에서 secret 조회
→ runner에서 배포용 .env 생성
→ IAP SSH stdin pipe로 sudo install 실행
→ sudo docker compose --env-file .env pull/up
```

이 방식은 수동 `.env` 관리보다 자동화 수준이 높고, GitHub Secrets에 DB/Redis/JWT 값을 직접 저장하지 않아도 된다.

---

## 발생한 문제와 시도 이력

| 순서 | 시도 | 결과 | 원인/교훈 |
|------|------|------|-----------|
| 1 | GitHub Actions에서 `/opt/virtual_room/.env`로 직접 `gcloud compute scp` | 실패: `Permission denied` | `/opt/virtual_room/.env` 또는 상위 디렉터리가 root 소유인 경우 SSH 접속 사용자에게 쓰기 권한이 없다. |
| 2 | `/tmp/virtual-room-dev.env`로 업로드 후 `sudo install` | 부분 개선 | `/opt` 직접 쓰기 문제는 피할 수 있다. 단, 이후 step에서 일반 사용자로 `.env`를 수정하면 다시 실패한다. |
| 3 | root 소유 `.env`에 일반 사용자로 `chmod 600 .env` | 실패 가능 | `sudo install -o root -g root -m 600`으로 만든 파일은 일반 사용자가 chmod/read/write할 수 없다. |
| 4 | VM에서 `.env` 수동 관리 | 동작 가능하지만 자동화 약화 | dev 테스트 우회로는 가능하지만 운영 자동화로 설명하기 어렵다. |
| 5 | GCP Secret Manager + runner temp file + SSH stdin pipe + `sudo install` | 채택 | secret 원천 관리와 배포 자동화를 함께 확보한다. VM `/tmp`에 secret 임시 파일을 만들지 않고 `/dev/stdin`에서 바로 root-owned `.env`로 설치한다. |
| 6 | Compose·관측성 파일을 `/opt/virtual_room`으로 직접 SCP | 실패: `Permission denied` | 일반 SSH 사용자가 쓰기 가능한 VM `/tmp`에 staging한 뒤, `sudo install`/`sudo cp`로 root-owned 배포 디렉터리에 설치해야 한다. |

---

## 관련 경고

IAP 터널 사용 중 아래 메시지가 나올 수 있다.

```text
To increase the performance of the tunnel, consider installing NumPy.
```

이 메시지는 성능 최적화 경고이며, `.env` 권한 실패의 직접 원인이 아니다.

---

## 최종 workflow 핵심

1. `gcloud secrets versions access latest`로 아래 secret 조회
   - `dev-postgres-password`
   - `dev-redis-password`
   - `dev-jwt-secret`
2. GitHub Actions runner의 `${RUNNER_TEMP}/virtual-room-dev.env` 생성
3. IAP SSH stdin pipe로 VM에서 root 권한 설치

```bash
gcloud compute ssh DEV_VM_NAME ... \
  --command "sudo install -o root -g root -m 600 /dev/stdin /opt/virtual_room/.env" \
  < "${RUNNER_TEMP}/virtual-room-dev.env"
```

4. compose 실행은 root 권한으로 수행

```bash
sudo docker compose --env-file .env -f docker-compose.deploy.yml pull
sudo docker compose --env-file .env -f docker-compose.deploy.yml up -d
```

---

## Secret Manager 수동 준비 항목

사용자가 GCP에서 직접 생성/업데이트해야 하는 secret:

| Secret ID | 용도 |
|-----------|------|
| `dev-postgres-password` | dev PostgreSQL password |
| `dev-redis-password` | dev Redis password |
| `dev-jwt-secret` | 32바이트 이상 JWT secret |

secret id를 다르게 쓰려면 GitHub repository variables에 아래 값을 설정한다.

| Variable | 기본값 |
|----------|--------|
| `DEV_POSTGRES_PASSWORD_SECRET_ID` | `dev-postgres-password` |
| `DEV_REDIS_PASSWORD_SECRET_ID` | `dev-redis-password` |
| `DEV_JWT_SECRET_SECRET_ID` | `dev-jwt-secret` |

---

## 재발 방지 체크리스트

- Actions에서 `/opt/virtual_room/.env`에 직접 `scp`하지 않는다.
- Actions에서 Compose·관측성 파일을 `/opt/virtual_room`에 직접 `scp`하지 않는다. `/tmp/virtual-room-deploy-<run-id>`에 staging 후 sudo로 설치한다.
- VM `/tmp`에 secret `.env` 임시 파일을 업로드하지 않는다.
- root 소유 `.env`를 일반 사용자로 `chmod`, `cat`, overwrite하지 않는다.
- GitHub Actions service account에 `roles/secretmanager.secretAccessor`가 있어야 한다.
- Secret Manager API(`secretmanager.googleapis.com`)가 활성화되어 있어야 한다.
- `docker compose`는 `sudo`로 실행해 root-owned `.env`를 읽을 수 있게 한다.

---

## Smoke check `curl: (56) Recv failure: Connection reset by peer`

`curl: (56)`은 포트 연결 중 원격 프로세스가 연결을 끊었다는 의미다. dev VM 배포에서는 보통 아래 중 하나다.

| 가능 원인 | 확인 방법 | 대응 |
|-----------|-----------|------|
| Spring Boot backend가 아직 시작 중 | GitHub Actions smoke retry 로그 | smoke check를 즉시 실패시키지 않고 retry한다. |
| backend container crash/restart | `sudo docker logs ticketing-backend --tail 200` | 로그의 DB/Redis/JWT/env 오류를 수정한다. |
| frontend nginx container 미기동 | `sudo docker logs ticketing-frontend --tail 100` | image pull/up 결과와 nginx 로그를 확인한다. |
| `.env` 값 불일치 | `sudo sed 's/=.*/=<masked>/' /opt/virtual_room/.env` | Secret Manager 값과 GitHub variables를 확인한다. |

workflow는 smoke check를 30회, 5초 간격으로 재시도하고 실패 시 compose 상태와 backend/frontend 로그를 출력한다.

## e2-micro App VM startup 지연과 관측성 분리

### 관찰된 증상

- 배포 후 `curl: (56) Recv failure: Connection reset by peer`가 150초 smoke 기간 내 반복됐다.
- Flyway migration은 즉시 성공했지만, JPA/Spring 초기화가 오래 걸려 `/actuator/health`가 준비 상태가 되지 못했다.
- App VM(약 1GB 메모리)에 backend, PostgreSQL, Redis와 Grafana, Prometheus, Loki, Promtail, cAdvisor, postgres-exporter를 함께 실행하고 있었다.

### 확인 결과

관측성 컨테이너 제거 전후의 Dev VM 스냅샷:

| 상태 | 가용 메모리 | backend health |
|------|------------:|----------------|
| 관측성 포함 | 약 185MiB | connection reset, smoke 실패 |
| 관측성 제거 | 약 429MiB | `200 UP` |

따라서 이 상황은 smoke retry 횟수만 늘려 해결할 문제가 아니라, App VM의 CPU/메모리 경합 문제로 판단했다.

### 현재 결정

- Dev VM 자동 배포의 `deploy_observability` 기본값은 `false`다.
- App VM은 backend, frontend, PostgreSQL, Redis만 기본 실행한다.
- `DEPLOY_OBSERVABILITY=false` 배포 시 기존 Grafana, Prometheus, Loki, Promtail, cAdvisor, postgres-exporter도 정리한다.
- 관측성이 필요한 k6 분석은 별도 Observability VM을 일시적으로 사용하거나, GKE 전환 뒤 Managed Prometheus/Cloud Monitoring으로 이관한다.

### App VM에서 수동 정리

```bash
cd /opt/virtual_room
sudo docker-compose -f docker-compose.deploy.yml -f docker-compose.observability.yml \
  stop grafana prometheus loki promtail cadvisor postgres-exporter
sudo docker-compose -f docker-compose.deploy.yml -f docker-compose.observability.yml \
  rm -f grafana prometheus loki promtail cadvisor postgres-exporter
```

Compose plugin을 사용하는 VM에서는 `docker-compose` 대신 `docker compose`를 사용한다. volume은 삭제하지 않으므로 나중에 의도적으로 관측성 스택을 재기동할 수 있다.

### smoke 임시 파일 재발 방지

고정 경로(`/tmp/backend-health.json`)는 이전 root 실행이 남긴 파일과 소유권이 충돌할 수 있다. `vm-smoke-check.sh`는 `mktemp -d`와 `trap`을 사용해 실행별 임시 디렉터리를 만들고 종료 시 정리한다.

---

## PostgreSQL password mismatch 복구 순서

PostgreSQL Docker volume이 이미 초기화된 뒤 Secret Manager의 `dev-postgres-password`가 바뀌면, backend는 새 password로 접속하지만 기존 volume 내부의 `ticketing` user password는 예전 값이라 아래 오류가 발생한다.

```text
FATAL: password authentication failed for user "ticketing"
```

dev DB에 보존할 데이터가 없다면 `Deploy Dev VM` workflow를 수동 실행하면서 아래 옵션을 사용한다.

| 옵션 | 값 |
|------|----|
| `image_tag` | 비워두면 `develop-latest` |
| `reset_postgres_data` | `true` |
| `deploy_observability` | `false` (별도 관측성 검증이 필요할 때만 `true`) |

workflow는 `/opt/virtual_room/.env`를 먼저 Secret Manager 최신 값으로 설치한 뒤, `virtual_room_postgres_data` volume을 삭제하고 compose를 다시 올린다. 이 reset은 수동 dispatch에서 명시적으로 선택한 경우에만 실행한다.

부하 테스트 전에는 PostgreSQL만 초기화하면 이전 `booking:seat-reservation:*` 또는 queue key가 Redis volume에 남아 새 seed와 충돌할 수 있다. 이 경우 `reset_postgres_data=false`, `reset_dev_data=true`로 실행한다. workflow가 PostgreSQL과 Redis volume을 함께 재생성하므로 DB와 cache가 같은 초기 상태에서 시작한다.

## Dev VM Grafana 접근

Dev VM에서는 Grafana port `3000`을 외부 공개하지 않고 IAP 터널 또는 VM localhost에서만 접근한다.

```bash
gcloud compute ssh DEV_VM_NAME \
  --zone DEV_VM_ZONE \
  --project GCP_PROJECT_ID \
  --tunnel-through-iap \
  -- -L 3000:localhost:3000
```

터널 연결 후 브라우저에서 접속한다.

```text
http://localhost:3000
```

기본 계정은 `admin/admin`이며, 공유 VM에서는 GitHub secret `DEV_GRAFANA_ADMIN_PASSWORD`를 설정한다.
