# GKE 배포 선언

현재 실행 기준은 [AWS 전환 문서](../docs/CLOUD_TRANSITION.md)를 따른다.
이 문서의 GCP, GKE, GCE 구성과 명령은 이전에 수행한 구현과 검증 이력으로 보존하며 현재 적용 대상으로 사용하지 않는다.
AWS 후보와 실제 운영 상태를 이 과거 선언에서 추정하지 않는다.

현재는 실제 GKE의 네트워크 경로를 검증하는 **echo 테스트 서비스**만 배포한다.
Virtual Room 백엔드/프론트엔드/DB/Redis의 이전 완료를 의미하지 않는다.

## 개념과 경로

요청 경로: 인터넷 → GCP HTTP Load Balancer(Ingress) → NEG의 Pod IP:8080.
Service는 Pod 선택과 포트 연결을 선언하고, BackendConfig는 LB의 `/healthz` 검사를 설정한다.
Deployment는 Pod 개수와 교체를 관리한다. ConfigMap은 nginx 설정을 전달한다.
Helm은 이 리소스들을 하나의 release로 렌더링하고 설치한다.

- `helm/gke-echo/`: 공통 Chart와 리소스 템플릿
- `envs/dev/echo-values.yaml`: dev 전용 설정(외부 Ingress 활성화)
- `helm/gke-echo/values.yaml`: 이미지 digest, 리소스 제한 등 기본값

GKE Ingress는 `kubernetes.io/ingress.class: gce`를 사용한다.
kubectl의 일반적인 deprecated 경고와 달리, GKE용으로 이 annotation을 유지한다.
별도 nginx ingress controller는 설치하지 않는다.
[공식 GKE Ingress 문서](https://docs.cloud.google.com/kubernetes-engine/docs/concepts/ingress),
[BackendConfig 문서](https://docs.cloud.google.com/kubernetes-engine/docs/how-to/ingress-configuration).

## 초기 Helm 설치 순서 (저장소 루트, Argo CD 인계 전만)

```bash
helm lint deploy/helm/gke-echo -f deploy/envs/dev/echo-values.yaml
helm template echo-dev deploy/helm/gke-echo -f deploy/envs/dev/echo-values.yaml
helm upgrade --install echo-dev deploy/helm/gke-echo \
  -f deploy/envs/dev/echo-values.yaml \
  --namespace virtual-room-demo --create-namespace \
  --kube-context gke_virtual-room-504602_asia-northeast3-a_virtual-room-dev \
  --wait --timeout 10m
kubectl --context=gke_virtual-room-504602_asia-northeast3-a_virtual-room-dev \
  -n virtual-room-demo get pods,service,ingress
```

Helm 성공은 외부 LB 생성 완료를 보장하지 않는다. Ingress ADDRESS가 생긴 뒤 검증한다.

```bash
curl --fail --max-time 15 http://<Ingress-ADDRESS>/healthz
curl --fail --max-time 15 http://<Ingress-ADDRESS>/
```

예상 응답: 각각 `ok`, `virtual-room-gke baseline-v1`.
자동 재시도 검증은 저장소 루트에서 `bash deploy/verify-echo.sh`로 실행한다.
Pod Ready·restart·EndpointSlice 및 Ingress backend HEALTHY도 함께 확인한다.
LB 생성 초기에 BackendConfig/NEG 동기화 경고가 발생하면 후속 상태와 이벤트로 해소 여부를 확인한다.

## 보안 및 운영 경계

- 비민감 고정 문자열만 HTTP로 공개한다. 로그인/API를 올리기 전 도메인·TLS·접근 정책을 별도로 준비한다.
- 컨테이너는 non-root, 읽기 전용 root filesystem, capability 제거, 토큰 자동 마운트 해제.
- 이미지 digest 고정. 새 이미지 검증 후 digest를 갱신한다.
- 노드/NAT 외에 외부 LB 비용이 발생한다. 고정 IP 예약이나 DNS 등록은 하지 않는다.
- 기존 VM의 DB/Redis 및 방화벽은 변경하지 않는다.
- 2026-09-21 Argo CD에 인계했다. `phase6-gke`의 Chart/values 변경을 자동 동기화한다.
  인증·접속·복구 절차는 `argocd/README.md`를 따른다.
- 인계 이후에는 같은 리소스를 Helm CLI로 동시에 수정하지 않는다.

## 정리 (테스트 서비스를 중단하려는 경우만)

현재는 Argo CD가 관리하므로 먼저 Application 자동 동기화를 중지하고 삭제 계획을 확인한다.
아래 명령은 **인계 전 Helm 단독 관리 시의 절차**다. 지금 그대로 실행하면 selfHeal과 충돌한다.

```bash
helm uninstall echo-dev -n virtual-room-demo \
  --kube-context gke_virtual-room-504602_asia-northeast3-a_virtual-room-dev
```

Ingress 삭제에 따른 GCP LB/NEG 정리가 완료됐는지 확인한 뒤 클러스터 정리를 진행한다.
이 명령은 VM이나 GKE 클러스터 자체를 삭제하지 않는다.
