<!-- markdownlint-disable MD013 MD060 -->

# Portfolio Readiness Notes

> 목적: 포트폴리오/문서 후속 작업자가 현재 프로젝트의 강점, 제약, 다음 보강 포인트를 빠르게 이어받도록 정리한다.

---

## 1. 현재 포트폴리오 메시지

이 저장소는 단순 CRUD 예매 앱이 아니라 다음 세 축을 함께 보여주는 운영형 콘서트 예매 플랫폼이다.

1. **Ticketing domain**: 콘서트 조회, 좌석 선택, 예매/취소, 관리자 CRUD.
2. **Virtual Room**: Redis 기반 대기열, 입장 토큰, SSE 상태 갱신으로 트래픽 급증을 제어하는 목표 구조.
3. **SRE/AX operations**: GKE MSA, GitOps, 관측성, 알림-런북-장애상태 추적까지 연결하는 운영 자동화 방향.

---

## 2. 이미 설명 가능한 증거

| 증거 | 포트폴리오에서 강조할 점 |
|------|--------------------------|
| `docs/PLANNING.md` | 제품 목표, MSA 서비스 경계, Virtual Room, AX 장애 대응 워크플로우가 정리되어 있음 |
| `docs/ROADMAP.md` | Phase 1부터 GKE/AX까지 단계적으로 병목을 만들고 해결하는 학습 로드맵 |
| `docs/PROGRESS.md` | 프론트엔드/백엔드/DevOps/SRE 문서 진행 상태를 한눈에 보여줌 |
| `docs/LOAD_TEST_SPEC.md` | 부하 테스트 시나리오와 Phase별 비교 기준 |
| `docs/DEVOPS_SPEC.md` | GCP, Terraform, VM baseline, GKE target 설계 |
| `docs/GITOPS_SPEC.md` | GitHub Actions, Helm, Argo CD 기반 배포 전략 |
| `docs/OBSERVABILITY_SPEC.md` | Prometheus/Grafana/OTel, booking/queue/infra SLI, 알림 기준 |
| `docs/RUNBOOK_SPEC.md` | 런북 기반 장애 조사와 읽기 전용 진단 원칙 |
| `docs/ARCHITECTURE_READINESS.md` | 후속 작업자가 따라야 할 GKE MSA/AX 아키텍처 기준선 |
| `infra/vm-baseline/` | 단일 VM baseline을 Terraform으로 재현 가능하게 구성 |

---

## 3. 문서화 제약과 주의점

- Phase 5 VM 기능 gate는 완료됐다. Phase 6 GKE/GitOps baseline과 다중 Pod 확장 전제는 아직 구현 전이므로, 실제 검증 범위와 **목표 아키텍처**를 구분해 표현한다.
- `deploy/`와 `runbooks/` 디렉토리는 아직 실제 산출물로 존재하지 않으므로, 구현 완료처럼 쓰지 않는다.
- Backend는 현재 단일 Spring Boot 모듈이 기준이며, 서비스 분리는 GKE/GitOps 단계의 후속 작업으로 설명한다.
- 장애 대응 자동화는 자동 복구가 아니라 읽기 전용 증거 수집, Runbook 추천, 상태 추적 중심으로 설명한다.
- Secret, Terraform state, `.env`, `terraform.tfvars` 같은 민감/로컬 파일은 포트폴리오 예시에도 포함하지 않는다.

---

## 4. 후속 문서 작업 후보

| 우선순위 | 작업 | 목적 |
|----------|------|------|
| P0 | README에 5문장 프로젝트 요약 추가 | 방문자가 프로젝트 의도를 즉시 이해하도록 함 |
| P0 | Phase 1~5 부하 테스트 결과를 표와 그래프로 정리 | 병목 재현 → 개선 근거를 포트폴리오 핵심 서사로 사용 |
| P1 | GKE target architecture 다이어그램 설명 보강 | `docs/architecture/` 이미지를 문서 흐름과 연결 |
| P1 | Virtual Room API/Redis contract 문서 보강 | Phase 4 구현 전에 서비스 경계를 명확히 함 |
| P1 | Runbook 샘플 1개 작성 | AX 장애 대응 방향을 실제 예시로 증명 |
| P2 | 포트폴리오용 Trouble Shooting 섹션 작성 | DB lock, Redis, queue, HPA 실험 결과를 사례화 |

---

## 5. 대기 상태

Task 5의 문서/포트폴리오 초기 준비 범위는 완료되었다. 다음 문서 작업은 리더가 README, 부하 테스트 결과 정리, Runbook 샘플, 또는 GKE/GitOps 산출물 중 우선순위를 지정한 뒤 진행한다.
