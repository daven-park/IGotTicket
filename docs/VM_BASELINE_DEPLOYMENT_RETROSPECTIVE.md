# VM Baseline 배포 회고

> 작성일: 2026-07-07
> 대상: GCE 단일 VM baseline 배포
> 목적: Phase 1 부하 테스트 전 최소 인프라에서 드러난 배포/기동 병목과 이후 최적화 과제를 기록한다.

---

## 배포 개요

| 항목 | 내용 |
|------|------|
| GCP Project | `pick-px-496409` |
| 인스턴스 | `ticketing-vm-baseline-app` |
| 리전/존 | `asia-northeast3` / `asia-northeast3-a` |
| VM 사양 | `e2-micro`, boot disk 20GB |
| 배포 방식 | Terraform + Docker Compose |
| 실행 서비스 | frontend, backend, PostgreSQL 16, Redis 7 |
| Frontend URL | `http://34.64.249.157:5173` |
| Backend URL | `http://34.64.249.157:8080` |
| 검증 결과 | frontend `200 OK`, backend `/actuator/health` `UP`, DB/Redis `UP` |

---

## 진행 중 확인된 병목

| 구분 | 관찰 내용 | 영향 | 조치 |
|------|----------|------|------|
| VM 내부 Docker build | `e2-micro`에서 backend `./gradlew dependencies`, `./gradlew bootJar -x test`가 오래 걸림 | 초기 배포 시간이 크게 증가, SSH/log 조회도 지연 | 이번 baseline은 완료, 이후 CI image build로 전환 필요 |
| Spring Boot startup | backend `Started BackendApplication`까지 약 198초 소요 | 부하 테스트 전 warm-up 필요, readiness 지연 발생 | health `UP` 확인 후 테스트하도록 절차화 |
| 단일 VM 리소스 경쟁 | build, backend, frontend, PostgreSQL, Redis가 같은 VM에서 CPU/메모리 경쟁 | 배포 중 VM 응답성 저하, Java 초기화 지연 | baseline 병목으로 기록, 이후 서비스 분리 비교 |
| Docker Compose v1 env 파싱 | Debian `docker-compose` v1이 중첩 기본값 `${DB_USERNAME:-${POSTGRES_USER:-ticketing}}`을 잘못 해석 | backend가 `ticketing}` 사용자로 PostgreSQL 접속 시도, 인증 실패 | `docker-compose.yml`의 DB env 기본값을 단순화 |
| Private repo clone | Terraform startup script가 private GitHub repo를 인증 없이 clone 시도 | startup script가 app 배포 전 실패 | 로컬 `git archive` 업로드로 수동 배포 |
| SQL/DDL startup 비용 | Hibernate가 startup 시 table drop/create 및 SQL debug 로그 출력 | 기동 시간 증가, 로그량 증가 | 부하 테스트/운영 profile에서 DDL/logging 전략 분리 필요 |

---

## 상세 기록

### 1. VM 내부 소스 빌드 병목

초기 배포는 VM 안에서 Docker image를 직접 빌드했다. backend image build 과정에서 Gradle wrapper가 Gradle 배포본을 내려받고 의존성을 해석한 뒤 `bootJar`를 실행했다. `e2-micro`에서는 이 과정이 가장 큰 병목이었다.

관찰된 특징:

- Gradle daemon이 장시간 높은 CPU 사용률을 보였다.
- 빌드 중 SSH 명령과 로그 조회도 느려졌다.
- startup script가 생성한 2GB swap 덕분에 메모리 부족으로 죽지는 않았지만, CPU 병목이 명확했다.

판단:

VM baseline 목적은 병목 재현이므로 이번 구성은 학습 목적에 맞다. 하지만 반복 배포 구조로는 부적합하다. 다음 CI 단계에서는 VM에서 빌드하지 않고, GitHub Actions에서 image를 만들고 VM은 pull/run만 수행해야 한다.

### 2. Backend startup 지연

backend container는 생성된 뒤에도 `/actuator/health`가 바로 열리지 않았다. 로그 기준으로 `Started BackendApplication`까지 약 198초가 걸렸다.

주요 지연 구간:

- Spring context 초기화
- JPA repository scan
- Hibernate 초기화
- schema drop/create
- Security/Actuator endpoint 초기화

부하 테스트 영향:

Phase 1 k6 테스트 전에 backend warm-up을 반드시 완료해야 한다. 컨테이너가 `Up` 상태여도 애플리케이션 readiness가 끝난 것은 아니므로, `/actuator/health`의 `status=UP`, `db=UP`, `redis=UP` 확인 후 테스트해야 한다.

### 3. Docker Compose v1 호환성 문제

VM에는 Debian 패키지의 `docker-compose` v1이 설치되었다. 이 버전은 아래와 같은 중첩 env 기본값을 기대대로 해석하지 못했다.

