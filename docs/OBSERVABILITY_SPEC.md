# Observability Specification — 콘서트 티켓팅 시스템

> 목적: Phase별 병목과 개선 효과를 수치로 설명하기 위한 관측성 설계.
> 기준 환경: GCP + GKE, Cloud SQL PostgreSQL, Memorystore Redis, OpenTelemetry Collector.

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
| `queue_admit_rate` | 초당 입장 허용 수 | admission control 확인 |
| `queue_token_issued_total` | 발급된 입장 토큰 수 | 토큰 발급량 확인 |
| `queue_token_expired_total` | 만료된 토큰 수 | 이탈/재시도 분석 |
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

## 알림 기준 초안

| 알림 | 조건 | 연결 런북 |
|------|------|-----------|
| High API Error Rate | 5분간 5xx 비율 > 5% | `runbooks/high-api-error-rate.md` |
| High DB Pool Usage | 5분간 active connection > 80% | `runbooks/high-db-pool-usage.md` |
| Queue Backlog Growing | 10분간 대기열 증가 + admit rate 감소 | `runbooks/queue-backlog-growing.md` |
| Redis Latency High | Redis p95 latency > 50ms | `runbooks/redis-latency-high.md` |
| Pod Restart Loop | 10분간 restart count 증가 | `runbooks/pod-restart-loop.md` |

---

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

