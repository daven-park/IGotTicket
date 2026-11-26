# Observability Specification — 콘서트 티켓팅 시스템

## 현재 AWS 기준

AWS EC2의 첫 관측성 구축 범위와 수락 기준은 [AWS EC2 관측성 구축 명세](AWS_OBSERVABILITY_SPEC.md)를 따른다.

이전에는 GCP에서 구현과 운영 검증을 수행했고 2026-11-17 사용자 확인에 따라 현재 작업 기준을 AWS로 전환했다.
실제 AWS EC2 상태, EKS 준비와 미실행 범위, 현재 자동화는 [클라우드 전환 기준](CLOUD_TRANSITION.md)을 따른다.
아래 GCP VM, GKE, Cloud SQL, Memorystore와 당시 운영 명령, 수치는 이전 설계와 검증 기록으로 보존한다.
이를 AWS 배포 완료나 현재 실행 지시로 해석하지 않는다.

## 이전 설계와 실행 기록

> 목적: Phase별 병목과 개선 효과를 수치로 설명하기 위한 관측성 설계.
> 기준 환경: GCP + GKE, Cloud SQL PostgreSQL, Memorystore Redis, OpenTelemetry Collector.
> 현재 Compose observability 구성은 GKE 이전 dev/pre-GKE 검증 환경이다. GKE 운영 전환 시에는 Cloud Logging과 Managed Service for Prometheus를 우선 사용하고, self-hosted 수집기는 필요할 때만 `virtual-room-observe` namespace에 배치한다.

---

## 목표

- 트래픽 폭주 상황에서 병목 지점을 추측이 아니라 지표로 확인한다.
- Phase 1~4의 개선 효과를 같은 기준으로 비교한다.
- 가상 대기실의 핵심 SLI를 정의하고 Grafana 대시보드로 시각화한다.
- 장애 알림이 발생했을 때 `docs/RUNBOOK_SPEC.md`의 런북으로 조사 흐름을 연결한다.

---

## 관측성 스택

| 영역 | 기술 | 용도 |
|------|------|------|
| Metrics | Spring Boot Actuator + Micrometer | 애플리케이션 메트릭 노출 |
| Metrics 수집 | Prometheus 또는 Google Cloud Managed Service for Prometheus | GKE 워크로드 메트릭 수집 |
| Logs | Cloud Logging, Loki | 애플리케이션/플랫폼 로그 조회 |
| Traces | OpenTelemetry Java Agent 또는 SDK, Tempo | 요청 흐름 추적 |
| Collector | OpenTelemetry Collector | 메트릭/로그/트레이스 파이프라인 통합 |
| Dashboard | Grafana | Phase별 지표 비교, 운영 대시보드 |
| Alert | Grafana Alerting 또는 Cloud Monitoring Alerting | 임계치 기반 알림 |

---

## GCP 기준 데이터 흐름

```
[Spring Boot Backend]
    ├─ Actuator / Micrometer metrics
    ├─ OpenTelemetry traces
    └─ structured logs
            │
            ▼
[OpenTelemetry Collector]
    ├─ metrics → Prometheus / Managed Service for Prometheus
    ├─ logs    → Cloud Logging / Loki
    └─ traces  → Tempo
            │
            ▼
[Grafana Dashboard + Alert]
            │
            ├─ dashboard: 운영자/SRE 시각화
            └─ alert webhook → alert-ingestor → incident-service → diagnosis/runbook/notification services
```

---

## 핵심 SLI

### API SLI

| 지표 | 설명 | 목적 |
|------|------|------|
| `http.server.requests` | API 요청 수, latency, status | 전체 API 상태 확인 |
| `http_server_duration_seconds{quantile="0.95"}` | p95 latency | 사용자 체감 성능 비교 |
| `http_5xx_rate` | 5xx 비율 | 서버 장애 감지 |
| `http_429_rate` | 대기실 진입/차단 비율 | 트래픽 제어 작동 확인 |

