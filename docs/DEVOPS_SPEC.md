# DevOps Specification — 콘서트 티켓팅 시스템

2026-12-07 사용자 변경: 현재 테스트 실행은 [GKE develop CI/CD 연결 결과](evidence/gke-cicd-20261207/README.md)와 [운영 절차](GKE_CICD_RUNBOOK.md)를 따른다. develop만 실제 배포하고 main 앱은 검증만 한다. 아래 AWS/과거 GCP 설명은 해당 시점과 범위를 구분한다.

2026-12-07 [새 GCP 데이터의 GKE·DuckDNS 전환](evidence/gke-fresh-start-20261207/README.md)을 완료했다. AWS 데이터는 복사하지 않았고 core/game 앱 두 Pod와 별도 데이터 Pod, 443 고정 LB를 사용한다. 평일 예약과 기존 GCE 예약 해제, 실제 검증 범위는 해당 기록을 따른다.

2026-12-07 [GKE core/game 계약](GKE_CORE_GAME_SPEC.md)과 [전용 실행 절차](../deploy/gke-test/README.md)를 추가했다. [00시대 기반 배포 기록](evidence/gke-test-cutover-20261207/README.md)은 이전 상태이며 현재 실제 주소·운영은 위 새 데이터 전환 결과를 따른다. 새 GKE root는 기존 GCE/production state와 분리한다.

AWS/GCP의 Caddy 생성은 [공통 템플릿 계약](CADDY_TEMPLATE_SPEC.md)을 따른다. 주소·TLS·라우팅 입력을 명시하고 기존 생성 결과의 동등성을 검사한다.

2026-12-05 사용자 요청으로 [GCP 테스트 배포](GCP_TEST_DEPLOYMENT.md)를 수행했다. [실제 결과](evidence/gcp-test-release-20261205/README.md)의 소스·상태·범위를 따른다. 인프라 적용과 Ansible/Compose 앱 배포를 분리했으며 기존 AWS와 legacy GCP gate는 변경하지 않았다.

2026-12-02 offline proposal for review: [GCP test and production VM placement](GCP_VM_PLACEMENT.md).

## 현재 AWS 기준

이전에는 GCP에서 구현과 운영 검증을 수행했고 2026-11-17 사용자 확인에 따라 현재 작업 기준을 AWS로 전환했다.
실제 AWS EC2 상태, EKS 준비와 미실행 범위, 현재 자동화는 [클라우드 전환 기준](CLOUD_TRANSITION.md)을 따른다.
아래 GCP VM, GKE, Cloud SQL, Memorystore와 당시 운영 명령, 수치는 이전 설계와 검증 기록으로 보존한다.
이를 AWS 배포 완료나 현재 실행 지시로 해석하지 않는다.

## 이전 설계와 실행 기록

2026-11-17 [AWS EKS 이전 후보](../infra/aws/README.md)를 별도 구현 중이다. GCP 선언과 독립된 AWS chart이며 현재 미배포이며 원격 검증과 남은 gate는 해당 진입점을 따른다. 실제 적용 상태는 해당 진입점의 검증 기록을 따른다.

> 현재 상태 (2026-10-03): [Phase 6 단일 backend GKE dev baseline](PHASE6_EXIT_CRITERIA.md) 완료.
> 실제 앱은 Cloud SQL/Memorystore와 연결되고 Argo CD는 `phase6-gke`의 Helm 선언을 추적한다.
> 아래 VM 흐름은 기존 배포 경로, MSA/prod 구조는 목표 설계다. PR 병합만으로 Argo 추적 브랜치가 전환되지는 않는다.
> 다음은 [Phase 7 단일 Pod 한계 측정 → 안전한 확장 비교](PHASE7_SINGLE_POD_CAPACITY.md).

> 배포 환경: GCP
> IaC: Terraform
> 배포 방식: GitOps (ArgoCD)

---

## 관련 문서

| 문서 | 내용 |
|------|------|
| `docs/PLANNING.md` | 운영형 플랫폼 상위 기획, GKE MSA, AX 장애 대응 서비스 경계 |
| `docs/GITOPS_SPEC.md` | GitHub Actions, Helm, Argo CD 배포 상세 |
| `docs/OBSERVABILITY_SPEC.md` | Prometheus, Grafana, OpenTelemetry, 로그/트레이스/알림 |
| `docs/LOAD_TEST_SPEC.md` | GKE 배포 전후 부하 테스트 기준 |
| `docs/RUNBOOK_SPEC.md` | 알림 대응 런북과 운영 자동화 |

---

## 전체 아키텍처

```
[GitHub]
    │
    ├─ Push / PR
    │       │
    │  [GitHub Actions] ← CI 파이프라인
    │       │
    │       ├─ 테스트 실행
    │       ├─ Docker 이미지 빌드
    │       └─ Artifact Registry 푸시
    │
    └─ K8s 매니페스트 변경 (image tag 업데이트)
            │
       [ArgoCD] ← GitOps CD
            │
            └─ GKE 클러스터 자동 동기화
```

