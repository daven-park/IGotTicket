# Project Planning — 운영형 콘서트 예매 플랫폼

## 현재 AWS 기준

이전에는 GCP에서 구현과 운영 검증을 수행했고 2026-11-17 사용자 확인에 따라 현재 작업 기준을 AWS로 전환했다.
실제 AWS EC2 상태, EKS 준비와 미실행 범위, 현재 자동화는 [클라우드 전환 기준](CLOUD_TRANSITION.md)을 따른다.
아래 GCP VM, GKE, Cloud SQL, Memorystore와 당시 운영 명령, 수치는 이전 설계와 검증 기록으로 보존한다.
이를 AWS 배포 완료나 현재 실행 지시로 해석하지 않는다.

## 이전 설계와 실행 기록

> 본 문서는 프로젝트의 제품/기획 관점을 정리한다.  
> 상세 구현 명세는 `API_SPEC.md`, `BACKEND_SPEC.md`, `FRONTEND_SPEC.md`, `DEVOPS_SPEC.md`, `GITOPS_SPEC.md`, `OBSERVABILITY_SPEC.md`, `RUNBOOK_SPEC.md`를 따른다.

---

## 1. 프로젝트 한 줄 정의

콘서트 예매 서비스, NetFUNNEL 방식의 Virtual Room 대기열 시스템, AX 기반 장애 대응 서비스를 GKE 위의 MSA로 구성하고, GitOps 기반 배포와 관측성 파이프라인을 결합하여 트래픽 급증 상황을 관측·분석·대응할 수 있는 운영형 플랫폼을 만든다.

---

## 2. 프로젝트 목표

### 기존 목표

- 콘서트 목록/상세/좌석 선택/예매/취소 기능을 제공한다.
- 트래픽 폭주 상황에서 예매 API의 동시성 문제를 단계적으로 재현한다.
- DB Lock, Redis 재고 관리, Virtual Room 대기열을 순차적으로 도입하며 개선 효과를 수치로 비교한다.

### 확장 목표

- GitOps를 통해 배포 변경 이력과 운영 상태를 Git 기준으로 관리한다.
- 트래픽 급증 상황에서 발생할 수 있는 장애를 자동 감지한다.
- 장애 이벤트를 수집하고, 장애 유형을 분석한다.
- 장애 유형별 Runbook을 추천한다.
- 담당자에게 알림을 전송하고, 처리 상태를 추적한다.
- 최종적으로 단순 예매 서비스가 아니라 장애 관측과 대응 흐름을 포함한 운영형 플랫폼으로 발전시킨다.

---

## 3. 핵심 사용자와 사용 시나리오

| 사용자 | 목적 | 주요 기능 |
|--------|------|----------|
| 일반 사용자 | 콘서트 조회, 좌석 선택, 예매 진행 | 콘서트 목록/상세, 좌석 선택, 예매, 예매 내역 |
| 대기 사용자 | 트래픽 초과 시 순번을 확인하고 입장 대기 | Virtual Room 대기창, SSE 상태 갱신, 입장 토큰 |
| 관리자 | 콘서트와 예매/대기열 상태 관리 | 콘서트 CRUD, 대기열 설정, 대시보드 |
| 운영자/SRE | 장애 감지, 원인 조사, 대응 상태 관리 | 알림, 이벤트 수집, 장애 유형 분석, Runbook 추천, 처리 상태 추적 |

---

## 4. MSA 아키텍처 관점

최종 아키텍처는 GKE 위에서 예매 도메인, 대기열 도메인, 장애 대응 도메인을 독립 서비스로 분리하는 MSA 구조를 목표로 한다. Phase 6은 단일 Spring Boot backend의 GKE dev 운영 검증까지 완료했다. Phase 7에서 단일 Pod 한계 측정과 분산 제어·확장을 검증하며, MSA 분리는 별도 후속 범위다.

### 4.1 서비스 분리 초안

| 서비스 | 책임 | 주요 저장소/의존성 | 배포 단위 |
|--------|------|------------------|----------|
| `frontend` | 사용자/관리자 웹 UI | Backend API, Queue API, Incident API | React container |
| `auth-service` | 회원가입, 로그인, JWT 발급/검증 지원 | PostgreSQL, Secret Manager | Spring Boot service |
| `concert-service` | 콘서트/좌석 조회, 관리자 콘서트 CRUD | PostgreSQL | Spring Boot service |
| `booking-service` | 예매 생성/조회/취소, 좌석 선점 정합성 | PostgreSQL, Redis(Phase 3 이후) | Spring Boot service |
| `queue-service` | Virtual Room 대기열, 입장 토큰, SSE 상태 갱신 | Redis, PostgreSQL(optional) | Spring Boot service |
| `admin-service` | 운영/관리자 API aggregation | 각 도메인 서비스 | Spring Boot service 또는 BFF |
| `incident-service` | 장애 이벤트 저장, 상태 추적, 담당자 ACK/처리 흐름 관리 | PostgreSQL | Spring Boot service |
| `alert-ingestor` | Grafana/Alertmanager/Cloud Monitoring webhook 수신 | Incident Service | Lightweight API service |
| `diagnosis-service` | 장애 유형 분류, 관련 지표/로그/배포 revision 수집 | Prometheus, Loki/Cloud Logging, Tempo, Argo CD API | Worker/API service |
| `runbook-service` | 장애 유형별 Runbook 검색/추천, 진단 명령 후보 제공 | Git repo runbooks, ConfigMap | API service |
| `notification-service` | Slack/Discord/Email 알림 전송, 에스컬레이션 | Secret Manager, external webhook | Worker service |

