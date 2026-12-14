# Phase 6 GitOps 실행 기록 — 2026-09-21

## 완료 범위

- 개인 저장소 `daven-park/IGotTicket`를 사용한다(2026-12-14 `virtual_room_test`에서 이름 변경·공개 전환, 사용자 결정). 조직 이전/레포 분리 없음. Argo CD는 read-only deploy key로 계속 접근한다.
- GKE `virtual-room-dev`에 argo-cd chart **10.9.2**, Argo CD **v3.5.3** 설치.
- controller/repo-server/server/redis 4개 Pod, 단일 노드 dev 구성. Dex/notifications 비활성,
  ApplicationSet replicas=0. Argo CD Redis는 자체 캐시용이며 예매 서비스 Redis와 무관하다.
- UI는 ClusterIP + TLS. 외부 LB/Ingress 추가 없음. localhost 포트포워딩으로만 접속.
- 저장소 전용 ED25519 Deploy Key 등록: `virtual-room-dev-argocd-readonly`, ID `163914517`, read_only=true.
- 개인키는 `argocd/virtual-room-repository` Secret. Git·채팅 출력 없음, 등록 후 로컬 임시 파일 제거.
  GitHub SSH known_hosts 검증 유지. 기존 GitHub PAT를 클러스터에 복사하지 않았다.
- AppProject `virtual-room-dev`: 해당 repo와 `virtual-room-demo` namespace의 ConfigMap,
  Service, Deployment, Ingress, BackendConfig만 허용. cluster-scoped 리소스 생성 불허.
- Application `echo-dev`: `phase6-gke`, `deploy/helm/gke-echo`, `../../envs/dev/echo-values.yaml`.
- 자동 sync/selfHeal 활성, prune 비활성, Application 삭제 finalizer 없음.
- 기존 Helm echo를 이름/Service/Ingress IP 그대로 인계. 이후 Helm CLI로 echo를 수정하지 않는다.

## 검증 이력

| 단계 | Git revision | 결과 |
|---|---|---|
| 최초 인계 | `e265f8e` | Synced/Healthy, 기존 IP `34.49.101.79` 유지, HTTP smoke 통과 |
| echo 1→2 replicas | `451ff1c` | Git push 후 자동 sync, 2개 Pod 모두 1/1 Running, Synced/Healthy |
| Git revert 2→1 | `ff18dfe` | revert/push 후 자동 sync, Deployment spec.replicas=1 복구 |

테스트에서는 polling 대기 시간을 줄이기 위해 Application에 `refresh=hard` annotation을 요청했다.
수동 sync/helm upgrade/kubectl scale로 변경을 배포한 것이 아니라, controller가 Git을 읽어 자동 적용했다.
기본 주기 polling도 설정되어 있으며 외부 webhook은 만들지 않았다.
이는 echo GitOps 검증이며 실제 예매 앱 배포·부하 성능·다중 backend 안전성 검증은 아니다.
selfHeal은 설정했지만 수동 drift 주입 실험은 별도로 수행하지 않았다.

## 사용자 후속 작업

1. `deploy/argocd/README.md` 명령으로 UI 포트포워딩 및 초기 admin 로그인.
2. 초기 비밀번호를 본인 터미널에서 조회하고 로그인 후 변경. 변경 확인 후 initial-admin-secret 삭제.
3. 정식 dev 브랜치 승격은 PR 검증 후 진행. 현재 main/develop 및 기존 VM 자동 배포는 변경하지 않았다.

## 당시 다음 구현과 후속 결과

실제 앱 Helm·시크릿 연결은 이후 완료했다. 데이터 계층은 VM DB/Redis 대신
Cloud SQL/Memorystore로 구성했다. [최종 앱 배포 기록](PHASE6_MANAGED_DATA_AND_APP_DEPLOYMENT.md)과
[완료 기준](PHASE6_EXIT_CRITERIA.md)을 현재 상태 판단에 사용한다.
backend는 다중 Pod 안전 게이트 통과 전 1 replica로 제한한다.
Terraform 인프라 변경과 앱 GitOps는 별도 관리하며 Argo CD가 Terraform을 실행하지 않는다.

참고: [SSH 저장소 인증](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/),
[Helm 통합](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/).
