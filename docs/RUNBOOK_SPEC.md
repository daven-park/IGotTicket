# Runbook Specification — 콘서트 티켓팅 시스템

## 현재 AWS 기준

이전에는 GCP에서 구현과 운영 검증을 수행했고 2026-11-17 사용자 확인에 따라 현재 작업 기준을 AWS로 전환했다.
실제 AWS EC2 상태, EKS 준비와 미실행 범위, 현재 자동화는 [클라우드 전환 기준](CLOUD_TRANSITION.md)을 따른다.
아래 GCP VM, GKE, Cloud SQL, Memorystore와 당시 운영 명령, 수치는 이전 설계와 검증 기록으로 보존한다.
이를 AWS 배포 완료나 현재 실행 지시로 해석하지 않는다.

## 이전 설계와 실행 기록

> 목적: 알림 발생 시 매번 같은 방식으로 원인을 좁히고, 조사 결과를 문서화한다.
> 기준: STCLab SRE 직무와 연결되는 런북 기반 운영 자동화 연습.

---

## 목표

- 장애 조사 순서를 Markdown 런북으로 표준화한다.
- 알림과 런북을 1:1로 연결한다.
- Python/Go/Shell 운영 도구가 런북 메타데이터를 읽고 필요한 조사 명령을 추천할 수 있게 한다.
- 추측성 원인 분석을 줄이고, 지표/로그/트레이스로 검증한다.

---

## 런북 위치

```
runbooks/
├── high-api-error-rate.md
├── high-db-pool-usage.md
├── queue-backlog-growing.md
├── redis-latency-high.md
└── pod-restart-loop.md
```

---

## 런북 템플릿

````md
# {Alert Name}

## Meta

scope: namespace=virtual-room
severity: warning|critical
tools: grafana,prometheus,loki,tempo,kubectl,gcloud
related_dashboards:
  - Virtual Room / Phase Comparison
  - Virtual Room / Queue Control
caution:
  - 운영 데이터 변경 명령 금지
  - 원인 확정 전 리소스 삭제 금지

## Symptoms

- 사용자가 보는 증상
- 시스템에서 관찰되는 증상

## First Checks

1. 현재 배포 버전 확인
2. 최근 30분 error rate 확인
3. p95 latency와 RPS 확인

## Investigation

### Metrics

- PromQL:

```promql
sum(rate(http_server_requests_seconds_count{status=~"5.."}[5m]))
```

### Logs

- Loki query:

```logql
{namespace="virtual-room", app="backend"} |= "ERROR"
```

### Traces

- Tempo에서 slow trace 확인

## Decision

| 조건 | 판단 | 조치 |
|------|------|------|
| DB pool pending 증가 | DB 병목 | admit rate 감소 검토 |
| Redis latency 증가 | queue 병목 | Redis 상태 확인 |
| 특정 API만 5xx | 애플리케이션 버그 | 최근 배포 diff 확인 |

## Recovery

- 안전한 완화 조치만 작성
- 데이터 변경이나 삭제가 필요한 조치는 사용자 승인 후 수행

## Postmortem Notes

- 원인
- 영향 범위
- 재발 방지
````

---

## 초기 런북 목록

| 런북 | 트리거 | 주요 확인 지표 |
|------|--------|----------------|
| `high-api-error-rate.md` | 5xx 비율 증가 | error rate, deployment revision, logs |
| `high-db-pool-usage.md` | DB pool 사용률 80% 초과 | HikariCP active/pending, slow query |
| `queue-backlog-growing.md` | 대기열 지속 증가 | waiting users, admit rate, active sessions |
| `redis-latency-high.md` | Redis p95 latency 증가 | Redis latency, ops/sec, timeout logs |
| `pod-restart-loop.md` | Pod restart 증가 | restart count, OOMKilled, container logs |

---

## 운영 자동화 도구 초안

위치:

```
scripts/ops/
├── diagnose_alert.py
└── collect_k8s_snapshot.sh
```

역할:

| 도구 | 역할 |
|------|------|
| `diagnose_alert.py` | alert name을 받아 관련 런북, PromQL, LogQL 후보 출력 |
| `collect_k8s_snapshot.sh` | namespace의 pod/event/deployment 상태를 읽기 전용으로 수집 |

원칙:

- 기본 동작은 읽기 전용이다.
- `kubectl delete`, `rollout restart`, DB update 같은 변경 작업은 자동화하지 않는다.
- 복구 명령은 런북에 설명만 두고 실제 실행은 사용자가 승인한 뒤 수행한다.

---

## AX 장애 대응 MSA 구성

Phase 8의 장애 대응 자동화는 GKE 내부의 별도 운영 도메인 서비스로 구현한다. 예매/대기열 서비스에 장애가 발생해도 장애 대응 서비스가 독립적으로 이벤트를 수집하고 상태를 추적할 수 있도록 `virtual-room-ops` namespace에 분리 배포한다.

| 서비스 | 역할 |
|--------|------|
| `alert-ingestor` | Grafana/Alertmanager/Cloud Monitoring webhook 수신, 표준 incident event 변환 |
| `incident-service` | incident 저장, deduplication, OPEN/ACKED/INVESTIGATING/MITIGATED/RESOLVED/CLOSED 상태 관리 |
| `diagnosis-service` | Prometheus, logs, traces, Argo CD revision을 조회해 장애 유형 후보 생성 |
| `runbook-service` | 장애 유형과 서비스 기준으로 Markdown Runbook 추천 |
| `notification-service` | Slack/Discord/Email 알림 발송과 에스컬레이션 |

기본 원칙:

- 자동 복구보다 감지, 증거 수집, Runbook 추천, 상태 추적을 우선한다.
- 진단 서비스의 기본 권한은 읽기 전용으로 제한한다.
- 변경성 조치, 예를 들어 rollback, scale 조정, queue admit rate 변경은 운영자 승인 후 수행한다.

---

## STCLab 직무 연결 포인트

- HolmesGPT/Robusta 같은 AIOps 도구를 바로 붙이기 전에 런북을 먼저 구조화한다.
- LLM이 사용할 수 있는 조사 범위와 금지할 추측을 런북 메타데이터로 제한한다.
- 자동화의 핵심은 모델 자체가 아니라 알림 라우팅, 중복 제거, 런북 품질, 읽기 전용 증거 수집이다.