> 포트폴리오 구현에서는 모든 서비스를 한 번에 분리하지 않는다. 먼저 `backend` 모듈 안에서 기능을 구현하고, GKE/GitOps 단계에서 장애 대응 도메인을 별도 서비스로 우선 분리한 뒤 예매 도메인의 서비스 분리를 점진적으로 진행한다.

### 4.2 GKE 기준 논리 아키텍처

```text
[Users/Admins]
      │
      ▼
[Cloud Load Balancer / Ingress]
      │
      ├── [frontend]
      │
      └── API routes
            ├── /api/auth      → auth-service
            ├── /api/concerts  → concert-service
            ├── /api/bookings  → booking-service
            ├── /api/queue     → queue-service
            ├── /api/admin     → admin-service
            └── /api/incidents → incident-service

[booking-service] ── PostgreSQL / Cloud SQL
[concert-service] ── PostgreSQL / Cloud SQL
[auth-service]    ── PostgreSQL / Cloud SQL + Secret Manager
[queue-service]   ── Redis / Memorystore

[Prometheus/Grafana/Cloud Monitoring]
      │ alert webhook
      ▼
[alert-ingestor] → [incident-service] → [diagnosis-service]
                                      ├→ [runbook-service]
                                      └→ [notification-service]

[GitHub Actions] → [Artifact Registry] → [Helm values Git repo] → [Argo CD] → [GKE]
                                          ▲
                                          └── diagnosis-service reads recent sync/revision info
```

### 4.3 장애 대응 서비스의 역할

장애 대응 기능은 예매 서비스 내부의 부가 기능이 아니라 별도 운영 도메인 서비스로 본다. 이 서비스들은 관측성 시스템, GitOps 시스템, 알림 채널을 연결한다.

| 흐름 | 담당 서비스 | 설명 |
|------|------------|------|
| Alert 수신 | `alert-ingestor` | Grafana/Alertmanager webhook payload를 표준 이벤트로 변환 |
| Incident 생성 | `incident-service` | 장애 이벤트 저장, 상태 OPEN 생성, deduplication key 관리 |
| 장애 분석 | `diagnosis-service` | 최근 메트릭/로그/트레이스/Argo CD revision을 수집해 장애 유형 후보 생성 |
| Runbook 추천 | `runbook-service` | 장애 유형과 서비스/심각도 기준으로 Runbook 추천 |
| 알림 전송 | `notification-service` | Slack/Discord/Email로 요약, 링크, 담당자 액션 전송 |
| 상태 추적 | `incident-service` | ACKED/INVESTIGATING/MITIGATED/RESOLVED/CLOSED 전이 관리 |

### 4.4 서비스 간 통신 원칙

- 사용자 요청 경로는 Ingress/API Gateway를 통해 각 도메인 서비스로 라우팅한다.
- 장애 대응 서비스는 운영 트래픽과 분리된 namespace 또는 별도 workload group으로 배포한다.
- Alert webhook 수신은 비동기 처리를 기본으로 하며, 장애 이벤트 저장 후 분석/알림은 worker에서 처리한다.
- 자동 복구 명령은 기본 범위에 포함하지 않는다. 우선은 읽기 전용 증거 수집, Runbook 추천, 상태 추적을 자동화한다.
- 서비스별 Helm chart 또는 values를 분리해 GitOps diff에서 변경 범위를 명확히 한다.

---

## 5. 제품 범위

### 5.1 콘서트 예매 도메인

- 회원가입/로그인/JWT 인증
- 콘서트 목록 조회와 검색
- 콘서트 상세 조회
- 좌석 조회와 선택
- 예매 생성/조회/취소
- 관리자 콘서트 생성/수정/삭제

### 5.2 Virtual Room 대기열 도메인

- 트래픽 초과 시 대기열 진입
- Redis 기반 waiting queue, active session, token 관리
- SSE 기반 대기 순번/상태 갱신
- 입장 허가 토큰 발급
- 대기열 설정값 관리
  - 최대 활성 세션 수
  - 초당 입장 허용 수
  - 토큰 TTL

