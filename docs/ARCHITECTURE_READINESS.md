<!-- markdownlint-disable MD013 MD060 -->

# Architecture Readiness — GKE MSA / Virtual Room / AX Incident Response

> 목적: 후속 작업자가 `docs/PLANNING.md`, `docs/DEVOPS_SPEC.md`, `docs/GITOPS_SPEC.md`, `docs/OBSERVABILITY_SPEC.md`, `docs/RUNBOOK_SPEC.md`에 흩어진 아키텍처 결정을 빠르게 이어받을 수 있도록 현재 기준선, 결정 사항, 다음 작업 경계를 정리한다.

---

## 1. 현재 기준선

| 영역 | 현재 상태 | 근거 문서 |
|------|-----------|-----------|
| 제품 방향 | 콘서트 예매, NetFUNNEL 방식 Virtual Room, AX 기반 장애 대응을 결합한 운영형 플랫폼 | `docs/PLANNING.md` |
| 실행 단계 | Phase 2 착수, 단일 VM baseline에서 Phase 1/2 비교 부하 테스트 준비 | `docs/ROADMAP.md`, `docs/PROGRESS.md` |
| GKE 목표 구조 | Phase 6 이후 GKE + Cloud SQL + Memorystore + Artifact Registry + Secret Manager + GitOps | `docs/DEVOPS_SPEC.md`, `docs/GITOPS_SPEC.md` |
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
| P0 | Phase 1/2 부하 테스트 결과를 아키텍처 결정 근거로 기록 | `docs/LOAD_TEST_SPEC.md` 결과 표 업데이트 | VM baseline health 확인, k6 실행 |
| P0 | Queue service API와 Redis key contract 고정 | `docs/services/queue.md`, `docs/API_SPEC.md` 보강 | Phase 4 구현 착수 전 |
| P1 | GKE Helm/Kustomize 서비스 목록을 현재 MSA 경계와 맞춤 | `deploy/` 또는 별도 GitOps repo 구조 초안 | Phase 6 착수 시 |
| P1 | AX incident event schema 정의 | `docs/services/incident.md` 또는 `docs/API_SPEC.md` 보강 | alert-ingestor/incident-service 구현 전 |
| P1 | Runbook metadata schema 정의 | `docs/RUNBOOK_SPEC.md` 보강, `runbooks/` 템플릿 | Phase 8 착수 전 |
| P2 | 서비스별 SLO/SLI owner 지정 | `docs/OBSERVABILITY_SPEC.md` 보강 | metrics naming 확정 후 |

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
- Queue 관련 변경은 `waiting_queue`, `active_session`, `token`, `queue_config` 개념과 충돌하지 않는가?
- 관측성 변경은 booking/queue/infra SLI와 연결되는가?
- 장애 대응 변경은 읽기 전용 증거 수집과 운영자 승인 원칙을 지키는가?
