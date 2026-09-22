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

## Terraform 검증 및 변경 규칙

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