### 5.3 GitOps 운영 도메인

- GitHub Actions 기반 테스트/빌드/이미지 푸시
- Helm values 또는 Kustomize manifest 변경을 통한 배포 선언
- Argo CD 기반 GKE 동기화
- dev/prod 환경 분리
- 배포 이력, diff, rollback 기준을 Git commit으로 추적

### 5.4 AX 기반 장애 대응 자동화 도메인

AX 기반 장애 대응 자동화는 관측성 데이터와 Runbook을 연결하여 장애 대응 워크플로우를 표준화하는 기능이다.

| 기능 | 설명 |
|------|------|
| 장애 감지 | Prometheus/Grafana/Cloud Monitoring 알림으로 이상 상태 감지 |
| 이벤트 수집 | 알림명, 심각도, 대상 리소스, 최근 배포 버전, 관련 지표/로그 링크 저장 |
| 장애 유형 분석 | API 5xx, DB pool 고갈, Redis latency, queue backlog, pod restart 등으로 분류 |
| Runbook 추천 | 장애 유형과 매핑된 Markdown Runbook 및 진단 명령 추천 |
| 알림 전송 | Slack/Discord/Email 등으로 장애 요약과 Runbook 링크 전송 |
| 처리 상태 추적 | OPEN → ACKED → INVESTIGATING → MITIGATED → RESOLVED 상태 관리 |
| 회고 기록 | 원인, 영향 범위, 조치, 재발 방지 항목을 postmortem 형태로 축적 |

### 5.5 콘텐츠 확장 도메인

> 2026-11-17 추가. 요구사항 ID, 수락 기준, 테스트 매핑과 구현 순서는 [콘텐츠 명세](CONTENT_SPEC.md)가 기준이다.

목표: 예매 직전에만 들르는 사이트가 아니라, 오픈을 기다리고 미리 연습하는 동안에도 방문하는 서비스로 만든다.
오픈 시각에 트래픽이 몰리는 상황은 기존 대기열·부하 실험 시나리오와 그대로 연결된다.

| 기능 | 사용자 가치 | 사용자 시나리오 | 우선순위 |
|------|------------|----------------|----------|
| 티켓팅 연습 게임 (PRAC) | 실제 오픈 전에 보안문자 입력과 좌석 클릭 속도를 연습한다 | 공연장을 고른다 → 라운드마다 6자리 보안문자를 입력한다 → 수천 석 중 1~4개 열린 좌석을 찾아 제한 시간 안에 예매하기를 누른다 → 라운드가 오를수록 좌석은 늘고 시간은 줄어든다 | 1 |
| 장르 카테고리 (GENRE) | 원하는 장르만 본다 | 목록에서 콘서트/뮤지컬/클래식/페스티벌 탭을 누른다 | 2 |
| 티켓오픈 예정 (OPEN) | 오픈 일정을 확인하고 정시에 들어온다 | 오픈 예정 목록에서 카운트다운을 본다 → 0이 되면 예매 버튼이 열린다 | 3 |
| 찜 (WISH) | 관심 공연을 모아 본다 | 카드의 하트를 누른다 → 마이페이지에서 목록을 본다 | 4 |
| 예매 랭킹 (RANK) | 지금 인기 있는 공연을 안다 | 메인의 일간/주간 랭킹을 본다 | 5 |

비목표: 연습 게임 서버 랭킹, 오픈 알림 발송(Push 미구현), 실제 공연장 좌석 번호 재현, 결제 연동.

성공 기준: 기능마다 수락 기준 테스트가 VM에서 통과하고, OPEN 도입 후 기존 대기열 E2E와 backend 회귀가 유지된다.

---

## 6. AX 장애 대응 워크플로우

```text
[트래픽 급증 / 장애 징후]
        │
        ▼
[Metrics / Logs / Traces 수집]
        │
        ▼
[Alert 발생]
        │
        ▼
[Incident Event 생성]
        │
        ├─ 알림명
        ├─ 심각도
        ├─ 영향 서비스
        ├─ 최근 배포 revision
        ├─ 관련 Grafana/Log/Trace 링크
        │
        ▼
[장애 유형 분석]
        │
        ├─ High API Error Rate
        ├─ High DB Pool Usage
        ├─ Queue Backlog Growing
        ├─ Redis Latency High
        └─ Pod Restart Loop
        │
        ▼
[Runbook 추천 + 알림 전송]
        │
        ▼
[운영자 ACK / 조사 / 완화]
        │
        ▼
[처리 상태 추적 + 회고 기록]
```

---

## 7. 장애 유형 초안

