# 단계별 진행 로드맵

> 트러블슈팅 경험을 쌓기 위해 의도적으로 문제를 발생시키고 해결하는 방식으로 진행.

---

## 현재 진행 Phase
> Phase 2 착수 (DB 동시성 해결 준비), 단일 VM baseline에서 Phase 1/2 비교 부하 테스트 준비 중
> GCP/GKE 기반 DevOps, GitOps, 관측성, 런북 문서화 진행 중

---

## 참조 문서

| 문서 | 용도 |
|------|------|
| `docs/PLANNING.md` | 운영형 콘서트 예매 플랫폼 상위 기획, GKE MSA, AX 장애 대응 워크플로우 |
| `docs/LOAD_TEST_SPEC.md` | Phase별 부하 테스트 시나리오와 결과 기록 기준 |
| `docs/OBSERVABILITY_SPEC.md` | Prometheus/Grafana/OpenTelemetry 기반 관측성 설계 |
| `docs/GITOPS_SPEC.md` | GitHub Actions + Helm + Argo CD + GKE 배포 전략 |
| `docs/RUNBOOK_SPEC.md` | 알림별 런북과 운영 자동화 도구 설계 |
| `docs/DEVOPS_SPEC.md` | GCP 인프라와 Terraform 상위 설계 |
| `docs/VM_BASELINE_DEPLOYMENT_RETROSPECTIVE.md` | VM baseline 배포 병목과 최적화 과제 |

---

## Phase 1 — 단순 구현 → 터트리기

| 항목 | 내용 |
|------|------|
| 목표 | 아무 보호 없는 티켓 예매 API 구현 |
| 구현 범위 | 회원가입/로그인, 콘서트 CRUD, 좌석 조회, 예매 API |
| 배포 환경 | GCE 단일 최소 VM + Docker Compose baseline |
| 의도적 문제 | 재고 음수, 중복 예매, DB 커넥션 풀 고갈 |
| 부하 | k6 500 동시 요청 |
| 상태 | 구현 완료, VM baseline 배포 완료 (부하 테스트 전) |

---

## Phase 2 — DB 동시성 해결

| 항목 | 내용 |
|------|------|
| 목표 | 비관적 락 or 낙관적 락 적용 |
| 구현 범위 | `@Lock(PESSIMISTIC_WRITE)` or `@Version` 적용 |
| 의도적 문제 | 락 대기 타임아웃, 응답속도 급락 |
| 교훈 | "락만으로는 트래픽 자체를 막을 수 없다" |
| 상태 | 착수 |

---

## Phase 3 — Redis 캐싱 + 재고 관리

| 항목 | 내용 |
|------|------|
| 목표 | Redis DECR로 재고 선점, DB 부하 분산 |
| 구현 범위 | Redis 재고 캐싱, DB 동기화 전략 |
| 의도적 문제 | 대규모 동시 접속 시 서버 다운 |
| 교훈 | "캐싱으로 DB는 보호했지만 서버 자체가 버티지 못한다" |
| 상태 | 대기 중 |

---

## Phase 4 — 가상 대기실 도입 (핵심)

| 항목 | 내용 |
|------|------|
| 목표 | Redis Queue + Token + Scheduler 구조 구현 |
| 구현 범위 | QueueFilter, Scheduler, SSE, 대기창 UI |
| Redis 구조 | `waiting_queue`, `active_session`, `token`, `queue_config` |
| 핵심 API | POST /queue/enter, GET /queue/status (SSE), GET /queue/token, POST /queue/exit |
| 의도적 문제 | 단일 서버 한계, 분산 환경 동기화 문제 |
| 상태 | 대기 중 |

---

## Phase 5 — 확장성 + 관측성

| 항목 | 내용 |
|------|------|
| 목표 | 분산 환경 대응 + 각 Phase 지표 비교 시각화 |
| 구현 범위 | Redis Pub/Sub or Lua Script, Prometheus + Grafana + OpenTelemetry Collector |
| GCP 구성 | GKE 워크로드 메트릭, Cloud Logging, Cloud Monitoring 연동 검토 |
| 참조 문서 | `docs/OBSERVABILITY_SPEC.md` |
| 상태 | 대기 중 |