---

## GCP 인프라 구성

### VM Baseline (Phase 1 부하 테스트용)

> 최종 운영 목표인 GKE 전 단계로, 병목 재현과 트러블슈팅 기록을 위해 단일 최소 VM 배포를 먼저 사용한다.

| 리소스 | 용도 |
|--------|------|
| Compute Engine | `e2-micro` 기본값, Docker Compose로 frontend/backend/PostgreSQL/Redis 동시 실행 |
| 고정 External IP | 프론트/백엔드 접속 URL 고정 |
| VPC / Firewall | SSH, frontend `5173`, backend `8080` 최소 허용 |
| Startup Script | Docker/Git 설치, 선택적 repository clone, `docker compose up -d --build` 실행 |

Terraform 위치:

```
infra/vm-baseline/
├── main.tf
├── variables.tf
├── outputs.tf
├── terraform.tfvars.example
└── scripts/
    └── startup.sh.tftpl
```

실험 원칙:
- 단일 VM 안에서 애플리케이션과 DB/Redis가 자원을 경쟁하도록 두어 Phase 1 병목을 먼저 관찰한다.
- 부하 테스트 결과를 기록한 뒤 DB 분리, Redis 활용, 대기열, GKE/HPA 순서로 개선 효과를 비교한다.

### GKE Target (Phase 6 이후)

| 서비스 | 용도 |
|--------|------|
| GKE (Google Kubernetes Engine) | 애플리케이션 컨테이너 운영 |
| Cloud SQL (PostgreSQL) | 관계형 DB |
| Memorystore (Redis) | 대기열 / 캐시 |
| Artifact Registry | Docker 이미지 저장소 |
| Cloud Load Balancing | 외부 트래픽 분산 |
| VPC | 네트워크 격리 |
| GCS (Cloud Storage) | Terraform 상태 파일 저장 |
| Secret Manager | 환경변수 / 시크릿 관리 |
| Cloud Logging | 로그 수집 및 조회 |
| Cloud Monitoring | 인프라/알림 연동 |
| Managed Service for Prometheus | GKE 메트릭 수집 후보 |

---

## GKE MSA 서비스 구성

최종 운영 목표는 단일 backend 배포가 아니라 예매/대기열/장애 대응 도메인을 GKE 위의 독립 워크로드로 운영하는 것이다. 초기 Phase에서는 단일 backend로 기능을 검증하고, GKE/GitOps 단계에서 서비스 경계를 점진적으로 분리한다.

| 서비스 | Kubernetes workload | 책임 | 주요 의존성 |
|--------|---------------------|------|------------|
| Frontend | `deployment/frontend` | 사용자/관리자 UI | Ingress, Backend APIs |
| Auth | `deployment/auth-service` | 인증/JWT | Cloud SQL, Secret Manager |
| Concert | `deployment/concert-service` | 콘서트/좌석 조회와 관리 | Cloud SQL |
| Booking | `deployment/booking-service` | 예매 생성/취소, 좌석 정합성 | Cloud SQL, Memorystore |
| Queue | `deployment/queue-service` | Virtual Room 대기열, 토큰, SSE | Memorystore |
| Incident | `deployment/incident-service` | 장애 이벤트 저장과 상태 추적 | Cloud SQL |
| Alert Ingestor | `deployment/alert-ingestor` | Alert webhook 수신 | Grafana/Alertmanager/Cloud Monitoring |
| Diagnosis | `deployment/diagnosis-service` | 메트릭/로그/트레이스/Argo CD revision 기반 장애 유형 분석 | Prometheus, Logging/Loki, Tempo, Argo CD |
| Runbook | `deployment/runbook-service` | Runbook 검색과 추천 | Git repo, ConfigMap |
| Notification | `deployment/notification-service` | Slack/Discord/Email 알림 | Secret Manager, external webhook |

권장 namespace 분리:

```text
virtual-room-apps     # frontend, auth, concert, booking, queue
virtual-room-ops      # incident, alert-ingestor, diagnosis, runbook, notification
virtual-room-observe  # prometheus, grafana, otel collector 등
```

---

## Terraform 구조

```
infra/
├── main.tf
├── variables.tf
├── outputs.tf
├── backend.tf           ← GCS 원격 상태 저장
└── modules/
    ├── gke/             ← GKE 클러스터
    ├── cloudsql/        ← PostgreSQL
    ├── memorystore/     ← Redis
    ├── vpc/             ← 네트워크
    ├── artifact-registry/
    ├── secret-manager/
    └── observability/   ← Prometheus/Grafana/OTel 관련 리소스
```

### 상태 파일 관리 (GCS)
```hcl
# backend.tf
terraform {
  backend "gcs" {
    bucket = "ticketing-terraform-state"
    prefix = "terraform/state"
  }
}
```