### Booking SLI

| 지표 | 설명 | 목적 |
|------|------|------|
| `booking_attempt_total` | 예매 시도 수 | 부하 규모 확인 |
| `booking_success_total` | 예매 성공 수 | 처리량 확인 |
| `booking_conflict_total` | 좌석 선점/중복 예매 충돌 수 | 동시성 문제 확인 |
| `booking_cancel_total` | 예매 취소 수 | 취소 플로우 확인 |

### Queue SLI

| 지표 | 설명 | 목적 |
|------|------|------|
| `queue_waiting_users` | 대기 중 사용자 수 | 대기열 규모 확인 |
| `queue_active_sessions` | 활성 세션 수 | 진입 허용량 확인 |
| `queue_admit_total` | 입장 허용 누적 수 | admission control 확인. rate는 `rate(queue_admit_total[window])`로 계산 |
| `queue_token_issued_total` | 발급된 입장 토큰 수 | 토큰 발급량 확인 |
| `queue_session_expired_total` | 만료된 WAITING/READY 세션 수 | 이탈/재시도 분석 |
| `queue_estimated_wait_seconds` | 예상 대기 시간 | 사용자 경험 지표 |

### Infra SLI

| 지표 | 설명 | 목적 |
|------|------|------|
| `hikaricp_connections_active` | DB active connection | Cloud SQL 병목 확인 |
| `hikaricp_connections_pending` | DB connection 대기 수 | 커넥션 풀 고갈 감지 |
| `redis_command_latency_seconds` | Redis 명령 latency | Memorystore 병목 확인 |
| `container_cpu_usage_seconds_total` | Pod CPU 사용률 | HPA 판단 근거 |
| `container_memory_working_set_bytes` | Pod memory 사용량 | OOM 위험 확인 |
| `kube_pod_status_unschedulable` | 스케줄링 실패 | GKE 노드 리소스 부족 확인 |

---

## Grafana 대시보드

| 대시보드 | 패널 |
|----------|------|
| Phase Comparison | RPS, p95 latency, error rate, booking success/sec, DB active connections |
| Queue Control | waiting users, active sessions, admit rate, token issued/expired, estimated wait |
| Backend Runtime | JVM memory, GC pause, thread count, HikariCP, API status code |
| Redis / Memorystore | command latency, ops/sec, memory usage, rejected connections |
| GKE Workload | pod CPU/memory, replica count, restart count, pending pods |

---

## Metric contract

Metric contract는 애플리케이션 계측 코드, Prometheus 쿼리, Grafana 패널, 알림 규칙이 같은 의미의 시계열을 사용하기 위한 기준이다. 이름뿐 아니라 타입, 증가·갱신 시점, 단위, 허용 label을 함께 고정한다.

### 공통 규칙

- Micrometer 코드는 dot notation을 사용하고, Prometheus에서는 underscore 이름으로 노출한다. 예: `booking.success` → `booking_success_total`.
- Counter는 이벤트가 실제로 완료되거나 판정된 시점에 증가시킨다. Gauge는 현재 상태를 나타내며 scheduler 또는 availability snapshot에서 갱신한다.
- 시간 값은 초 단위로 기록한다. HTTP latency는 Spring Boot 기본 `http_server_requests_seconds` 시계열을 사용한다.
- `user_id`, session UUID, queue token, request ID처럼 값이 무한히 늘어나는 값은 label로 사용하지 않는다. 상세 식별자는 구조화 로그 또는 trace에 남긴다.
- 동적 `concert_id` label은 queue gauge에만 사용하며, 콘서트 수가 통제되는 현재 단계의 bounded dimension으로 취급한다. 대규모 멀티테넌트 환경에서는 별도 집계 방식으로 재검토한다.

### Application metric catalogue

