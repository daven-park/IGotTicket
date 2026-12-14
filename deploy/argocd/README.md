# Argo CD dev bootstrap

현재 실행 기준은 [AWS 전환 문서](../../docs/CLOUD_TRANSITION.md)를 따른다.
이 문서의 GCP, GKE, GCE 구성과 명령은 이전에 수행한 구현과 검증 이력으로 보존하며 현재 적용 대상으로 사용하지 않는다.
AWS 후보와 실제 운영 상태를 이 과거 선언에서 추정하지 않는다.

## 개념

- Repository Secret: 비공개 Git 저장소를 읽는 SSH 개인키. Git에는 저장하지 않는다.
- AppProject: 허용 저장소, namespace, 리소스 종류의 경계. 이번 프로젝트는 echo만 허용한다.
- Application: Git의 어떤 브랜치/Chart/values를 어느 클러스터에 반영할지 선언한다.
- Sync: Git 선언을 클러스터에 반영. selfHeal은 수동 변경을 Git 상태로 되돌린다.
- Healthy: 리소스 동작 상태. Synced와 별개이며 둘 다 확인해야 한다.

Argo CD는 Helm을 렌더링 도구로 사용한다. echo 인계 후 `helm upgrade/rollback/uninstall echo-dev`를
실행하지 않는다. 기존 Helm release Secret은 기록으로 남지만 최신 GitOps 상태를 나타내지 않는다.
Argo CD 자체는 아래 Helm release로 별도 관리한다.

## 설치 순서 (저장소 루트)

```bash
helm upgrade --install argocd argo-cd \
  --repo https://argoproj.github.io/argo-helm --version 10.9.2 \
  -f deploy/argocd/values-dev.yaml -n argocd --create-namespace \
  --kube-context gke_virtual-room-504602_asia-northeast3-a_virtual-room-dev \
  --wait --timeout 10m
```

1. 전용 ED25519 키를 생성하고 GitHub repo Settings → Deploy keys에 공개키만 등록한다.
   **Allow write access는 비활성화**한다. 개인 계정 PAT나 기존 개인 SSH 키를 재사용하지 않는다.
2. 개인키는 namespace `argocd`의 `virtual-room-repository` Secret에 등록한다.
   `type=git`, `url=git@github.com:daven-park/IGotTicket.git`, `sshPrivateKey` 필드와
   `argocd.argoproj.io/secret-type=repository` label이 필요하다. SSH host 검증은 끄지 않는다.
   2026-12-14 저장소 이름이 `daven-park/IGotTicket`으로 바뀌었다. 이미 설치된 클러스터는 이 Secret의 `url`을 새 주소로 바꾼 뒤(키는 그대로) 선언을 다시 적용해야 새 `repoURL`과 자격 증명이 맞는다. 클러스터 변경이므로 사용자 승인 후 실행하고 `argocd app get virtual-room-dev`로 `Synced/Healthy`를 확인한다.
3. Chart와 values를 원격 Git 브랜치에 올린 다음 아래 선언을 적용한다.

```bash
kubectl --context=gke_virtual-room-504602_asia-northeast3-a_virtual-room-dev \
  apply -f deploy/argocd/project-dev.yaml -f deploy/argocd/echo-dev.yaml
kubectl --context=gke_virtual-room-504602_asia-northeast3-a_virtual-room-dev \
  -n argocd get applications
bash deploy/verify-echo.sh
```

정식 환경 매핑은 `develop=dev`, `main=production`이다. dev Application은 develop을 추적한다.
초기 검증은 phase6-gke에서 수행했다. 변경 선언의 develop 병합 확인 후 실제 Application에 적용한다.
develop의 VM 자동 배포 연결은 제거했고 수동 VM workflow는 보존했다. main의 production 경로는 유지한다.
이번에는 root Application을 사용하지 않으므로 `deploy/argocd/` 변경은 자동 반영되지 않는다.
Argo CD 자체 values 변경은 Helm upgrade, Project/Application 변경은 kubectl apply가 필요하다.

## 관리 화면 접속

```bash
kubectl --context=gke_virtual-room-504602_asia-northeast3-a_virtual-room-dev \
  -n argocd port-forward svc/argocd-server 8081:443 --address 127.0.0.1
```

`https://localhost:8081` 접속, ID `admin`. 기본 자체 서명 인증서이므로 브라우저 경고가 표시된다.
최초 비밀번호는 **본인 로컬 터미널에서만** 조회한다. 채팅/문서에 붙여넣지 않는다.

```bash
kubectl --context=gke_virtual-room-504602_asia-northeast3-a_virtual-room-dev \
  -n argocd get secret argocd-initial-admin-secret \
  -o jsonpath='{.data.password}' | base64 --decode
```

첫 로그인 후 비밀번호를 변경하고 성공 확인 후 initial-admin-secret을 삭제한다.
관리 UI는 ClusterIP/TLS로 유지하며 외부 LB/Ingress를 만들지 않는다.

## 검증과 복구

- Application `Synced` + `Healthy`, sync revision이 원격 HEAD인지 확인한다.
- echo HTTP 200, 기존 Ingress IP 유지, Pod restart 및 이벤트를 확인한다.
- 잘못된 Chart/values 변경은 해당 **Git commit을 revert → push**하여 복구한다.
  자동 sync가 켜져 있으므로 UI의 일회성 rollback이나 Helm rollback은 사용하지 않는다.
- prune=false, Application deletion finalizer 없음: Git에서 파일을 지우거나 Application을 삭제해도
  워크로드가 자동 삭제되지 않는다. 실수 방지 목적이며 필요 없는 리소스는 별도 승인 후 정리한다.
- 읽기 전용 Deploy Key는 Git push 권한이 없다. CI 이미지 태그 업데이트 권한과 별개다.
- 키 교체: 새 키 생성 → GitHub 등록 → Secret 갱신 → Git 연결 검증 → 이전 Deploy Key 폐기.
  클러스터 Secret을 잃으면 새 키를 발급한다. 로컬 임시 개인키는 등록 검증 후 제거한다.

참고: [비공개 저장소 인증](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/),
[Argo CD의 Helm 사용](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/).
