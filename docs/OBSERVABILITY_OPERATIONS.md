# Observability Operations Design

## 현재 AWS 기준

AWS EC2 수집 경로, 접근 범위와 원격 검증은 [AWS EC2 관측성 구축 명세](AWS_OBSERVABILITY_SPEC.md)를 따른다.

이전에는 GCP에서 구현과 운영 검증을 수행했고 2026-11-17 사용자 확인에 따라 현재 작업 기준을 AWS로 전환했다.
실제 AWS EC2 상태, EKS 준비와 미실행 범위, 현재 자동화는 [클라우드 전환 기준](CLOUD_TRANSITION.md)을 따른다.
아래 GCP VM, GKE, Cloud SQL, Memorystore와 당시 운영 명령, 수치는 이전 설계와 검증 기록으로 보존한다.
이를 AWS 배포 완료나 현재 실행 지시로 해석하지 않는다.

## 이전 설계와 실행 기록

> Phase 5 기준의 Dev VM 관측성 운영 정책과 Phase 6 GKE/GitOps 전환 경계.

## 1. 결정 요약

관측성은 애플리케이션과 함께 필요한 신호를 만들지만, 수집·저장·조회 계층은 환경별로 다르게 운영한다.

| 환경 | Metrics | Logs | Dashboard/Alert | 운영 원칙 |
|---|---|---|---|---|
| Local | Compose Prometheus | 선택적 Loki | Compose Grafana | 개발·쿼리 검증 때만 실행 |
| Dev VM | Prometheus + exporter | Loki/Promtail 선택적 | Grafana via IAP | 부하 테스트 window에만 활성화, 용량 상한 우선 |
| GKE | Managed Service for Prometheus 우선 | Cloud Logging 우선 | Cloud Monitoring 우선, Grafana 선택 | 수집기와 저장소의 self-hosting 최소화 |

Dev VM의 `docker-compose.observability.yml`은 최종 운영 스택이 아니다. Phase 5에서는 metric 계약과 dashboard 쿼리를 검증하는 ephemeral 도구로 사용하고, GKE 운영 전환 후에는 상시 VM 모니터링을 유지하지 않는다.

## 2. Dev VM 운영 정책

### 기본 상태

- 애플리케이션만 기본 기동한다.
- Prometheus, Grafana, Loki, Promtail, cAdvisor, PostgreSQL exporter는 평상시 중지한다.
- 부하 테스트 또는 장애 재현 window 직전에 observability Compose override를 함께 기동한다.
- 테스트 시작·종료 시각, image tag, observability 활성 여부를 evidence bundle에 기록한다.

```bash
docker compose -f docker-compose.deploy.yml \
  -f docker-compose.observability.yml up -d
```

테스트가 끝나면 컨테이너만 중지하고, 장기 보관이 필요하지 않은 local volume은 유지하지 않는다. VM 디스크가 부족할 경우 Prometheus/Loki/Grafana volume의 retention을 먼저 줄이고, 전체 Docker prune은 대상 확인 후 별도 승인한다.

### 리소스 보호

- 관측성 컨테이너에는 CPU/memory limit을 설정해 backend/PostgreSQL/Redis와 자원을 경쟁하지 않게 한다.
- Compose 관측성 기본 상한은 Loki 192MB/0.20 CPU, Promtail 64MB/0.10 CPU, cAdvisor 96MB/0.15 CPU, PostgreSQL exporter 64MB/0.10 CPU, Prometheus 256MB/0.30 CPU, Grafana 192MB/0.20 CPU다. VM 크기에 따라 더 낮추거나 일부 서비스를 끈다.
- Prometheus scrape interval은 부하 검증 목적에 필요한 수준으로 유지한다. 기본값은 10초이며 local retention은 6시간/256MB다.
- Loki local retention은 24시간이다. 장기 보관은 Dev VM volume에 맡기지 않는다.
- Loki에는 DEBUG/SQL 로그를 장기 수집하지 않는다. 부하 테스트 profile(`vm-load`)에서는 SQL DEBUG logging을 끈다.
- cAdvisor와 PostgreSQL exporter는 필요한 테스트에서만 켠다. 모두 켜면 e2-micro급 VM의 관측성 overhead 자체가 결과를 왜곡할 수 있다.
- Grafana/Prometheus/Loki 포트는 localhost bind와 IAP/SSH tunnel만 허용한다.
- Grafana 기본 비밀번호는 공유 VM에서 사용하지 않는다. password는 Secret Manager 또는 GitHub Environment Secret에서 주입한다.

### Dev VM에서 남길 최소 신호

부하 테스트 시 다음만 필수로 수집한다.

1. Spring Boot HTTP request count/latency/status.
2. booking/queue custom metric.
3. HikariCP active/idle/pending/max.
4. Redis 연결·명령 오류와 queue 상태.
5. PostgreSQL lock wait와 booked count 사후 검증.
6. backend의 WARN/ERROR 및 startup 로그.

## 3. GKE/GitOps 운영 목표

### 권장 데이터 흐름

```text
backend Pod / queue Pod
  ├─ /actuator/prometheus
  ├─ stdout/stderr structured logs
  └─ OpenTelemetry traces (Phase 6 이후)
        │
        ├─ Managed Prometheus → Cloud Monitoring
        ├─ GKE logging agent → Cloud Logging
        └─ Managed OTel 또는 observe namespace Collector → Cloud Trace
```

GKE에서는 애플리케이션이 stdout/stderr로 구조화 로그를 출력하고, GKE 관리형 로그 수집 경로를 사용한다. Dev VM의 Docker socket 기반 Promtail과 privileged cAdvisor mount를 GKE에 그대로 복사하지 않는다.

### `virtual-room-observe` namespace 경계

