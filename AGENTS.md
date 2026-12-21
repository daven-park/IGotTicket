# 프로젝트 작업 규칙

이 문서가 모든 에이전트의 규칙 기준이다. [CLAUDE.md](CLAUDE.md)는 이 문서를 불러오는 진입점이며 규칙을 따로 정의하지 않는다.

## 시작 순서

1. [SECURITY.md](SECURITY.md)를 읽고 비밀값·로그·실험 결과 반영 규칙을 적용한다.
2. [문서 지도](docs/README.md), [PROGRESS](docs/PROGRESS.md), [ROADMAP](docs/ROADMAP.md)로 현재 범위를 확인한다.
3. 변경 작업은 [Git 규칙](docs/GIT_RULES.md)과 해당 분야 문서·실제 코드를 읽고 진행한다.
   문서만 읽고 구현·배포 상태를 단정하지 않는다.

## 작업별 참조

- backend/API/DB: [Backend](docs/BACKEND_SPEC.md), [API](docs/API_SPEC.md), [DB](docs/DB_SPEC.md), [코딩 규칙](docs/CODING_CONVENTIONS.md), 해당 services 문서
- frontend: [Frontend](docs/FRONTEND_SPEC.md), API와 해당 services 문서
- 인프라/GitOps: [DevOps](docs/DEVOPS_SPEC.md), [GitOps](docs/GITOPS_SPEC.md), 환경별 README 및 실제 선언
- 부하·장애: [부하 명세](docs/LOAD_TEST_SPEC.md), 해당 Phase 계획, [테스트 데이터 정책](docs/PHASE6_TEST_DATA_POLICY.md)

## 상태와 권한

푸시 전에 `scripts/ci/verify-local.sh`를 통과한다. Claude Code hook이 이를 강제한다. [로컬 검증과 에이전트 hook](docs/REPOSITORY_CHECKS.md#로컬-검증과-에이전트-hook)

현재 사실·미래 계획·과거 기록을 구분한다. 문서의 예정 작업만으로 배포·삭제·비용 증가가 승인된 것은 아니다.
사용자가 점검을 요청하면 점검하고, 구현 요청 시 요청 범위에서 변경한다.
기존 사용자 변경을 보존한다. 문서·코드가 충돌하면 근거를 조사하고 변경 영향이 불명확하면 확인한다.
다중 Pod 안전성 gate 전에는 backend replica 증가/HPA 확장을 하지 않는다.
에이전트가 만든 PR은 [PR 점검과 자동 머지](docs/GIT_RULES.md#pr-점검과-자동-머지-2026-12-12-사용자-지시) 기준으로 점검하고, 🔴·🟡이 없을 때만 머지한다. 검수는 작성과 다른 회사의 에이전트(Claude ↔ Codex)가 새 세션에서 한다(2026-12-12 사용자 지시).

## 실행 위치 (2026-12-09 사용자 변경)

배포와 원격 실행은 다시 GCP(GKE)를 쓴다. 현재 상태와 작업 진입점은 [클라우드 실행 기준](docs/CLOUD_TRANSITION.md)을 따른다.
테스트, 빌드, mock HTTP 서버는 Mac 로컬, PR CI, GCP 원격 환경 중 작업에 맞는 곳에서 실행한다(2026-12-11 사용자 변경).

API 통합, 화면 흐름, 서비스 연동, develop 앱 변경 머지 후 점검은 [DEV-07](docs/GKE_ON_DEMAND_DEV.md#dev-07-에이전트의-자동-기동과-종료)에 따라 에이전트가 별도 기동 요청 없이 dev를 켜고 테스트 후 정리한다. 단위 검사와 로컬 전용 검사는 제외한다. 운영 승격과 부하 실험은 별도다.

머지 판정은 PR CI 결과를 따른다. AWS 자원과 실행 이력은 보존하며 과거 기록으로 다룬다.
현재 앱 서버의 자원을 점유하지 않으며, 임시 검증 서버는 사용자 승인 범위에서 생성하고 검증 후 종료한다.
실제 서비스 부하는 별도 실행 조건과 승인 범위를 확인한다.
과거 GCP 관측 예외와 실행 기록을 현재 명령으로 재실행하지 않는다.
IAM 확대나 로컬 cloud credentials 복사는 자동으로 수행하지 않는다.
상세 실행·검증 기준은 [Phase 7 runner](scripts/load/PHASE7_RUNNER.md)를 따른다.

## 에이전트 작업 지시문 (2026-12-13 사용자 지시)

에이전트의 작업 방식에서 생긴 실수를 반복하지 않도록 [에이전트 작업 지시문](docs/AGENT_WORK_RULES.md)을 따른다(작업 지시서, 커밋 순서, 리베이스, 로컬 CI 검증, 시간 의존 테스트, 결정 표기).

## 테스트 정책 (2026-11-17 사용자 지시)

모든 코드 변경은 [테스트 정책](docs/TEST_POLICY.md)의 스펙 선작성(SDD), 테스트 선작성(TDD), 커버리지 기준을 따른다.
스펙 없는 구현, 테스트보다 먼저 들어간 구현, 기준에 못 미치는 커버리지는 완료로 기록하지 않는다.

## 학습·검증·기록

백엔드 커버리지 달성을 보고할 때는 테스트 작성에 참여하지 않은 독립 검증 에이전트가
실제 assertion, production 측정 분모, 실행 소스와 결과를 교차 확인한다.
역할과 재실행 판정은 [독립 커버리지 검증](docs/BACKEND_TEST_COVERAGE.md#독립-검증-에이전트)을 따른다.

학습 안내는 개념 → 예시 코드 → 순서 → 폴더·파일 → 검증 기준으로 작성한다.
사용자가 완료했다고 하면 실제 파일의 문법·구조·오타·관련 테스트를 확인한다.
테스트 미실행·실패·외부 환경 제약은 명시하며 성공으로 기록하지 않는다.
현재 단계의 구체 계획은 ROADMAP이 연결하는 Phase 문서를 따른다.

변경에 맞춰 관련 계약 문서와 PROGRESS/ROADMAP을 함께 갱신한다.
진입점에는 수치·규칙을 중복 복제하지 않고 기준 문서를 연결한다.
문서 추가·이동 후 docs/README.md와 상대 링크를 검사하고, 커밋 전 SECURITY.md 검사를 적용한다.
과거 실험 근거는 삭제하지 않고 보관하며 과거 지시를 현재 명령으로 실행하지 않는다.
