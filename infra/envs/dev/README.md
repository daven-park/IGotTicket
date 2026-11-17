# Phase 6 GKE dev foundation

현재 실행 기준은 [AWS 전환 문서](../../../docs/CLOUD_TRANSITION.md)를 따른다.
이 문서의 GCP, GKE, GCE 구성과 명령은 이전에 수행한 구현과 검증 이력으로 보존하며 현재 적용 대상으로 사용하지 않는다.
AWS 후보와 실제 운영 상태를 이 과거 선언에서 추정하지 않는다.

실제 dev 인프라 코드. 기존 VM과 별도 VPC/state를 사용한다.
VPC/GKE에 더해 Cloud SQL, Memorystore, Artifact Registry와 monitoring dashboard를 관리한다.
앱·Argo CD·Ingress는 deploy/의 별도 배포 경로다. [완료 기록](../../../docs/PHASE6_EXIT_CRITERIA.md).

## 구성과 비용 경계

- 서울 asia-northeast3-a zonal Standard GKE, REGULAR release channel
- e2-standard-2 노드 1개(30GB pd-balanced), autoscaling 없음
- private node + Cloud Router/NAT를 통한 인터넷 image pull
- public Kubernetes API는 admin_cidrs의 /32만 허용; 관리자 IAM 인증도 필요
- 전용 node service account, Workload Identity, Shielded Nodes
- Cloud Logging, system monitoring, Managed Prometheus 활성화
- dashboard는 Terraform, PodMonitoring은 앱 Helm/GitOps로 관리
- 노드/디스크/NAT/네트워크/관측성 사용량은 비용 대상이다.
- 업그레이드 시 surge 노드 1개가 일시 추가될 수 있다. 단일 zone/노드는 HA 구성이 아니다.
- private node를 택해 NAT 비용이 추가된다. 예상 비용은 apply 전에 별도로 검토한다.
- node 계정에는 기본 node role과 Artifact Registry reader를 부여한다.

CIDR: nodes 10.60.0.0/24, pods 10.64.0.0/16, services 10.65.0.0/20,
control plane 172.20.0.0/28. 외부 네트워크 연결 전 중복을 확인한다.

## 실행 순서 (프로젝트 루트)

로컬 검증은 `terraform init -backend=false`, `terraform validate`,
`terraform test`로 수행할 수 있다. mock test에는 Terraform 1.7 이상이 필요하다.
mock plan은 실제 API 권한·quota·zone 용량을 검증하지 않는다.

먼저 infra/bootstrap의 안내대로 bucket/API를 생성한다.
bootstrap은 자신의 local state를 보관하며 dev state와 합치지 않는다.
serviceusage.googleapis.com 사용 권한과 API 활성화, ADC, billing/quota가 필요하다.

```bash
gcloud auth application-default login
cp infra/envs/dev/terraform.tfvars.example infra/envs/dev/terraform.tfvars
cp infra/envs/dev/backend.hcl.example infra/envs/dev/backend.hcl
# terraform.tfvars의 admin_cidrs와 backend.hcl의 bucket을 실제 값으로 수정
terraform -chdir=infra/envs/dev init -backend-config=backend.hcl
terraform -chdir=infra/envs/dev fmt -check
terraform -chdir=infra/envs/dev validate
terraform -chdir=infra/envs/dev plan -out=dev.tfplan
terraform -chdir=infra/envs/dev apply dev.tfplan
terraform -chdir=infra/envs/dev output -raw get_credentials_command
```

출력된 get-credentials 명령을 실행하면 kubectl context가 변경된다.
gke-gcloud-auth-plugin 설치가 필요하다. 명시적인 context로 검증한다.

```bash
kubectl --context=gke_virtual-room-504602_asia-northeast3-a_virtual-room-dev get nodes
kubectl --context=gke_virtual-room-504602_asia-northeast3-a_virtual-room-dev get pods -A
```

완료 기준: node Ready, system Pod 정상, Terraform 후속 plan에 의도하지 않은 변경 없음.
echo 및 실제 앱 배포 검증은 완료 기록에 있으며, 새 환경은 배포 후 별도 검증한다.
admin public IP가 바뀌면 admin_cidrs를 수정하고 Terraform apply한다.

2026-10-16 사용자가 자주 사용하는 접속 지점의 현재 `/32` 유지를 수락해 관리 API의 기존 항목을 보존한 직접 변경을 완료했다.
[실제 변경·접속 검증·유지/rollback 경계](../../../docs/evidence/phase7-single-pod/control-plane-access-20261016/README.md)를 따른다.
실제 tfvars/apply는 이번에 변경·실행하지 않았다. 이후 IaC 변경 전 `admin_cidrs`와 승인된 실제 ACL의 drift를 검토해야 하며,
이 문서가 apply 실행 지시는 아니다. IP 변경 시 현재 출구 IP를 다시 확인하고 넓은 CIDR로 대체하지 않는다.

## 정리

앱이 만든 Ingress/LoadBalancer Service 등을 먼저 제거하고 cloud LB 정리 완료를 확인한다.
dev terraform.tfvars의 deletion_protection을 false로 변경한 뒤 apply하여 state에 반영한다.
그 다음 dev 디렉터리에서 destroy plan을 검토하고 실행한다.
bootstrap bucket/API는 별도 state이므로 dev destroy에 포함되지 않는다.
기존 VM과 bootstrap을 대상으로 destroy하지 않는다.

## 근거

- https://cloud.google.com/kubernetes-engine/docs/how-to/private-clusters
- https://cloud.google.com/kubernetes-engine/docs/how-to/service-accounts
- https://registry.terraform.io/providers/hashicorp/google/6.50.0/docs/resources/container_cluster
