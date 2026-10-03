> 과거 설계·인수인계 보관본. 현재 실행 기준이 아니다. [문서 지도](../README.md)

<!-- markdownlint-disable MD013 MD060 -->

# Architecture Readiness — GKE MSA / Virtual Room / AX Incident Response

> 목적: 후속 작업자가 `docs/PLANNING.md`, `docs/DEVOPS_SPEC.md`, `docs/GITOPS_SPEC.md`, `docs/OBSERVABILITY_SPEC.md`, `docs/RUNBOOK_SPEC.md`에 흩어진 아키텍처 결정을 빠르게 이어받을 수 있도록 현재 기준선, 결정 사항, 다음 작업 경계를 정리한다.

---

## 1. 현재 기준선

| 영역 | 현재 상태 | 근거 문서 |
|------|-----------|-----------|
| 제품 방향 | 콘서트 예매, NetFUNNEL 방식 Virtual Room, AX 기반 장애 대응을 결합한 운영형 플랫폼 | `docs/PLANNING.md` |
| 실행 단계 | Phase 6 단일 backend dev baseline 완료. Phase 7에서 단일 Pod 한계 측정 후 안전한 scale-out 비교 | `docs/PHASE6_EXIT_CRITERIA.md`, `docs/PHASE7_SINGLE_POD_CAPACITY.md` |
| GKE 현재 구조 | GKE + Cloud SQL + Memorystore + Artifact Registry + Secret Manager + GitOps dev 검증 완료. MSA 분리는 목표 구조 | `docs/DEVOPS_SPEC.md`, `docs/PHASE6_EXIT_CRITERIA.md` |
| 관측성 | Prometheus/Grafana/OpenTelemetry, booking/queue/infra SLI, 알림 기준 초안 | `docs/OBSERVABILITY_SPEC.md` |
| 런북/AX | 알림 → incident event → diagnosis → runbook 추천 → notification → 상태 추적 | `docs/RUNBOOK_SPEC.md` |

---

## 2. 아키텍처 결정 기준선

### 2.1 단계적 MSA 전환

초기 구현은 단일 `backend` Spring Boot 모듈을 유지한다. 서비스 분리는 GKE/GitOps 전환 시점부터 다음 순서로 진행한다.

1. `queue-service`: Virtual Room 대기열, 입장 토큰, SSE 상태 갱신을 Redis/Memorystore 중심으로 분리한다.
2. `incident-service` + `alert-ingestor`: 장애 이벤트 수신과 상태 추적을 예매 트래픽과 분리한다.
3. `diagnosis-service`, `runbook-service`, `notification-service`: 읽기 전용 증거 수집, 런북 추천, 알림 전송을 운영 도메인으로 확장한다.
4. `auth-service`, `concert-service`, `booking-service`: 예매 도메인은 부하 테스트와 데이터 정합성 검증 이후 분리한다.

### 2.2 Namespace 경계

| Namespace | 포함 서비스 | 운영 원칙 |
|-----------|-------------|-----------|
| `virtual-room-apps` | frontend, auth, concert, booking, queue | 사용자 트래픽 처리, HPA/서비스별 readiness 기준 적용 |
| `virtual-room-ops` | incident, alert-ingestor, diagnosis, runbook, notification | 장애 대응 워크로드, 예매 도메인 장애와 독립 배포 |
| `virtual-room-observe` | prometheus, grafana, otel collector 등 | 관측성 수집/대시보드/알림 경계 |

### 2.3 장애 대응 자동화 원칙

- 자동 복구보다 감지, 중복 제거, 증거 수집, Runbook 추천, 상태 추적을 우선한다.
- `diagnosis-service`의 기본 권한은 메트릭/로그/트레이스/Argo CD revision 조회에 필요한 읽기 전용 권한으로 제한한다.
- Rollback, scale 조정, queue admit rate 변경처럼 상태를 바꾸는 조치는 운영자 승인 후 수행한다.
- 장애 대응 서비스는 예매/대기열 서비스와 독립된 workload, secret, GitOps values를 가진다.
- `deploy/`와 `runbooks/` 디렉토리는 현재 스냅샷에 아직 없으므로, 후속 작업은 문서 참조를 실제 산출물로 생성하는 단계를 별도 작업으로 다룬다.

---

