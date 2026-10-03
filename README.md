# Virtual Room

Redis 대기열로 예매 트래픽을 제어하고 부하·장애 재현과 개선 과정을 기록하는 학습 프로젝트입니다.
Spring Boot backend와 React frontend를 사용합니다.

## 현재 단계와 읽기 순서

Phase 6의 단일 backend GKE 개발 운영 검증을 완료했습니다. production·MSA·최대 처리량 완료를 뜻하지 않습니다.
Phase 7은 단일 Pod 한계 측정 후 안전한 확장을 비교합니다.

1. [문서 지도](docs/README.md): 현재 기준·계획·과거 기록
2. [진행 현황](docs/PROGRESS.md) / [로드맵](docs/ROADMAP.md)
3. [Phase 6 완료 근거](docs/PHASE6_EXIT_CRITERIA.md) / [Phase 7 계획](docs/PHASE7_SINGLE_POD_CAPACITY.md)
4. [보안](SECURITY.md) / [Git 규칙](docs/GIT_RULES.md)

에이전트는 [AGENTS.md](AGENTS.md)를 따릅니다. 실행 명령은 문서 지도에서 환경별 README를 선택합니다.
과거 VM·echo 명령을 현재 GKE 앱에 그대로 적용하지 않습니다.
