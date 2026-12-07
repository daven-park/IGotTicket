# GitOps Specification — 콘서트 티켓팅 시스템

2026-12-07 사용자 변경: 현재 테스트 실행은 [GKE develop CI/CD 연결 결과](evidence/gke-cicd-20261207/README.md)와 [운영 절차](GKE_CICD_RUNBOOK.md)를 따른다. develop만 실제 배포하고 main 앱은 검증만 한다. 아래 AWS/과거 GCP 설명은 해당 시점과 범위를 구분한다.

2026-12-07 [새 데이터 GKE 실제 전환](evidence/gke-fresh-start-20261207/README.md)은 후보 source의 고정 image와 Secret version을 native operator로 적용했다. DuckDNS와 평일 예약을 연결했으며 AWS 데이터 이전·main/develop 승격·legacy 자동 배포 활성화는 하지 않았다.

2026-12-07 [GKE 테스트 배포](GKE_CORE_GAME_SPEC.md)는 native operator 인증으로 Terraform과 guarded Kubernetes apply를 수행한다. 후보 CI는 cloud 권한 없이 검증만 하며 Argo CD·legacy pipeline을 활성화하지 않는다. 앱과 Secret은 [고정 release/version 절차](../deploy/gke-test/README.md)를 따른다. main/develop은 이 작업에서 변경하지 않는다.

2026-12-05 [GCP 테스트 실제 배포](evidence/gcp-test-release-20261205/README.md)는 후보 branch의 승인된 정확한 SHA에 한정한 일회성 이미지 게시와 수동 VM 배포다. 게시 후 WIF와 쓰기 권한을 회수했다. 기존 AWS 및 legacy GCP 자동 배포는 변경하지 않았다.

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

> 목적: GKE 배포를 수동 명령이 아닌 Git 변경과 Argo CD 동기화로 관리한다.
> 기준 환경: GitHub Actions, Artifact Registry, Helm, Argo CD, GKE.

---

## 목표

- PR 리뷰 → 테스트 → 이미지 빌드 → 매니페스트 변경 → Argo CD 배포 흐름을 만든다.
- 배포 변경 이력을 Git commit으로 남긴다.
- dev/prod 환경 차이를 Helm values로 분리한다.
- Secret은 Git에 저장하지 않고 GCP Secret Manager와 Workload Identity로 연결한다.

---

## 전체 흐름

```
[Pull Request]
    │
    ├─ GitHub Actions: test/build 검증
    │
    ▼
[main merge]
    │
    ├─ Docker image build
    ├─ Artifact Registry push
    └─ Helm values image tag update PR
            │
            ▼
[Argo CD]
    │
    ├─ Git diff 감지
    ├─ sync
    └─ GKE 배포
```

---

## 권장 디렉토리 구조

```
deploy/
├── helm/
│   └── virtual-room/
│       ├── Chart.yaml
│       ├── values.yaml
│       └── templates/
│           ├── backend-deployment.yaml
│           ├── backend-service.yaml
│           ├── frontend-deployment.yaml
│           ├── frontend-service.yaml
│           ├── ingress.yaml
│           ├── hpa.yaml
│           ├── pdb.yaml
│           └── service-monitor.yaml
├── environments/
│   ├── dev/
│   │   └── values.yaml
│   └── prod/
│       └── values.yaml
└── argocd/
    ├── virtual-room-dev.yaml
    └── virtual-room-prod.yaml
```

---

## MSA GitOps 배포 전략

GKE 전환 후에는 예매/대기열/장애 대응 기능을 서비스별 워크로드로 분리하고, 각 서비스의 이미지 태그와 설정 변경을 Git으로 추적한다.

| 그룹 | 서비스 | 배포 전략 |
|------|--------|----------|
| 사용자 서비스 | frontend, auth-service, concert-service, booking-service, queue-service | 서비스별 image tag, readiness/liveness probe 관리. 초기 backend HPA는 1/1로 고정하고 다중 Pod 안전 게이트 뒤 활성화 |
| 운영 자동화 서비스 | incident-service, alert-ingestor, diagnosis-service, runbook-service, notification-service | `virtual-room-ops` namespace에 독립 배포, 알림/런북 설정 Git 관리 |
| 관측성 | prometheus/grafana/otel-collector | dashboard, alert rule, service monitor를 GitOps로 관리 |