| Prometheus metric | 타입 | label | 증가·갱신 시점 | 용도 |
|---|---|---|---|---|
| `booking_attempt_total` | Counter | 없음 | `POST /api/bookings` 처리 시작 | 예매 압력 |
| `booking_success_total` | Counter | 없음 | DB 예매 확정 성공 후 | 실제 처리량 |
| `booking_conflict_total` | Counter | `reason` | Redis 선점 거절 또는 DB 충돌 판정 | 정합성 경쟁 |
| `booking_error_total` | Counter | `reason` | 예매 경로의 예상 밖 예외 | 장애 분류 |
| `booking_cancel_total` | Counter | 없음 | 예매 취소 처리 완료 | 취소 흐름 |
| `booking_reservation_total` | Counter | `outcome` | Redis 좌석 선점/확정/보상 처리. 불확실한 acquire timeout은 `unavailable`, `uncertain_released|uncertain_absent|uncertain_cleanup_failed`로 분류 | Redis 선점 상태 |
| `queue_enter_total` | Counter | `outcome=created\|reused` | queue enter 결과 확정 후 | 대기열 유입 |
| `queue_entry_contention_total` | Counter | `outcome=snapshot_unavailable\|retry_exhausted` | 재사용 snapshot 부재마다 / 제한 소진 시 | 입장·퇴장 경합과 503 구분; identity label 없음 |
| `queue_replace_total` | Counter | 없음 | 세션 교체 성공 후 | 다중 탭 교체 |
| `queue_takeover_total` | Counter | 없음 | owner takeover 성공 후 | 소유권 전환 |
| `queue_exit_total` | Counter | 없음 | 세션 삭제 성공 후 | 대기열 이탈 |
| `queue_admit_total` | Counter | 없음 | scheduler가 WAITING을 READY로 전환 | 초당 입장 허용량 |
| `queue_token_issued_total` | Counter | 없음 | READY token 발급 성공 후 | 입장권 발급량 |
| `queue_session_expired_total` | Counter | `status=waiting\|ready` | 세션 만료 정리 성공 후 | 대기/READY 이탈 |
| `queue_admission_total` | Counter | `outcome` | booking admission claim/소비/반환 판정 후 | token 사용 정합성 |
| `queue_active_sessions` | Gauge | `concert_id` | queue snapshot 갱신 시 | 현재 READY 세션 |
| `queue_waiting_users` | Gauge | `concert_id` | queue snapshot 갱신 시 | 현재 대기자 |
| `queue_estimated_wait_seconds` | Gauge | `concert_id` | queue snapshot 갱신 시 | 예상 대기시간 |

예시 PromQL:

```promql
sum(rate(booking_success_total[$__rate_interval]))
```

```promql
sum by (reason) (rate(booking_conflict_total[$__rate_interval]))
```

```promql
sum by (concert_id) (queue_waiting_users)
```

```promql
sum(rate(queue_admit_total[$__rate_interval]))
```

Spring Boot가 자동 제공하는 `http_server_requests_seconds_*`, `hikaricp_*`, JVM metric은 애플리케이션 custom metric과 별도 namespace로 유지하고, dashboard에서 함께 조합한다.

---

## 알림 기준 초안

| 알림 | 조건 | 연결 런북 |
|------|------|-----------|
| High API Error Rate | 5분간 5xx 비율 > 5% | `runbooks/high-api-error-rate.md` |
| High DB Pool Usage | 5분간 active connection > 80% | `runbooks/high-db-pool-usage.md` |
| Queue Backlog Growing | 10분간 대기열 증가 + admit rate 감소 | `runbooks/queue-backlog-growing.md` |
| Redis Latency High | Redis p95 latency > 50ms | `runbooks/redis-latency-high.md` |
| Pod Restart Loop | 10분간 restart count 증가 | `runbooks/pod-restart-loop.md` |

---

## 장애 대응 MSA 연동

관측성 시스템은 Phase 8의 장애 대응 서비스들과 webhook/API로 연결된다. 목표는 알림 발생 이후 운영자가 직접 여러 도구를 오가며 확인하는 과정을 줄이고, 장애 이벤트 생성부터 Runbook 추천까지의 흐름을 자동화하는 것이다.