### 환경 분리
```
infra/
├── envs/
│   ├── dev/
│   │   ├── main.tf
│   │   └── terraform.tfvars
│   └── prod/
│       ├── main.tf
│       └── terraform.tfvars
└── modules/
```

---

## GitOps — ArgoCD

> 상세 배포 전략은 `docs/GITOPS_SPEC.md`를 우선 확인한다.

### 리포지토리 구조
```
virtual_room/               ← 애플리케이션 코드
k8s/                        ← K8s 매니페스트 (별도 repo 또는 서브 디렉토리)
├── base/
│   ├── backend/
│   │   ├── deployment.yaml
│   │   ├── service.yaml
│   │   └── configmap.yaml
│   ├── frontend/
│   └── redis/
└── overlays/
    ├── dev/
    │   └── kustomization.yaml
    └── prod/
        └── kustomization.yaml
```

### ArgoCD 앱 등록
```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: ticketing-backend
spec:
  source:
    repoURL: https://github.com/{org}/k8s-manifests
    targetRevision: main
    path: overlays/prod
  destination:
    server: https://kubernetes.default.svc
    namespace: ticketing
  syncPolicy:
    automated:
      prune: true
      selfHeal: true
```

---

## CI 파이프라인 (GitHub Actions)

### 트리거
- `main` 브랜치 push → 운영 배포
- `develop` 브랜치 push → 개발 배포
- PR → 테스트만 실행

### 파이프라인 단계
```
PR 생성
  └─ test.yml
       ├─ 단위 테스트
       └─ 빌드 검증

main push
  └─ deploy.yml
       ├─ Docker 이미지 빌드
       ├─ Artifact Registry 푸시 (태그: git SHA)
       └─ k8s 매니페스트 image tag 업데이트 → ArgoCD 자동 동기화
```

### 파일 위치
```
.github/
└── workflows/
    ├── test.yml        ← PR 시 테스트
    └── deploy.yml      ← main push 시 빌드 + 배포
```

---

## K8s 리소스 구성

> 관측성 리소스와 대시보드는 `docs/OBSERVABILITY_SPEC.md` 기준으로 관리한다.

### Backend
```yaml
# deployment.yaml (요약)
resources:
  requests:
    cpu: "250m"
    memory: "512Mi"
  limits:
    cpu: "500m"
    memory: "1Gi"

env:
  - name: DB_URL
    valueFrom:
      secretKeyRef:
        name: db-secret
        key: url
  - name: REDIS_HOST
    valueFrom:
      configMapKeyRef:
        name: app-config
        key: redis-host
  - name: API_BASE_URL
    valueFrom:
      configMapKeyRef:
        name: app-config
        key: api-base-url   # 로컬: localhost:8080 / 운영: 도메인
```

### HPA (부하 테스트 대응)

아래 값은 다중 Pod 안전 게이트를 통과한 뒤의 목표값이다. 초기 GKE baseline은 `minReplicas: 1`, `maxReplicas: 1`로 고정한다. 현재 로그인 bulkhead는 JVM-local이고 queue SSE emitter/scheduler는 Pod-local이므로, Redis 또는 gateway 전역 limiter, Redis Pub/Sub fan-out, scheduler leadership을 구현·2 Pod 검증하기 전에는 HPA를 확장하지 않는다.

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
spec:
  minReplicas: 2
  maxReplicas: 10
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          averageUtilization: 70
```

---

## 시크릿 관리

| 시크릿 | 저장 위치 | 설명 |
|--------|----------|------|
| DB 접속 정보 | GCP Secret Manager | PostgreSQL URL, 계정 |
| Redis 접속 정보 | GCP Secret Manager | Host, Port, Password |
| JWT Secret | GCP Secret Manager | 토큰 서명 키 |
| GCP Workload Identity Provider | GitHub Secrets / GCP IAM | CI에서 Artifact Registry 푸시용 |

> 장기 서비스 계정 키 파일 사용은 피하고, GitHub Actions OIDC와 GKE Workload Identity 사용을 우선 검토한다.

---

## 도메인 / 환경변수

| 환경 | API Base URL | 설정 위치 |
|------|-------------|----------|
| 로컬 | `http://localhost:8080` | `.env.local` |
| 개발 | `https://dev.{domain}` | K8s ConfigMap (dev overlay) |
| 운영 | `https://api.{domain}` | K8s ConfigMap (prod overlay) |

> 도메인 확정 시 이 표와 `docs/API_SPEC.md` Base URL 동시 업데이트

---

## 구현 내역

> 인프라 구성 완료 시 아래 테이블에 추가

| 항목 | 구현 내용 | 날짜 | 비고 |
|------|----------|------|------|
| VM Baseline Terraform | 단일 GCE VM, VPC, subnet, 고정 IP, SSH/app firewall, Docker Compose startup script 구성 | 2026-06-23 | `infra/vm-baseline`, Phase 1 부하 테스트용 |