## 3. Follow-up 작업 큐

| 우선순위 | 작업 | 산출물 | 선행 조건 |
|----------|------|--------|-----------|
| P0 | GKE Terraform bootstrap과 GitOps repository/Helm 구조 생성 | `infra/envs/`, `deploy/` 또는 별도 GitOps repo | Phase 6 시작 |
| P0 | Cloud SQL·Memorystore·Secret Manager 연결 정책 확정 | Terraform variables, Secret Manager/Workload Identity 설계 | GKE baseline 배포 전 |
| P1 | GKE Helm/Kustomize 서비스 목록을 현재 MSA 경계와 맞춤 | 서비스별 chart/values, Argo CD Application | bootstrap 완료 후 |
| P1 | AX incident event schema 정의 | `docs/services/incident.md` 또는 `docs/API_SPEC.md` 보강 | alert-ingestor/incident-service 구현 전 |
| P1 | Runbook metadata schema 정의 | `docs/RUNBOOK_SPEC.md` 보강, `runbooks/` 템플릿 | Phase 8 착수 전 |
| P2 | 서비스별 SLO/SLI owner 지정 | `docs/OBSERVABILITY_SPEC.md` 보강 | metrics naming 확정 후 |

### 3.1 GKE replica 안전 게이트

초기 GKE 배포에서는 `backend` replica를 **1**로 고정한다. 현재 로그인 보호는 JVM-local `Semaphore`이고 SSE emitter registry도 Pod 메모리에 있으며 scheduler도 각 인스턴스에서 실행된다. replica를 둘 이상으로 늘리거나 HPA를 켜기 전에 아래 세 항목을 같은 revision에서 구현·검증해야 한다.

| 선행 작업 | 필요한 이유 | 완료 증거 |
|-----------|------------|-----------|
| Redis 또는 gateway 기반 전역 login rate limit/bulkhead | Pod 수만큼 로그인 permit이 늘어나는 것을 방지 | 2 Pod 동시 login burst에서 전역 429·`Retry-After`·공유 한도 확인 |
| Redis Pub/Sub 기반 queue SSE fan-out | scheduler와 SSE 연결 Pod가 달라도 READY/EXPIRED 이벤트를 전달 | 서로 다른 Pod의 scheduler/SSE 연결로 READY event 수신 및 종료 정리 확인 |
| scheduler leadership 또는 분산 단일 실행 보장 | 여러 scheduler가 같은 주기로 실행될 때 운영 책임을 명확히 제한 | leader 교체 후 admission rate·중복 전환·잔여 Redis key 검증 |

이 안전 게이트를 통과하기 전에는 HPA의 `minReplicas`와 `maxReplicas`를 모두 1로 둔다. 이는 GKE 도입을 막는 조건이 아니라, 단일 Pod GitOps baseline과 다중 Pod 확장 실험을 분리하는 운영 경계다.

---

## 4. 후속 작업자 경계

- Backend 구현자는 현재 Phase의 단일 `backend` 구조를 유지하고, 서비스 분리 전까지 도메인 패키지 경계를 명확히 둔다.
- Frontend 구현자는 Queue/Incident API가 아직 고정되지 않았음을 전제로 adapter/API layer를 통해 변경 충격을 줄인다.
- DevOps/GitOps 작업자는 `virtual-room-apps`, `virtual-room-ops`, `virtual-room-observe` namespace 분리와 서비스별 image tag/values 분리를 기준으로 삼는다.
- SRE/AX 작업자는 읽기 전용 진단과 런북 추천을 우선 구현하고, 자동 복구 명령은 기본 범위에서 제외한다.

---

## 5. 검증 체크리스트

후속 PR이나 작업 단위는 다음 질문에 답해야 한다.

- 변경이 현재 Phase의 단일 backend 전략을 깨지 않는가?
- GKE 전환 시 서비스 경계로 이동 가능한 패키지/API 경계를 유지하는가?
- Queue 관련 변경은 `queue:{concertId}:waiting`, `queue:{concertId}:active`, `queue:session:{uuid}`, `queue:token:{token}` 계약과 충돌하지 않는가?
- 관측성 변경은 booking/queue/infra SLI와 연결되는가?
- 장애 대응 변경은 읽기 전용 증거 수집과 운영자 승인 원칙을 지키는가?

