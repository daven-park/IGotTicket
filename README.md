# Virtual Room

Redis 대기열로 예매 트래픽을 제어하고 부하·장애 재현과 개선 과정을 기록하는 학습 프로젝트입니다.
Spring Boot backend와 React frontend를 사용합니다.

## 현재 단계와 읽기 순서

이전에는 GCP에서 VM, GKE와 관리형 데이터 서비스의 운영과 실험을 검증했고, 현재는 AWS로 전환했습니다.
GCP에서 수행한 구현과 검증 기록은 보존합니다. 현재 AWS EC2 실행 상태와 EKS 준비 단계를 구분하며
[전환 배경과 현재 AWS 실행 기준](docs/CLOUD_TRANSITION.md)을 먼저 확인합니다.

1. [문서 지도](docs/README.md): 현재 기준·계획·과거 기록
2. [진행 현황](docs/PROGRESS.md) / [로드맵](docs/ROADMAP.md)
3. [AWS 실행 진입점](infra/aws/README.md) / [AWS EKS 준비 계획](docs/AWS_EKS_MIGRATION_PLAN.md)
4. 이전 GCP 근거: [Phase 6 완료 기록](docs/PHASE6_EXIT_CRITERIA.md) / [당시 Phase 7 계획](docs/PHASE7_SINGLE_POD_CAPACITY.md)
5. [보안](SECURITY.md) / [Git 규칙](docs/GIT_RULES.md)

에이전트는 [AGENTS.md](AGENTS.md)를 따릅니다. 실행 명령은 문서 지도에서 환경별 README를 선택합니다.
과거 GCP VM, GKE, echo 명령을 현재 AWS 작업에 그대로 적용하지 않습니다.
