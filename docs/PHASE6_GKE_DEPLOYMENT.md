# Phase 6 GKE dev 생성 기록

## 범위

- Project: `virtual-room-504602`
- Cluster: `virtual-room-dev`, zone: `asia-northeast3-a`
- 전용 VPC/subnet, Cloud Router/NAT, private node, 전용 node IAM 계정
- `dev-pool`: `e2-standard-2` 1개, 30GB pd-balanced
- Workload Identity, REGULAR release channel, 관리형 logging/monitoring
- API 접근은 로컬 tfvars의 관리자 공인 IPv4 /32로 제한한다.
- 기존 VM은 별도 리소스로 유지한다. 2026-10-03 기준 실제 앱은 GKE와 Cloud SQL/Memorystore에 연결됐고 Phase 6 dev baseline 검증을 완료했다. 아래 생성·echo 기록은 당시 실행 이력이다.

## 2026-09-20 적용 과정

1. 사용자 승인 후 bootstrap saved plan 적용: 13 added.
2. GCS bucket versioning/UBLA/public access prevention 확인, bootstrap 후속 plan 변경 없음.
3. dev GCS backend `phase6/dev` 초기화, saved plan: 8 add, 0 change, 0 destroy.
4. VPC/subnet/router/NAT/node service account/IAM 총 6개 생성.
5. 클러스터 생성에서 provider가 `node_locations` 중복 zone을 거절.
6. cluster의 `node_locations = [var.zone]` 제거. node pool의 명시적 zone은 유지.
7. 검증 후 재계획: 2 add, 0 change, 0 destroy. 같은 state에서 재시도.

## 트러블슈팅: zonal cluster의 node_locations

증상:

```text
when using a multi-zonal cluster, node_locations should not contain the original 'zone'
```

Terraform google provider에서 zonal cluster의 `location`은 primary zone이다.
클러스터의 `node_locations`는 추가 zone 설정이므로 같은 zone을 반복하지 않는다.
별도 node pool의 `node_locations`는 pool 배치 zone이므로 그대로 지정한다.
기존 mock plan 테스트와 validate는 생성 함수의 검증까지 수행하지 못해 이 문제를 놓쳤다.
실제 apply 실패 후 원인을 확인하고 이미 생성된 리소스는 보존한 채 재시도했다.

참고: [Terraform cluster reference](https://registry.terraform.io/providers/hashicorp/google/6.28.0/docs/resources/container_cluster)

## 검증 결과

| 항목 | 결과 |
|---|---|
| 재시도 apply | 2 added, 0 changed, 0 destroyed; 앞서 만든 6개 포함 총 8개 dev 리소스 관리 |
| 클러스터 | RUNNING, Kubernetes `1.35.8-gke.1036000` |
| 노드풀 | `dev-pool` RUNNING, `asia-northeast3-a` 단일 zone |
| 노드 | 1개 Ready, private IP `10.60.0.3`, external IP 없음 |
| API | `/readyz` 응답 `ok` |
| dev 후속 plan | `No changes`, exit 0 |
| bootstrap 후속 plan | `No changes`, exit 0 |
| 기존 VM | `ticketing-vm-baseline-app` RUNNING, 변경 없음 |
| 시스템 Pod | 2026-09-20 kube-system/gmp-system 전체 Pod Ready wait 통과 |

클러스터 생성/기본 pool 제거 약 8분 20초, 최종 dev-pool 생성 약 1분 1초.
GKE 인증 플러그인을 설치하고 get-credentials를 실행했다.
현재 kubectl context는 `gke_virtual-room-504602_asia-northeast3-a_virtual-room-dev`이다.
학습용 kind 작업에는 `--context=kind-virtual-room-learning`을 명시한다.

## 2026-09-21 접속 재검증

공인 IP가 변경되어 Kubernetes API 조회가 timeout됐다.
GCP API에서 cluster RUNNING 및 기존 관리자 /32를 확인했고,
현재 공인 IP로 로컬 tfvars의 admin_cidrs를 갱신했다.
계획은 0 add, 1 in-place change, 0 destroy이며 관리자 접근 목록만 변경한다.
관리자 IP 변경은 클러스터 장애나 node 재생성을 의미하지 않는다.

적용 완료: 0 added, 1 changed, 0 destroyed (22초).
재검증: 기존 노드 1개 Ready, 시스템 Pod 전체 Ready/Running 및 restart 0,
API /readyz=ok, 후속 Terraform plan 변경 없음(exit 0).

## 2026-09-21 Helm echo 및 외부 HTTP 검증

- Chart: `deploy/helm/gke-echo`, dev values: `deploy/envs/dev/echo-values.yaml`.
- Release `echo-dev` revision 2, namespace `virtual-room-demo`, status deployed.
- nginx stable-alpine의 확인된 image index digest를 고정했다. amd64 버전 1.30.5.
- Deployment 1 replica, non-root/read-only root filesystem, Pod 1/1 Running, restart 0.
- Service 80 → NEG Pod `10.64.0.13:8080`, BackendConfig `/healthz`, GCE Ingress.
- 외부 HTTP 주소: `http://34.49.101.79/` (임시 IP, 재생성 시 변경 가능).
- GCP backend HEALTHY. `/healthz` → `ok`, `/` → `virtual-room-gke baseline-v1`.
- Helm lint(default/dev), server dry-run, `nginx -t`, `bash -n`, `bash deploy/verify-echo.sh` 통과.
- Ingress 최초 생성 후 약 4분에 외부 smoke 통과. 초기 BackendConfig/NEG 동기화 경고와
  외부 reset/empty reply/404는 생성 완료 후 해소됐다. 리소스를 삭제하거나 재생성하지 않고 관찰했다.
- 기존 VM·DB·Redis 변경 없음. Argo CD 설치/저장소 인증/자동 동기화는 아직 수행하지 않았다.

후속 실행 완료: 비공개 Git 저장소 읽기 전용 인증, Argo CD 비공개 관리 UI 설치,
echo 인계 및 자동 sync/Git revert 복구를 검증했다. `docs/PHASE6_GITOPS_DEPLOYMENT.md` 참조.
후속 실제 앱 배포는 VM DB/Redis 연결 대신 Cloud SQL/Memorystore 구성으로 완료했다.
[관리형 데이터·앱 배포](PHASE6_MANAGED_DATA_AND_APP_DEPLOYMENT.md), [완료 기준](PHASE6_EXIT_CRITERIA.md) 참조.
현재 echo 검증은 예매 앱 배포 완료나 부하 처리 성능 검증이 아니다.
실행/검증/정리 명령은 `deploy/README.md`에 기록했다.

## 상태와 비용 관리

- tfvars/backend.hcl/저장 plan/state는 Git 제외.
- dev authoritative state: `gs://virtual-room-504602-tfstate/phase6/dev/default.tfstate`
- bootstrap local state는 별도이며 private GCS `phase6/bootstrap-backup/terraform.tfstate`에 수동 백업.
- 삭제 보호 true. 정리 시 앱의 LB 리소스를 먼저 제거하고 deletion_protection=false 적용 후 dev destroy 계획을 검토한다.
- 무료 크레딧 잔액·budget alert는 이번 실행에서 확인하지 않았다.