```yaml
DB_USERNAME: ${DB_USERNAME:-${POSTGRES_USER:-ticketing}}
DB_PASSWORD: ${DB_PASSWORD:-${POSTGRES_PASSWORD:-ticketing}}
```

실제 backend 로그에서는 PostgreSQL 사용자명이 `ticketing}`로 해석되어 인증 실패가 발생했다.

적용한 수정:

```yaml
DB_USERNAME: ${DB_USERNAME:-ticketing}
DB_PASSWORD: ${DB_PASSWORD:-ticketing}
```

교훈:

Compose 파일은 로컬 Docker Compose v2뿐 아니라 VM의 v1에서도 동작할 수 있도록 단순한 env 문법을 우선 사용한다. 또는 startup script에서 Compose plugin v2 설치를 강하게 보장해야 한다.

### 4. Private repository clone 실패

Terraform startup script는 `app_repo_url`이 설정되어 있으면 VM에서 repository를 clone한다. 현재 GitHub repository가 private이어서 인증 없이 clone할 수 없었고, startup script는 app 배포 전에 실패했다.

이번 조치:

- 로컬에서 tracked source를 archive로 생성
- VM에 archive 업로드
- `/opt/virtual_room`에 압축 해제
- `.env` 수동 생성
- `docker-compose --env-file .env up -d --build` 실행

후속 방향:

단기적으로는 `app_repo_url = ""`로 VM만 만들고 수동 배포하는 절차를 명시한다. 중기적으로는 GitHub Actions가 image를 빌드하고 VM은 image pull만 수행하도록 바꾼다.

---

## 최적화 과제

| 우선순위 | 과제 | 기대 효과 | 적용 시점 |
|----------|------|----------|----------|
| P0 | GitHub Actions에서 backend/frontend Docker image build | VM CPU 병목 제거, 배포 시간 단축 | 다음 작업 |
| P0 | VM은 `docker pull` + `docker compose up -d`만 수행 | 반복 배포 안정화 | 다음 작업 |
| P1 | backend profile 분리 (`local`, `vm-baseline`, `prod`) | DDL/logging/actuator 설정을 환경별로 통제 | Phase 1 부하 테스트 전후 |
| P1 | Flyway `V1`/`V2` migration 도입 및 Hibernate `ddl-auto=validate` 전환 | versioned schema 변경, 개발 seed 1회 적용, 배포 재현성 확보 | 완료 — 2026-08-17 |
| P1 | Dev VM 기본 배포에서 Grafana/Prometheus/Loki 등 관측성 컨테이너 제외 | e2-micro 자원 경합을 제거하고 backend startup/smoke 안정화 | 완료 — 2026-08-17 |
| P1 | 관측성 전용 VM 또는 GKE Managed Observability로 이관 | 앱 workload와 telemetry 저장·조회 workload 분리 | k6 분석 필요 시 |
| P1 | Dev/Production 환경별 migration·DB 변경 절차 고도화 | 운영 데이터 변경 및 rollback 정책 명확화 | Phase 5 |
| P1 | SQL debug logging 비활성화 profile 추가 | startup/log overhead 감소 | Phase 1 결과 기록 후 |
| P1 | k6 전 warm-up/check 스크립트 추가 | 테스트 시작 조건 표준화 | Phase 1 부하 테스트 전 |
| P2 | Cloud SQL / Memorystore 분리 실험 | VM 내부 리소스 경쟁 제거 효과 비교 | Phase 1 결과 이후 |
| P2 | readiness/liveness 기준 문서화 | GKE 전환 시 probe 설정 근거 확보 | GKE 전환 전 |

---

## 다음 실행 기준

Phase 1 부하 테스트를 실행하기 전 아래 조건을 만족해야 한다.

```bash
curl http://34.64.249.157:8080/actuator/health
curl -I http://34.64.249.157:5173
```

확인 기준:

- backend `status`가 `UP`
- backend `components.db.status`가 `UP`
- backend `components.redis.status`가 `UP`
- frontend가 `200 OK`

---

## 결론

이번 VM baseline 배포는 성공했다. 동시에 단일 `e2-micro`에서 source build, Spring Boot startup, PostgreSQL, Redis, frontend가 모두 경쟁할 때 어떤 병목이 생기는지도 확인했다.

가장 먼저 개선할 부분은 애플리케이션 코드가 아니라 배포 경로다. 다음 단계에서는 GitHub Actions로 image를 미리 빌드하고, VM은 image pull과 container restart만 수행하도록 바꾸는 것이 우선이다. 그 다음 Phase 1 부하 테스트 결과를 기준으로 DB/Redis 분리, 락 전략, Redis 재고 관리, 대기열 구조를 순차 비교한다.
