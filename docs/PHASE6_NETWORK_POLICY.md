# Phase 6 — NetworkPolicy 적용

## 원인과 개념

Argo CD Helm chart가 `argocd` namespace에 NetworkPolicy 4개를 생성했지만 GKE의
`addonsConfig.networkPolicyConfig.disabled=true`, node enforcement=false 상태였다.
NetworkPolicy는 통신 허용 규칙이며 Calico 같은 구현체가 실제 패킷을 제어한다.
정책 리소스만 존재하면 차단 효과가 없다.

## 수정 위치와 순서

`infra/modules/gke/main.tf`에서 control-plane addon과 node enforcement를 함께 켠다.

```hcl
addons_config {
  network_policy_config { disabled = false }
}
network_policy {
  enabled  = true
  provider = "CALICO"
}
```

1. `terraform -chdir=infra/envs/dev validate` 및 `plan`으로 변경 범위를 검증한다.
2. 적용 시 기존 노드가 재생성된다. 단일 backend replica는 이동 중 일시 중단될 수 있다.
3. Calico와 교체 노드 Ready, Argo CD Synced/Healthy를 확인한다.
4. 허용된 client와 허용되지 않은 client의 Argo Redis TCP 연결을 비교한다.
5. 공개 health 및 signup/login/availability/queue enter-exit smoke를 검증한다.

Terraform 적용 직후에도 기존 노드가 남아 Calico DaemonSet의 desired=0이면 완료가 아니다.
2026-09-25 KST에는 아래처럼 동일 버전으로 dev-pool 노드 교체를 요청했다.
이는 Terraform의 선언 버전을 바꾸지 않고 설정을 노드에 반영하는 운영 작업이다.

```bash
gcloud container clusters upgrade virtual-room-dev \
  --node-pool=dev-pool --cluster-version=1.35.8-gke.1036000 \
  --zone=asia-northeast3-a --project=virtual-room-504602
```

재실행 시 버전은 반드시 현재 node pool 버전으로 확인한다.

## 적용 범위

기존 정책은 Argo CD component의 ingress만 선택한다. 앱 namespace `virtual-room-dev`에
새로운 default-deny 정책을 추가하는 변경은 아니다. 앱의 Cloud SQL/Memorystore egress도
이 정책의 대상이 아니다. VPC 방화벽과 NetworkPolicy는 별도 계층이다.

앱 정책은 GCE Ingress/health check, DNS, Managed Prometheus, DB/Redis의 실제 경로를
고려해서 별도로 설계해야 한다. 브라우저의 `/api` 요청은 GCE Ingress에서 backend로 직접
들어가므로 frontend Pod만 허용하는 규칙으로는 충분하지 않다.

참고: https://cloud.google.com/kubernetes-engine/docs/how-to/network-policy

## 2026-09-25 KST 검증 결과

- Terraform: GKE 설정 1개 in-place 변경, `networkPolicy.enabled=true`, provider=CALICO.
- 새 노드 `gke-virtual-room-dev-dev-pool-021e785c-k193`: Ready, `projectcalico.org/ds-ready=true`.
- Calico DaemonSet rollout 성공.
- 노드 교체 operation은 2026-09-25 00:31:50 KST에 DONE. 이전 노드는 제거됐으며
  새 노드 1개만 Ready 상태로 유지된다. 최종 Terraform plan은 No changes.
- 활성화 전 앱 namespace 임시 Pod → Argo Redis: `NOAUTH Authentication required`, TCP 도달 확인.
- 활성화 후 같은 namespace → Argo Redis ClusterIP: 5초 timeout으로 차단 확인.
  Alpine `timeout`은 143을 반환한다(초기 검증의 124 예상값을 수정해 재검증).
- 허용 대상인 실제 `argocd-repo-server` → Argo Redis: TCP 연결 성공.
- Argo CD 두 Application 모두 Synced/Healthy, backend/frontend rollout 성공.
- 노드 이동 중 공개 health에서 일시 502 관측. 이후 signup/login/availability/queue enter-exit smoke PASS.
- 연결 시험용 임시 Pod 3개는 검증 후 삭제했다. 앱·예약 데이터는 이 연결 시험에서 수정하지 않았다.
  별도 앱 smoke는 기존 절차대로 테스트 계정 1개를 생성하고 queue session을 종료했다.
