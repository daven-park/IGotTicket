# Phase 6 종료 기준 — GKE·GitOps 운영 전환

> 2026-10-03: 아래 정의한 **단일 backend 개발 환경의 운영 검증 기준 완료**.
> production 승격·MSA 분리·다중 Pod capacity 완료를 뜻하지 않는다.

## 목표

Phase 6의 목표는 단순히 Kubernetes에 컨테이너를 올리는 것이 아니다. Virtual Room을 다음의 **재현 가능한
개발 운영 경로**로 전환하는 것이다.

```text
Terraform → GCP managed infrastructure → Artifact Registry image
→ Helm values in Git → Argo CD sync → GKE workload
→ Cloud Monitoring / Cloud Logging → smoke · load · recovery evidence
```

이 단계에서 다중 replica/HPA로 처리량을 늘리는 것은 목표가 아니다. 대기열 scheduler, SSE fan-out, login limiter가
Pod 로컬 상태이므로 그 확장은 Phase 7의 별도 설계·검증 항목이다.

## Gate 현황

| Gate | 종료 기준 | 현재 상태 | 근거 |
| --- | --- | --- | --- |
| 플랫폼 IaC | VPC/NAT/private GKE/Artifact Registry/GCS state를 Terraform으로 관리 | 완료 | `infra/`, 실제 `terraform plan` no changes |
| 관리형 데이터 | Cloud SQL PostgreSQL, Memorystore Redis, Secret Manager runtime secret 연결 | 완료 | `virtual-room-dev` backend health 및 public auth/queue smoke |
| GitOps | private repo, read-only deploy key, Helm dev values, Argo auto sync/revert | 완료 | `virtual-room-dev` `Synced/Healthy`, Git commit 기반 rollout/revert |
| 실제 앱 전환 | frontend/backend가 GKE Ingress와 managed DB/Redis에 연결 | 완료 | `/`, `/api`, `/actuator/health`, signup/login/queue smoke |
| 배포 보안 | health 상세 정보 비공개, image tag 고정, runtime secret 비노출, startup log 비밀값 미출력 | 완료 | health `UP`만 공개, `d73917c` 이미지 rollout 후 generated-password 경고 제거 |
| NetworkPolicy 적용 | Argo CD 정책을 GKE에서 실제 적용 | 완료 | Calico 활성화, 비허용 client 차단·repo-server 허용 확인; `docs/PHASE6_NETWORK_POLICY.md` |
| 관리형 관측 | GKE/Cloud SQL/Redis dashboard와 로그 조사 경로 | 완료 | `google_monitoring_dashboard.gke_load_test`; 앱 PromQL 위젯 4개 추가 |
| GKE baseline | 공개 API·대기열 5/20 VU와 인증 overload/recovery 기록 | 완료 | `docs/PHASE6_GKE_LOAD_TEST.md` |
| 장애 복구 | CPU limit·Hikari startup fault를 GitOps revert로 복구하고 smoke 확인 | 완료 | L5/L6 기록, recovery `Synced/Healthy` |
| 애플리케이션 metric | `/actuator/prometheus`를 Managed Prometheus가 scrape하고 Hikari/queue/http 대시보드화 | 완료 | 2026-09-25 KST: GitOps PodMonitoring, `up=1`, HTTP/Hikari/queue Cloud Monitoring 조회 성공 |
| Redis 의존성 장애 | 안전한 격리 조건에서 Redis 지연/연결 실패 → 복구를 기록 | 완료 | `docs/PHASE6_REDIS_FAULT.md`: Redis 차단 503 → Git revert → 세션 복구·정리 PASS |
| 생존/의존성 검사 분리 | Redis 장애 시 readiness만 실패하고 liveness·프로세스 생존 유지 | 완료 | `docs/PHASE6_HEALTH_PROBES.md`: 격리 장애 80초 이상 restart=0; 10/03 dev 배포·smoke PASS |
| 100+ VU baseline gate | 인증과 queue를 분리한 100+ VU GKE 실험, 수치의 조건·한계 기록 | 완료 | L8: 100명 lifecycle/삭제 확인, API p95 1021.06ms, READY p95 20.40초, 429/5xx=0 |
| 테스트 데이터 정책 | 계정·JWT·queue session의 보존 및 정리 기준 | 완료 | `docs/PHASE6_TEST_DATA_POLICY.md`; 세션 즉시 정리, 계정 7일 보존 후 명단별 검토 |

## Phase 6 완료 판단

아래 네 항목을 충족해 2026-10-03에 Phase 6 dev baseline을 **완료**로 표시한다.

1. Managed Prometheus `PodMonitoring`으로 backend `/actuator/prometheus`를 내부에서 scrape하고, HTTP·Hikari·queue
   custom metric이 Cloud Monitoring에서 보인다.
2. Redis 의존성 장애를 실제 예약 데이터를 바꾸지 않는 격리 시나리오로 재현하고, health·로그·queue cleanup·GitOps
   recovery를 기록한다.
3. 100 VU 이상 GKE 대기열 실험을 authentication spike와 분리해 실행하고, 부하 생성 위치·Pod 수·DB/Redis 사양·p95·429·5xx를
   함께 기록한다. 이 값은 단일 replica 개발 환경의 **baseline**이며 서비스 capacity claim이 아니다.
4. 테스트 계정과 queue session의 보존·정리 정책을 문서화한다. 비밀값·JWT·password는 Git/로그/evidence에 넣지 않는다.

## Phase 7로 넘기는 것

첫 작업은 [단일 Pod 한계 측정](PHASE7_SINGLE_POD_CAPACITY.md)이다. Phase 6의 100 VU 단기 burst를
최대 capacity로 간주하지 않는다. 단계적 지속 부하·중단·복구 결과를 확보한 뒤 아래 확장 작업으로 이동한다.

- HPA, node autoscaling, scale-out time 및 pending Pod 비교
- backend 다중 replica를 가능하게 하는 scheduler leadership, login limiter, SSE fan-out의 Redis/공유 상태화
- Queue + HPA + Cluster Autoscaler의 역할 분리 실험

Phase 7 전에는 backend replica를 임의로 2 이상으로 올리지 않는다. 현재 대기열 상태 일관성을 깨는 scale-out은
성능 향상이 아니라 기능 회귀가 될 수 있다.
