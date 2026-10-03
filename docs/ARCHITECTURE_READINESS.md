# 아키텍처 안내

> 현재 기준: 2026-10-03. [문서 지도](README.md)

현재는 단일 Spring Boot backend와 frontend를 GKE dev에서 운영한다.
Cloud SQL, Memorystore, Artifact Registry, Secret Manager 및 Argo CD를 사용한다.
MSA 분리와 다중 backend 확장은 완료되지 않았다.

- 현재 완료 범위: [Phase 6 종료 기준](PHASE6_EXIT_CRITERIA.md)
- 실제 구성: [관리형 데이터·앱 배포](PHASE6_MANAGED_DATA_AND_APP_DEPLOYMENT.md)
- 배포 선언: [Application](../deploy/argocd/virtual-room-dev.yaml), [dev values](../deploy/envs/dev/virtual-room-values.yaml)
- 다음 단계: [단일 Pod 한계 측정 후 확장](PHASE7_SINGLE_POD_CAPACITY.md)
- 목표 설계: [제품·MSA](PLANNING.md), [DevOps](DEVOPS_SPEC.md), [GitOps](GITOPS_SPEC.md)

MSA·ops namespace·AX 자동화는 목표이며 현재 실행 리소스 목록이 아니다.
[기존 인수인계 기록](archive/ARCHITECTURE_READINESS_LEGACY.md)은 과거 근거로 보관하며 현재 할 일로 사용하지 않는다.