| 장애 유형 | 대표 증상 | 주요 원인 후보 | 추천 Runbook |
|-----------|----------|---------------|--------------|
| High API Error Rate | 5xx 증가, 예매 실패 증가 | 최근 배포 버그, DB/Redis 장애, 외부 의존성 실패 | `high-api-error-rate.md` |
| High DB Pool Usage | latency 증가, pending connection 증가 | DB 커넥션 풀 고갈, slow query, 락 대기 | `high-db-pool-usage.md` |
| Queue Backlog Growing | 대기열 지속 증가, 예상 대기 시간 증가 | admit rate 과소 설정, backend 처리량 부족, HPA 지연 | `queue-backlog-growing.md` |
| Redis Latency High | 토큰 발급 지연, 대기열 상태 갱신 지연 | Redis 부하, 네트워크 지연, command 병목 | `redis-latency-high.md` |
| Pod Restart Loop | 일부 API 간헐 실패, replica 불안정 | OOMKilled, 설정 오류, readiness 실패 | `pod-restart-loop.md` |

---

## 8. 처리 상태 모델

| 상태 | 의미 | 전이 조건 |
|------|------|----------|
| OPEN | 알림으로 장애 이벤트가 생성됨 | Alert 수신 |
| ACKED | 운영자가 장애를 인지함 | 담당자 ACK |
| INVESTIGATING | Runbook 기반 조사 진행 중 | 관련 지표/로그/트레이스 확인 시작 |
| MITIGATED | 임시 완화 조치가 적용됨 | admit rate 조정, rollback, scale 조정 등 |
| RESOLVED | 장애 영향이 종료됨 | 지표 정상화와 사용자 영향 해소 확인 |
| CLOSED | 회고와 재발 방지 항목 기록 완료 | postmortem 작성 완료 |

---

## 9. GitOps와 장애 대응 자동화의 연결

GitOps는 단순 배포 자동화가 아니라 장애 분석의 중요한 근거가 된다.

- 장애 이벤트에 최근 Argo CD sync revision을 포함한다.
- 장애 발생 전후의 Helm values, image tag, resource request/limit 변경 이력을 확인한다.
- 배포 변경으로 인한 장애가 의심되면 Argo CD diff와 Git commit을 Runbook 조사 항목에 포함한다.
- rollback이 필요한 경우 이전 image tag와 manifest revision을 기준으로 복구한다.
- 운영 자동화 설정도 Git으로 관리한다.
  - alert rule
  - runbook metadata
  - dashboard JSON
  - Helm values
  - Argo CD Application manifest

---

## 10. 단계별 확장 계획

| 단계 | 목표 | 결과물 |
|------|------|--------|
| Phase 1~2 | 예매 API와 DB 동시성 문제 재현/해결 | 예매 API, 락 전략, 부하 테스트 결과 |
| Phase 3 | Redis 기반 재고 관리 | Redis DECR, DB 부하 감소 비교 |
| Phase 4 | Virtual Room 대기열 도입 | Queue API, SSE, 입장 토큰, 대기창 UI |
| Phase 5 | 관측성 도입 | Metrics/Logs/Traces, Grafana Dashboard, Alert 초안 |
| Phase 6 | GitOps 배포 | GKE, Helm, Argo CD, GitHub Actions |
| Phase 7 | 단일 Pod 한계 → 안전한 확장 비교 | 단계적 지속 부하와 복구 측정 → 분산 제어·2 Pod 검증 → HPA only vs Queue + HPA 비교 |
| Phase 8 | AX 장애 대응 자동화 | Alert event, 장애 유형 분석, Runbook 추천, 알림, 상태 추적 |
| 병행 | 콘텐츠 확장 (5.5) | 연습 게임, 장르, 오픈 예정, 찜, 랭킹. Phase 7 gate와 무관한 frontend·단일 Pod 범위부터 진행 |

---

## 11. 최종 산출물

- 콘서트 예매 웹 서비스
- Virtual Room 대기열 시스템
- Phase별 부하 테스트 결과와 개선 근거
- GCP/GKE 기반 MSA + GitOps 배포 구조
- Prometheus/Grafana/OpenTelemetry 기반 관측성 구조
- AX 기반 장애 대응 자동화 MSA 워크플로우
- 장애 유형별 Runbook과 운영자 조사 도구
- 장애 처리 상태와 회고 기록 모델

---

## 12. 포트폴리오 설명 포인트

- 단순 CRUD 서비스가 아니라 트래픽 급증이라는 명확한 장애 상황을 전제로 설계했다.
- 동시성 제어, Redis, 대기열, 오토스케일링을 각각 왜 도입했는지 부하 테스트 수치로 설명할 수 있다.
- GitOps를 통해 배포 이력과 장애 분석 근거를 연결한다.
- 장애 대응 자동화는 자동 복구보다 감지, 분류, Runbook 추천, 상태 추적을 우선한다.
- 최종 목표는 예매 기능 구현이 아니라 운영 가능한 플랫폼 설계와 트러블슈팅 역량 증명이다.