| 관측성 이벤트 | 전달 대상 | 후속 처리 |
|--------------|----------|----------|
| Grafana/Alertmanager alert | `alert-ingestor` | 알림 payload 표준화, deduplication key 생성 |
| API 5xx / latency / DB pool metric | `diagnosis-service` | PromQL 기반 장애 유형 후보 분석 |
| 애플리케이션 로그 | `diagnosis-service` | 에러 로그와 trace id 후보 수집 |
| Trace slow span | `diagnosis-service` | 병목 API와 downstream 의존성 확인 |
| Argo CD sync/revision 정보 | `diagnosis-service` | 최근 배포 변경과 장애 발생 시점 비교 |
| 분석 결과 | `incident-service`, `runbook-service`, `notification-service` | 상태 저장, Runbook 추천, 알림 발송 |

장애 대응 서비스 자체도 별도 SLI를 가진다.

| 서비스 | SLI | 목적 |
|--------|-----|------|
| `alert-ingestor` | webhook receive count, failed parse count | 알림 수신 안정성 확인 |
| `incident-service` | open incident count, status transition latency | 장애 처리 병목 확인 |
| `diagnosis-service` | diagnosis duration, evidence collection failure count | 자동 분석 지연/실패 확인 |
| `runbook-service` | runbook match rate | Runbook 품질 확인 |
| `notification-service` | notification success/failure count | 알림 전송 신뢰성 확인 |


---

## 부하 테스트 검증 대시보드 체크리스트

`docs/LOAD_TEST_SPEC.md`의 k6 실행 결과는 동일한 타임윈도우의 관측성 지표와 묶어서 검증한다. 대시보드는 최소한 아래 패널을 제공해야 한다.

| 검증 질문 | 필수 지표/패널 | 해석 기준 |
|-----------|----------------|-----------|
| 요청량이 실제로 목표 부하에 도달했는가? | RPS, active VU, `http.server.requests` | k6 요청량과 서버 요청량이 같은 추세여야 함 |
| 사용자 체감 지연이 어디서 증가했는가? | k6 p95/p99, API p95, slow trace | k6와 서버 p95가 함께 증가하면 서버 병목, k6만 증가하면 네트워크/클라이언트 병목 의심 |
| 예매 정합성 문제가 재발했는가? | `booking_success_total`, `booking_conflict_total`, DB booked count | single-seat 성공 수가 1건 초과하면 회귀 |
| DB pool이 병목인가? | `hikaricp_connections_active`, `hikaricp_connections_pending`, DB CPU | pending 증가와 latency 증가가 같은 타임윈도우에 나타나는지 확인 |
| Redis/queue가 병목인가? | Redis latency, `queue_waiting_users`, `queue_admit_total`, `queue_estimated_wait_seconds` | backlog 증가 시 admit rate와 wait time이 함께 설명되어야 함 |
| admission control이 5xx를 대체했는가? | 5xx rate, 429 rate, queue active/waiting | Phase 4 이후 5xx 감소 없이 429만 증가하면 실패 |

### Evidence Bundle

부하 테스트 PR/작업 결과에는 다음을 함께 첨부한다.

1. k6 명령과 summary threshold 결과.
2. 테스트 시작/종료 시각과 배포 revision 또는 이미지 tag.
3. Grafana/Prometheus 링크 또는 캡처.
4. 예매 사후 정합성 확인 결과(중복 예매, 음수 재고, 성공 예매 수).
5. 병목 판단: API, DB, Redis, queue, platform 중 하나 이상으로 분류하고 근거 지표를 명시.


## 구현 단계

| 단계 | 내용 | Phase |
|------|------|-------|
| 1 | Actuator + Micrometer 활성화 | Phase 1 |
| 2 | booking/queue custom metric 추가 | Phase 2~4 |
| 3 | Prometheus scrape 설정 | Phase 5 |
| 4 | Grafana dashboard JSON 관리 | Phase 5 |
| 5 | OTel Collector 배포 | Phase 5~6 |
| 6 | Loki/Tempo 연동 | Phase 6 |
| 7 | Alert rule + Runbook 연결 | Phase 8 |