## 6. Lightweight project team initialization lanes

> 기준일: 2026-07-10. 이 섹션은 가벼운 병렬 팀 작업이 같은 단계/아키텍처 기준을 공유하도록 하는 작업자 handoff 기준선이다.

### 6.1 Worker-1 orchestration lane

| 항목 | 결정 | 이유 |
|------|------|------|
| 현재 stop/go 기준 | Phase 5 metric contract와 Dev VM 관측성 검증을 먼저 고정한다 | Phase 6 GKE 전환 전 애플리케이션 신호와 비교 기준을 분리해 검증한다 |
| 아키텍처 기준 | 단일 `backend` 유지, GKE 전환 시 `queue-service`와 `incident/ops` 도메인부터 분리 | 현 구현 속도를 유지하면서 MSA/GitOps 전환 경계를 잃지 않기 위함 |
| GitOps 기준 | 아직 `deploy/` 산출물은 없으므로 문서 기준은 `docs/GITOPS_SPEC.md`와 `docs/DEVOPS_SPEC.md`가 source of truth다 | 실제 Helm/Kustomize 생성 전까지 추상 구조와 구현 상태를 분리한다 |
| AX 기준 | 자동 복구가 아니라 읽기 전용 증거 수집, Runbook 추천, 상태 추적이 기본 범위다 | 운영자 승인 없는 상태 변경 위험을 줄인다 |

### 6.2 Phase sequencing handoff

1. **Phase 1/2 evidence first**: `docs/LOAD_TEST_SPEC.md`와 `docs/ROADMAP.md`에 동일한 시나리오/데이터 reset 기준으로 baseline과 DB lock 비교 결과를 남긴다.
2. **Queue contract before UI success 판정**: Phase 4는 `availability -> queue enter -> queue status -> queue token -> booking` 계약이 backend와 frontend에서 함께 검증될 때 완료로 본다.
3. **Observability before autoscaling claims**: Phase 5~7은 p95 latency, 5xx rate, queue wait time, pending pod, scale-out time을 같은 revision 기준으로 추적한다.
4. **GitOps before GKE drift**: Phase 6부터는 service별 image tag/values, namespace(`virtual-room-apps`, `virtual-room-ops`, `virtual-room-observe`), Argo CD diff/sync 결과를 배포 증거로 둔다.
5. **AX after alert/runbook schema**: Phase 8은 alert event schema, runbook metadata, incident state model이 고정된 뒤 e2e 자동화로 확장한다.

### 6.3 Documentation consistency checklist

- Phase 상태 변경은 `docs/ROADMAP.md`와 `docs/PROGRESS.md`를 함께 갱신한다.
- 서비스/API/Redis/metric contract 변경은 해당 spec(`API_SPEC`, `BACKEND_SPEC`, `OBSERVABILITY_SPEC`)에 먼저 반영한다.
- GKE/MSA/GitOps 변경은 `docs/DEVOPS_SPEC.md`, `docs/GITOPS_SPEC.md`, 이 readiness 문서의 경계를 깨지 않는지 확인한다.
- AX/Runbook 변경은 자동 복구 제외, 읽기 전용 진단, 운영자 승인 원칙을 유지한다.

### 6.4 Immediate next actions

| 우선순위 | 다음 행동 | 산출물 |
|----------|-----------|--------|
| P0 | Metric contract와 환경별 관측성 운영 정책 고정 | `docs/OBSERVABILITY_SPEC.md`, `docs/OBSERVABILITY_OPERATIONS.md` |
| P0 | Phase 1/2 k6 재실행을 위한 데이터 reset 절차 고정 | `docs/LOAD_TEST_SPEC.md` 결과/절차 보강 |
| P0 | backend queue contract scaffold 범위 결정 | `docs/API_SPEC.md`, `docs/BACKEND_SPEC.md`, `docs/services/queue.md` 정합성 점검 |
| P1 | GitHub Actions image pre-build와 VM baseline 재배포 경로 확정 | `docs/VM_BASELINE_DEPLOYMENT_RETROSPECTIVE.md` 후속 항목 또는 workflow 초안 |
| P1 | GKE Helm/Kustomize 산출물 생성 시 namespace/service values ownership 확인 | `deploy/` 또는 GitOps repo 초안 |
