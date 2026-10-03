# Phase 6 관리형 데이터 서비스와 Virtual Room GKE 배포

## 최종 구조

```text
Internet
  -> GKE Ingress / GCP HTTP Load Balancer (136.69.111.25)
       -> /      frontend Pod
       -> /api   backend Pod (1 replica)
                    -> Cloud SQL PostgreSQL 16 (private IP)
                    -> Memorystore Redis 7.2 (private IP + AUTH)
```

기존 VM, VM의 PostgreSQL/Redis 컨테이너 및 데이터는 변경하지 않았다.
GKE와 관리형 데이터 서비스는 `virtual-room-dev` VPC의 Private Services Access를 사용한다.
두 관리형 서비스 모두 public IP가 없으며, Pod는 private IP로만 연결한다.

## 생성된 개발 환경 리소스

| 리소스 | 설정 |
|---|---|
| Cloud SQL | `virtual-room-dev-postgres`, PostgreSQL 16, `db-f1-micro`, single-zone, PD SSD 10GB, private IP, daily backup 7개 |
| Memorystore | `virtual-room-dev-redis`, Redis 7.2, Basic 1GiB, private services access, Redis AUTH |
| GKE 앱 | `virtual-room-dev` namespace, frontend/backend 각각 1 replica |
| Ingress | `/` → frontend, `/api` → backend; GCP LB health check 분리 |
| Artifact Registry | CI가 `phase6-gke-bce177e` 태그의 frontend/backend 이미지를 push |

Cloud SQL의 `db-f1-micro`와 Memorystore Basic은 학습용 dev 최소 구성이다.
Cloud SQL shared-core는 SLA 대상이 아니며, HA/PITR/Redis Standard는 부하·장애 실험 단계에서 별도로 올린다.
비용이 계속 발생하므로 실습을 멈출 때는 삭제 계획을 검토한다.

## GitOps 배포 경로

- Chart: `deploy/helm/virtual-room/`
- dev values: `deploy/envs/dev/virtual-room-values.yaml`
- Argo Application: `deploy/argocd/virtual-room-dev.yaml`
- Git revision: `c677316`
- Argo 상태: `Synced`, `Healthy`

Frontend는 `VITE_API_BASE_URL`을 빈 값으로 빌드하여 same-origin `/api`를 사용한다.
`phase6-gke`에서만 이 값을 비우도록 GitHub Actions를 조정했으며, develop/main VM 배포는 변경하지 않았다.
Artifact Registry pull에는 GKE node service account의 `roles/artifactregistry.reader`를 추가했다.

## 검증 결과

- Cloud SQL: backend Hikari 연결 및 Flyway V1~V3 validation 성공. DB는 `ticketing`, application user는 `ticketing`.
- Redis: GKE 내부 redis-cli AUTH smoke `PONG`.
- backend: `/actuator/health` readiness 통과, Pod `1/1 Running`, restart 0.
- GCP BackendService: backend Pod `HEALTHY`.
- frontend: `http://136.69.111.25/` HTTP 200.
- API: `http://136.69.111.25/api/concerts` HTTP 200, Cloud SQL의 Flyway seed data 반환.
- 실제 public API lifecycle: 새 테스트 사용자 signup/login, concert availability, Redis queue enter/exit 모두 통과.
  테스트는 좌석 선택·예매 확정을 호출하지 않았고 queue exit으로 일시 세션을 정리했다.
  signup 테스트 계정은 Cloud SQL에 보존되므로, 반복 실행 전용 dev 데이터임을 전제로 한다.

## 트러블슈팅 기록

1. Private Services Access의 첫 Terraform apply는 ADC 인증 토큰 오류로 중단됐다.
   private services address만 생성됐고 Cloud SQL/Redis는 생성 전이었다. ADC 확인 뒤 같은 Terraform state에서 재계획·재시도했다.
2. Cloud SQL은 `PENDING_CREATE`에서 약 11분 33초 후 `RUNNABLE`이 됐다. 생성이 긴 관리형 서비스 특성으로, 재생성하지 않고 상태를 관찰했다.
3. Redis 초기 backend의 `WRONGPASS`는 `gcloud redis instances get-auth-string` 기본 구조화 출력을 비밀번호로 저장한 오류였다.
   `--format='value(authString)'`만 Secret Manager version 2와 Kubernetes Secret에 반영했고, redis-cli `PONG`과 backend 재기동으로 복구했다.
4. 공인 IP 변경으로 GKE API 요청이 대기했다. Terraform 관리자 `/32`만 갱신했고 클러스터/노드/워크로드는 재생성되지 않았다.

## 시크릿 경계

- PostgreSQL 비밀번호: Secret Manager `phase6-gke-postgres-password`.
- Redis AUTH: Secret Manager `phase6-gke-redis-password`.
- GKE 런타임 Secret `virtual-room-runtime`에는 backend가 필요한 값만 있다.
- 비밀번호/Redis AUTH를 Git, Helm values, Terraform 변수나 문서에 기록하지 않았다.
- 현재 Kubernetes Secret 동기화는 bootstrap 명령으로 수행했다. 다음 보안 개선은 Workload Identity와 External Secrets 또는 Secret Manager CSI Driver로의 선언적 동기화다.
- `deploy/verify-virtual-room.sh`의 smoke 로그인 비밀번호는 실행마다 무작위 생성한다. 테스트 비밀번호를 Git에 저장하지 않는다.

## 남은 작업

- GKE queue 부하 baseline은 [실행 기록](PHASE6_GKE_LOAD_TEST.md)에서 완료했다. 실제 GKE 브라우저 E2E·예매 capacity는 이 완료 범위와 구분한다.
- Pod 2개 환경을 위한 Redis 기반 scheduler leadership, SSE fan-out, 전역 login limiter 검증.
- Cloud SQL HA/PITR 및 Memorystore Standard tier 장애 실험.
- Cloud Build 실행 권한 또는 GitHub Actions 기반 image 태그 업데이트 PR 자동화.
- echo 테스트 Ingress는 학습 검증용으로 아직 유지한다. 별도 LB 비용이 있으므로 더 이상 필요 없을 때 Argo Application을 중지한 뒤 정리한다.