---

## Local VM/Compose 로그 대시보드 선구축

> 추가일: 2026-07-20
> 목적: Phase 1/2 dev VM 및 로컬 Docker Compose smoke 실패 시 SSH로 컨테이너별 로그를 수동 조회하기 전에, Grafana에서 backend/PostgreSQL/Redis/frontend 로그를 한 화면에서 검색한다.

### 구성 파일

| 구성 | 파일 | 역할 |
|------|------|------|
| Compose override | `docker-compose.observability.yml` | `grafana`, `loki`, `promtail` 로컬 기동 |
| Loki config | `observability/loki/config.yml` | 단일 노드 filesystem 저장소, TSDB schema |
| Promtail config | `observability/promtail/config.yml` | Docker socket 기반 `ticketing-*` 컨테이너 stdout/stderr 수집 |
| Grafana datasource | `observability/grafana/provisioning/datasources/loki.yml` | Loki datasource 자동 등록 |
| Grafana dashboard provider | `observability/grafana/provisioning/dashboards/dashboards.yml` | dashboard JSON 자동 로드 |
| Container logs dashboard | `observability/grafana/dashboards/container-logs.json` | 컨테이너별 로그, backend/postgres 장애 키워드, 로그량 패널 |

### 로컬 실행

```bash
docker compose -f docker-compose.deploy.yml -f docker-compose.observability.yml up -d
```

`docker-compose.deploy.yml`은 production Nginx frontend image(`FRONTEND_IMAGE`)를 사용하므로 VM 배포 형태와 같은 로그를 확인할 수 있다.

Grafana 접속은 localhost bind 또는 IAP/SSH 터널을 전제로 한다.

```text
http://localhost:3000
admin / admin
```

> 로컬 기본 비밀번호는 개발 편의 목적이다. 공유 VM이나 외부 공개 환경에서는 `.env`에 `GRAFANA_ADMIN_PASSWORD`를 별도로 지정한다.

### 자주 쓰는 LogQL

전체 ticketing 컨테이너 로그:

```logql
{container_name=~"ticketing-.+"}
```

백엔드 에러/부팅 실패 힌트:

```logql
{container_name="ticketing-backend"} |~ "ERROR|WARN|Exception|FATAL|failed|Connection|HikariPool|Hibernate"
```

PostgreSQL 인증/ready 힌트:

```logql
{container_name="ticketing-postgres"} |~ "FATAL|ERROR|password|authentication|database system|ready"
```

컨테이너별 로그량:

```logql
sum by (container_name) (rate({container_name=~"ticketing-.+"}[1m]))
```

### 현재 범위와 후속 작업

- Compose stack은 Dev VM 부하 테스트와 대시보드 쿼리 검증에만 사용하며 상시 운영하지 않는다.
- Promtail의 Docker socket read-only mount와 cAdvisor privileged host mount는 로컬/dev VM 전용이다. GKE에서는 동일 로그의 이중 수집을 피하고 GKE 관리형 logging agent/Cloud Logging을 우선 사용한다.
- Phase 5에서는 metric contract, Prometheus scrape, custom dashboard, alert 초안을 검증한다.
- GKE 전환 시 custom collector가 필요하면 `virtual-room-observe` namespace에 GitOps로 배치하고, 기본 운영 경로는 Cloud Logging/Managed Service for Prometheus로 둔다.


Phase 7의 선택적 입장 요청 event 로그·식별자 검증·기본 OFF·계측 경계는
[서버 진단 로그 계약](PHASE7_SERVER_TRACING.md#2026-10-06-요청-진단-로그-연결--로컬-구현-기본-off)을 따른다.
nonce를 metric label로 추가하지 않는다.