---

## Phase 6 — GCP/GKE 배포 + GitOps

| 항목 | 내용 |
|------|------|
| 목표 | GCP 관리형 서비스를 사용해 Kubernetes 기반 MSA 운영 환경 구성 |
| 구현 범위 | GKE, Cloud SQL PostgreSQL, Memorystore Redis, Artifact Registry, Cloud Load Balancing, Secret Manager, 예매/대기열/장애 대응 서비스 워크로드 |
| IaC | Terraform + GCS backend |
| GitOps | GitHub Actions + Helm + Argo CD |
| 핵심 검증 | 서비스별 이미지 태그 기반 배포, Argo CD diff/sync, dev/prod values 분리, 장애 대응 서비스 독립 배포 |
| 참조 문서 | `docs/DEVOPS_SPEC.md`, `docs/GITOPS_SPEC.md` |
| 상태 | 대기 중 |

## Phase 6 이전 — VM Baseline 배포 실험

| 항목 | 내용 |
|------|------|
| 목표 | 최소 사양 단일 VM에서 병목을 먼저 재현하고 이후 구조 개선 근거 확보 |
| 구현 범위 | GCE VM, VPC, 고정 IP, firewall, Docker Compose startup script |
| IaC 위치 | `infra/vm-baseline` |
| 실행 서비스 | frontend, backend, PostgreSQL, Redis |
| 핵심 검증 | `/actuator/health`, 프론트 접속 완료, k6 Scenario A/B 예정 |
| 배포 회고 | `docs/VM_BASELINE_DEPLOYMENT_RETROSPECTIVE.md` |
| 다음 조치 | VM 내부 빌드 제거를 위한 GitHub Actions image build 설계 후 k6 부하 테스트 |

---

## Phase 7 — GKE 오토스케일링 + Admission Control 실험

| 항목 | 내용 |
|------|------|
| 목표 | 대기열 기반 트래픽 제어와 GKE 오토스케일링의 역할 분리 검증 |
| 구현 범위 | HPA, Cluster Autoscaler 또는 Node Auto Provisioning, queue admitRate 조정 |
| 비교 실험 | HPA only vs Queue + HPA vs Queue + HPA + Cluster Autoscaler |
| 핵심 지표 | p95 latency, 5xx rate, pending pod, scale-out 시간, queue wait time |
| 참조 문서 | `docs/LOAD_TEST_SPEC.md`, `docs/OBSERVABILITY_SPEC.md` |
| 상태 | 대기 중 |

---

## Phase 8 — 런북 기반 운영 자동화 / AIOps

| 항목 | 내용 |
|------|------|
| 목표 | GKE MSA 환경에서 알림 발생 시 장애 이벤트 수집, 유형 분석, Runbook 추천, 알림 전송, 상태 추적 자동화 |
| 구현 범위 | alert-ingestor, incident-service, diagnosis-service, runbook-service, notification-service, Markdown runbook, 읽기 전용 진단 스크립트 |
| 운영 도구 | Spring Boot/Python/Go/Shell 기반 장애 대응 서비스와 `scripts/ops/` |
| 핵심 원칙 | 자동 복구보다 증거 수집, 중복 알림 억제, 조사 경로 표준화 우선 |
| 참조 문서 | `docs/RUNBOOK_SPEC.md`, `docs/OBSERVABILITY_SPEC.md` |
| 상태 | 대기 중 |

---

## 부하 테스트 결과 기록

| Phase | 동시 요청 | 발생 문제 | 해결 방법 | 결과 |
|-------|----------|----------|----------|------|
| Phase 1 Smoke | 5 VU / 30s | 없음 | - | 공개 API smoke: 369 req, 실패율 0%, p95 199.62ms |
| Phase 1 Single Seat Smoke | 10 VU / 10s | 같은 좌석 동시 예매 시 409 충돌 89건 | DB unique constraint + BookingConflictException | 201 1건, 409 89건, 예상 밖 오류 0건, p95 935.99ms |