권장 방식:

- Helm chart는 공통 템플릿을 재사용하되 values는 서비스별로 분리한다.
- Argo CD Application은 app 서비스 그룹과 ops 서비스 그룹을 분리한다.
- 장애 대응 서비스 배포 변경은 예매 서비스 배포와 독립적으로 rollback 가능해야 한다.
- `diagnosis-service`는 Argo CD API 또는 Application 상태를 읽어 장애 이벤트에 최근 sync revision을 첨부한다.
- `backend`의 최초 dev values는 replica 1, HPA min/max 1을 명시한다. Redis/gateway 전역 login limiter, queue SSE Pub/Sub fan-out, scheduler leadership의 2 Pod 검증 전에는 이 값을 높이지 않는다.

---

## GitHub Actions

| Workflow | Trigger | 역할 |
|----------|---------|------|
| `test.yml` | PR | 백엔드 테스트, 프론트 빌드, 정적 검증 |
| `build.yml` | main push | Docker 이미지 빌드, Artifact Registry push |
| `deploy-dev.yml` | develop/main push | dev values image tag 업데이트 |
| `deploy-prod.yml` | release tag 또는 수동 승인 | prod values image tag 업데이트 |

---

## 이미지 태그 전략

| 환경 | 태그 | 설명 |
|------|------|------|
| dev | Git short SHA | 커밋 단위 추적 |
| prod | Git tag + SHA | 릴리즈 추적 |

예시:

```yaml
backend:
  image:
    repository: asia-northeast3-docker.pkg.dev/{project}/virtual-room/backend
    tag: "a1b2c3d"
```

---

## Argo CD 정책

| 환경 | Sync Policy | 비고 |
|------|-------------|------|
| dev | automated sync + selfHeal | 빠른 검증 |
| prod | manual sync 또는 승인 후 automated | 운영 안정성 우선 |

운영에서 `prune`은 리소스 삭제가 발생할 수 있으므로 도입 전 변경 범위를 반드시 확인한다.

---

## GCP Secret 연결 (목표 방식)

현재 dev는 bootstrap으로 Secret Manager 값을 Kubernetes runtime Secret에 주입했다.
아래 External Secrets/CSI 연동은 미구현 목표다. [실행 기록](PHASE6_MANAGED_DATA_AND_APP_DEPLOYMENT.md).

| 항목 | 방식 |
|------|------|
| Cloud SQL 접속 정보 | Secret Manager + External Secrets 또는 CSI Driver |
| JWT Secret | Secret Manager |
| Redis 접속 정보 | Secret Manager |
| GCP 권한 | GKE Workload Identity |

서비스 계정 키 파일을 컨테이너 이미지나 GitHub 저장소에 저장하지 않는다.

---

## 배포 전 체크리스트

| 항목 | 기준 |
|------|------|
| 테스트 | 백엔드 테스트와 프론트 빌드 통과 |
| 이미지 | Artifact Registry에 SHA 태그 존재 |
| Helm render | dev/prod values 렌더링 성공 |
| Diff | Argo CD diff에서 의도한 리소스만 변경 |
| Probe | readiness/liveness probe 설정 |
| Resource | requests/limits 설정 |
| Rollback | 이전 image tag 확인 가능 |

---

## 면접 설명 포인트

- 배포 대상은 GCP/GKE지만 운영 원리는 EKS 환경과 동일한 Kubernetes GitOps 패턴이다.
- CI는 이미지를 만들고 CD는 Git 상태를 GKE에 수렴시킨다.
- Secret과 cloud 권한은 Workload Identity로 분리해 장기 키 노출을 피한다.
- 배포 안정성은 Argo CD diff, probe, HPA, PDB, rollback 가능한 image tag로 확보한다.
