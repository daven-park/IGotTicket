# Virtual Waiting Room - 콘서트 티켓팅 시스템

## 프로젝트 개요
NetFUNNEL 방식의 가상 대기실 트래픽 관리 시스템.
단계적으로 문제를 유발하고 해결하는 방식으로 트러블슈팅 경험을 쌓는 학습/포트폴리오 프로젝트.

## 목적
- 트래픽 급증 상황에서 발생하는 문제를 직접 경험
- 문제 원인 분석 → 해결책 적용 → 부하 재테스트 반복
- 면접에서 "왜 이 기술을 선택했는가"에 대한 근거 있는 답변 확보

## 기술 스택
- **Backend**: Java 21, Spring Boot 4.0.6
- **Database**: PostgreSQL 16
- **Queue / Cache**: Redis 7.x
- **부하 테스트**: k6 또는 Locust
- **모니터링**: Prometheus + Grafana (Phase 5)
- **Frontend**: React 19.x + TypeScript 5.x (Node.js v24.15.0, Vite 6.x)

## 역할 분담
- **백엔드 (사용자)**: 코드 직접 구현 — API 설계, PostgreSQL 연동, Redis 연동, 동시성 처리, 대기열 로직
- **백엔드 (Claude)**: 코드 리뷰 + 리뷰 후 관련 문서 업데이트 보조
- **프론트엔드 (Claude)**: 전체 UI/UX 구현

## Claude 행동 규칙
> 이 규칙은 모든 작업에 반드시 적용된다.

- **`--force`, `-f`, `--no-verify` 등 강제 옵션 절대 사용 금지**
- **`rm -rf`, `git reset --hard`, `git push --force` 등 파괴적 명령 절대 사용 금지**
- 파일/디렉토리 삭제가 필요한 경우 반드시 사용자에게 먼저 확인 요청
- 충돌이나 오류 발생 시 강제로 해결하지 말고 원인을 파악 후 사용자와 상의

## 백엔드 협업 규칙
- 사용자가 코드를 작성하고 Claude에게 리뷰 요청
- Claude는 리뷰 후 개선 제안 제공
- 리뷰가 반영되면 관련 서비스 문서(`docs/services/`) 업데이트 보조
- Claude는 백엔드 코드를 직접 작성하지 않음 (요청이 있을 때만 예외)

## 프론트엔드 페이지 목록
- 로그인 / 회원가입
- 콘서트 목록 (검색 기능)
- 콘서트 상세 + 좌석 선택 UI
- 콘서트 대기창 (트래픽 초과 시 자동 진입, SSE)
- 예매 내역 조회 / 취소
- 마이페이지
- 문의 작성/목록
- 관리자 대시보드 (관리자 계정 로그인 시 노출)

## 서비스 문서 업데이트 규칙
> 프론트엔드 기능 구현 완료 시 반드시 해당 서비스 md 파일을 업데이트한다. 이 규칙은 선택이 아니라 필수다.

- 구현한 기능이 속한 서비스 파일: `docs/services/{서비스명}.md`
- 업데이트 항목: 구현 내역 테이블에 행 추가
  - **기능**: 구현한 기능명
  - **구현 방식**: hook / context / SSE / axios interceptor 등 방식 명시
  - **파일 위치**: 실제 소스 파일 경로
  - **비고**: 더미 처리 여부, Phase 조건 등

---

## 참조 문서 (항상 우선 확인)

> 백엔드/프론트엔드 작업 시작 전 반드시 아래 문서를 먼저 읽을 것.

| 문서 | 경로 | 대상 | 내용 |
|------|------|------|------|
| API 명세 | `docs/API_SPEC.md` | 백 + 프론트 공통 | URL, Method, Request/Response, 대기열 플로우 |
| 백엔드 명세 | `docs/BACKEND_SPEC.md` | 백엔드 | 기술스택, 패키지구조, Phase별 목표, Redis구조, 구현내역 |
| DB 명세 | `docs/DB_SPEC.md` | 백엔드 | 테이블 구조, DDL, ERD, 인덱스 |
| 프론트 명세 | `docs/FRONTEND_SPEC.md` | 프론트 | 페이지 구성, 예매 플로우, 미구현 기능 목록 |
| 서비스 타입 | `docs/services/*.md` | 프론트 | TypeScript 타입 + 서비스별 구현 내역 |
| 진행 현황 | `docs/PROGRESS.md` | 공통 | 프론트/백엔드/부하테스트 구현 체크리스트 |
| 리뷰 수정사항 | `docs/REVIEW_ACTIONS.md` | 공통 | 코드 리뷰 후 미수정 항목 목록, 에이전트 작업 전 필독 |
| 로드맵 | `docs/ROADMAP.md` | 공통 | Phase별 목표, 부하 테스트 결과, 현재 진행 단계 |
| 미구현 기능 | `docs/PENDING_FEATURES.md` | 공통 | 더미 처리된 기능 목록, 우선순위 |
| 코딩 컨벤션 | `docs/CODING_CONVENTIONS.md` | 백엔드 | Entity/Repository/Service/Controller/테스트 규칙 |
| Git 규칙 | `docs/GIT_RULES.md` | 공통 | 브랜치 전략, 커밋 규칙, 작업 흐름 |
| DevOps | `docs/DEVOPS_SPEC.md` | 공통 | GCP 인프라, Terraform, GitOps(ArgoCD), CI/CD |
