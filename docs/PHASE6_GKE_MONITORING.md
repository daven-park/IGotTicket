# Phase 6 — GKE 부하테스트 관측 기준

## 목적

`Virtual Room Dev - GKE Load Test` Cloud Monitoring 대시보드는 GKE 외부 부하테스트 결과를
Pod·Cloud SQL·Memorystore 상태와 같은 시간축에서 해석하기 위한 개발 환경의 기준 대시보드다.
콘솔에서 직접 만든 리소스가 아니라 Terraform의
`infra/envs/dev/monitoring-dashboard.json`과 `monitoring.tf`가 소유한다.

대시보드 URL은 다음으로 언제든 확인한다.

```bash
cd infra/envs/dev
terraform output -raw monitoring_dashboard_url
```

## 위젯과 해석

| 위젯 | Cloud Monitoring metric | 부하테스트에서 보는 신호 |
| --- | --- | --- |
| Backend CPU cores | `kubernetes.io/container/cpu/core_usage_time` | CPU limit 근접·포화 여부 |
| Backend memory used | `kubernetes.io/container/memory/used_bytes` | heap 증가·메모리 limit 근접 여부 |
| Backend container restarts | `kubernetes.io/container/restart_count` | OOM/CrashLoop·재시작 발생 여부 |
| Cloud SQL CPU utilization | `cloudsql.googleapis.com/database/cpu/utilization` | DB CPU 병목 가능성 |
| Cloud SQL PostgreSQL connections | `cloudsql.googleapis.com/database/postgresql/num_backends` | connection pool·연결 누수 징후 |
| Memorystore Redis memory usage ratio | `redis.googleapis.com/stats/memory/usage_ratio` | Redis `maxmemory` 근접·eviction 위험 |

각 filter는 개발 리소스만 대상으로 고정한다.

- GKE: cluster `virtual-room-dev`, namespace `virtual-room-dev`, container `backend`
- Cloud SQL: `virtual-room-dev-postgres`
- Memorystore: `virtual-room-dev-redis` primary

## 부하테스트 기록 절차

1. 대시보드의 시간 범위를 최근 1시간으로 열고, 테스트 시작 시각·`RUN_ID`·image tag를 기록한다.
2. `docs/PHASE6_GKE_LOAD_TEST.md`의 k6 명령을 실행한다. 예약·결제·좌석 점유는 격리 테스트 데이터 없이 실행하지 않는다.
3. k6의 요청 수, 실패율, p95, 429와 대시보드의 CPU·메모리·연결 수 변화를 같은 시간 창에서 비교한다.
4. GKE metric은 보통 1분 단위다. Cloud SQL metric은 샘플 뒤 최대 약 165초, Memorystore metric은 최대 약 240초 후 보일 수 있으므로,
   테스트 직후 빈 그래프만 보고 정상이라고 결론 내리지 않는다.
5. Pod 재시작·5xx·p95 악화가 보이면 Cloud Logging에서 같은 시간 창을 조회하고, 원인 가설·복구·재측정 결과를 부하테스트 문서에 추가한다.

## 애플리케이션 지표 수집

`deploy/helm/virtual-room/templates/podmonitoring.yaml`은 backend Pod의 named port `http`에서
`/actuator/prometheus`를 30초마다 내부 수집한다. dev values의 `monitoring.enabled=true`로
활성화하며, Argo CD AppProject에 `monitoring.googleapis.com/PodMonitoring`을 허용한다.
AppProject는 bootstrap 리소스이므로 `kubectl apply -f deploy/argocd/project-dev.yaml`로 반영한다.
PodMonitoring은 Git push 이후 Argo CD가 반영한다.

수집량을 제한하기 위해 HTTP 요청 시간, Hikari, queue 지표만 keep한다. endpoint는 공개
Ingress에 추가하지 않는다. managed collection이 활성화된 것만으로는 앱 지표가 수집되지 않으며,
PodMonitoring과 실제 Cloud Monitoring query 결과를 함께 확인해야 한다.

대시보드에는 API 초당 요청 수(상태별), API 평균 응답 시간, Hikari active/idle/pending,
concert별 queue waiting/active를 추가한다. 평균 응답 시간은 p95가 아니며, 현재 histogram bucket이
없으므로 서버 지표에서 p95를 계산하지 않는다. p95는 별도 k6 결과로 기록한다.

```bash
kubectl -n virtual-room-dev get podmonitoring virtual-room-dev-backend -o yaml
kubectl -n argocd get applications
```

Cloud Monitoring PromQL 검증 예시:

```promql
up{cluster="virtual-room-dev",namespace="virtual-room-dev"}
hikaricp_connections_active{cluster="virtual-room-dev",namespace="virtual-room-dev"}
queue_waiting_users{cluster="virtual-room-dev",namespace="virtual-room-dev"}
```

참고: https://cloud.google.com/stackdriver/docs/managed-prometheus/setup-managed

### 2026-09-25 KST 검증

- GitOps commit `2ab3082`: PodMonitoring `ConfigurationCreateSuccess=True` 및 Argo CD Synced/Healthy.
- Cloud Monitoring Prometheus API에서 `up=1`, Hikari active=1, pending=0,
  concert 1/2의 queue waiting=0 및 active=0을 조회했다(유휴 시점 값, 성능 수치 아님).
- HTTP/Hikari/queue 대시보드의 7개 쿼리가 실제 API에서 success와 시계열을 반환했다.
- Terraform으로 대시보드 1개 in-place 수정 완료. 요청 없는 구간의 평균 latency는
  분모가 0이므로 NaN/빈 그래프로 표시될 수 있다.
- Managed Prometheus에서는 metric name 정규식 조회가 거절되어 각 metric을 명시한
  별도 dataSet으로 구성했다.
- NetworkPolicy 노드 교체 뒤 새 backend Pod `virtual-room-dev-backend-6dccd59c98-tj562`에서도
  `up=1`과 공연별 queue 지표를 재확인했다. Terraform 최종 plan은 No changes.

## Terraform 검증 명령

```bash
cd infra/envs/dev
jq empty monitoring-dashboard.json
terraform fmt -check
terraform validate
terraform plan
```

대시보드 수정은 JSON과 Terraform으로만 수행한다. 콘솔에서 임시 수정했다면 다음 Terraform plan에서 drift가 보이는지 확인하고,
의도한 변경만 Git에 반영한다. `terraform destroy`는 이 개발 환경의 GKE·Cloud SQL·Memorystore까지 대상으로 삼을 수 있으므로
대시보드 제거 목적에 사용하지 않는다.