Phase 6에서 self-hosted component가 필요한 경우에만 아래 리소스를 이 namespace에 배치한다.

- Grafana: Git으로 dashboard JSON을 관리해야 할 때만 배치.
- OpenTelemetry Collector: 필터링·sampling·외부 exporter 제어가 필요할 때만 배치.
- Prometheus collector: Managed Prometheus로 충족되지 않는 scrape 요구가 있을 때만 배치.

Cloud Monitoring/Managed Prometheus를 기본으로 사용하면 Prometheus 저장소, retention, HA, sharding을 직접 운영하지 않아도 된다. Grafana를 추가하더라도 metric 저장소는 Cloud Monitoring/Managed Prometheus로 두고 Grafana는 조회·시각화 계층으로 제한한다.

### GitOps 소유권

| 구분 | 관리 위치 |
|---|---|
| GKE monitoring API/IAM/billing 연계 | Terraform 또는 플랫폼 bootstrap 저장소 |
| PodMonitoring/namespace/service account | Kubernetes manifest/Helm values |
| Grafana dashboard JSON | Git repository |
| Alert policy | Cloud Monitoring Terraform 또는 Grafana provisioning |
| Application metric name/label | `docs/OBSERVABILITY_SPEC.md` + backend code |
| Secret/password | Secret Manager/External Secrets, Git 저장 금지 |

Argo CD는 Git의 선언 상태를 GKE에 동기화하지만, secret 값을 Git에 복사하지 않는다. metric contract가 바뀌면 먼저 문서를 수정하고 backend, dashboard, alert 쿼리를 같은 PR/revision으로 변경한다.

## 4. 로그 설계

### 로그 레벨

| 환경 | `com.ticketing` | SQL | 목적 |
|---|---:|---:|---|
| Local | DEBUG | 필요 시 DEBUG | 기능 개발 |
| Dev VM smoke | INFO | OFF | 정상 동작·오류 확인 |
| Dev VM load | INFO | OFF | 부하 결과 왜곡 방지 |
| GKE production | INFO | OFF | 비용·노이즈 최소화 |

예상 가능한 경쟁 실패나 인증 거절은 WARN/ERROR stack trace를 반복 출력하지 않고 metric counter와 짧은 구조화 로그로 남긴다. 예외 stack trace는 장애 원인 조사에 필요한 서버 오류와 sampling된 대표 사건에 한정한다.

### 필드와 금지값

로그에는 다음의 bounded/common field를 우선 사용한다.

```text
timestamp, level, service, environment, event, outcome,
request_id, trace_id, endpoint, status, duration_ms
```

JWT, password, refresh token, queue token, 전체 request body, 개인정보는 기록하지 않는다. user/session 식별자가 조사에 필요하면 hash 또는 내부 trace context를 사용하고, metric label로 승격하지 않는다.

## 5. Alert 범위

Phase 5에서는 알림 rule의 초안과 쿼리를 검증한다. 실제 incident webhook과 Runbook 연결은 Phase 8 범위다.

로컬 검증 rule은 `observability/prometheus/alerts.yml`에 둔다. Alertmanager를 함께 운영하지 않으므로 현재 rule은 firing 조건과 label/annotation을 검증하는 목적이며, 알림 발송은 GKE/Cloud Monitoring 전환 시 별도로 연결한다.

| Alert | 기준 | Phase 5 처리 |
|---|---|---|
| High API Error Rate | 5분 5xx > 5% | PromQL/Cloud Monitoring query 검증 |
| High DB Pool Usage | active/max > 80%가 5분 지속 | query와 dashboard 검증 |
| Queue Backlog Growing | waiting 증가 + admit rate 감소 | queue metric 검증 |
| Redis Latency High | Redis p95 > 50ms | exporter/metric source 확인 |
| Pod Restart Loop | restart 증가 | Phase 6 GKE metric으로 전환 |

Alert는 사람에게 바로 상태 변경 명령을 실행하지 않는다. Phase 8에서 alert-ingestor와 diagnosis-service가 연결되더라도 기본 동작은 evidence 수집과 Runbook 추천이며, rollback·scale·admit rate 변경은 운영자 승인 후 수행한다.

## 6. 전환 체크리스트

### Phase 5 완료 결과

- [x] Dev VM 관측성 컨테이너를 상시 운영하지 않는 정책을 적용했다.
- [x] metric contract와 backend metric 이름이 일치한다.
- [x] Grafana query가 custom metric과 기본 Spring metric을 모두 조회한다.
- [x] 같은 revision의 부하 테스트 결과를 보관했다. e2-micro에는 Grafana를 상시 기동하지 않았으므로 dashboard 캡처는 Phase 6 GKE Managed Monitoring 재검증 산출물로 이관했다.
- [x] GKE에서 제거할 Docker socket/privileged 수집 방식을 명시했다.

### Phase 6 착수 당시 체크리스트 (과거 계획)

아래는 당시 계획이며 현재 미완료 목록이 아니다. Managed Prometheus·앱 지표·대시보드 검증은
[GKE 관측 기록](PHASE6_GKE_MONITORING.md)과 [완료 기준](PHASE6_EXIT_CRITERIA.md)을 따른다.
전용 observe namespace·전체 alert/Secret 자동 동기화까지 완료했다는 의미는 아니다.

- [ ] GKE project, billing, required APIs, IAM/Workload Identity를 준비했다.
- [ ] Managed Prometheus와 Cloud Logging 사용 여부를 확정했다.
- [ ] `virtual-room-observe`에 필요한 self-hosted component만 선택했다.
- [ ] PodMonitoring, dashboard, alert, secret 연결을 GitOps 경로에 넣었다.
- [ ] GKE 배포 후 동일 metric 이름으로 smoke와 부하 테스트를 재실행한다.
