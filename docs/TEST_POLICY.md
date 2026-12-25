# 테스트 정책 — SDD·TDD·커버리지

> 2026-11-17 제정. 모든 코드 변경의 **필수 기준**이다. 테스트 작성 방법은
> [코딩 규칙 8장](CODING_CONVENTIONS.md#8-테스트-코드), 실행 위치는 [AGENTS](../AGENTS.md#실행-위치-2026-12-09-사용자-변경)를 따른다.

## 1. 적용 범위

| 대상 | 적용 |
| --- | --- |
| `backend/src/main/**`, `frontend/src/**`의 새 기능·기능 변경·버그 수정 | 2장~4장 전부 필수 |
| 2026-11-17 이전에 구현된 기능 | 6장의 리팩토링 계획에 따라 같은 기준으로 맞춘다 |
| 문서만 변경, Helm/Terraform/GitOps 선언, k6·운영 스크립트 | 커버리지 gate 제외. [저장소 검사](REPOSITORY_CHECKS.md)를 따른다 |

예외를 두려면 PR 본문에 사유와 대체 검증을 적고 사용자 승인을 받는다. 승인 없는 예외는 없다.

## 2. SDD — 스펙 없이는 구현하지 않는다

1. 구현 전에 스펙을 작성하고 커밋한다. 스펙에는 아래 항목이 반드시 있어야 한다.
   - 요구사항 ID (`<영역>-<번호>`, 예: `PRAC-02`)
   - 관찰 가능한 수락 기준 (입력, 기대 결과, 오류 경계)
   - 수락 기준마다 연결된 테스트 위치와 이름
2. 스펙 위치: 콘텐츠 기능은 [콘텐츠 명세](CONTENT_SPEC.md), 그 밖의 기능은 해당 `*_SPEC.md`나 `services/*.md`.
   API·DB·타입 계약이 바뀌면 [API](API_SPEC.md)·[DB](DB_SPEC.md)·`services/*.md`도 같은 PR에서 고친다.
3. 구현 중에 동작을 바꿔야 하면 스펙을 먼저 고친다. 스펙과 코드가 다르면 코드 리뷰에서 반려한다.

## 3. TDD — 테스트가 구현보다 먼저다

1. **Red:** 수락 기준의 테스트를 먼저 작성하고, 실패하는 것을 실행으로 확인한다.
2. **Green:** 테스트를 통과시키는 최소한의 구현을 한다.
3. **Refactor:** 테스트가 통과하는 상태를 유지한 채로 정리한다.

증거 규칙:

- 같은 PR 안에서 테스트 커밋(`test: <ID> ...`)이 구현 커밋(`feat:`/`fix:`)보다 앞서야 한다.
  backend처럼 미리 넣은 테스트가 CI 컴파일을 깨는 경우에도 순서는 지키고, 두 커밋을 함께 push한다.
- PR 본문에 red 실행 요약(실패한 테스트 이름)과 green 실행 요약을 적고, 실행 위치(Mac 로컬, PR CI, 원격)를 함께 적는다.
- 버그 수정은 버그를 재현하는 실패 테스트로 시작한다.
- 테스트 이름이나 `@DisplayName`, `describe`에 요구사항 ID를 넣는다.

## 4. 커버리지 기준

| 지표 | 기준 |
| --- | --- |
| 라인 커버리지 | **95% 이상** |
| 분기 커버리지 | **95% 이상** |

| 범위 | 측정 대상 | gate |
| --- | --- | --- |
| 변경 코드 | PR에서 추가·수정한 줄 (diff coverage) | 지금부터 95% 이상 필수 |
| 모듈 전체 | `backend/src/main/**`, `frontend/src/**` | 처음 측정한 baseline 아래로 내려가면 실패. 6장 리팩토링으로 95%까지 올린다 |

측정 도구:

| 영역 | 도구 | 명령 (도입 후) |
| --- | --- | --- |
| backend | JaCoCo | `./gradlew test jacocoTestReport jacocoTestCoverageVerification` |
| frontend 단위·컴포넌트 | Vitest + `@vitest/coverage-v8` (+ Testing Library, jsdom) | `npm run test:coverage` |
| 변경 코드 | `diff-cover` (JaCoCo XML, lcov 입력) | CI job에서 실행 |

- Playwright E2E는 사용자 흐름의 수락 기준을 검증하지만 **커버리지 수치에는 넣지 않는다.**
- 커버리지 제외는 아래 표에 사유와 함께 등록된 것만 허용한다. 수치를 맞추려고 제외 목록을 늘리지 않는다.
- assertion 없는 테스트, 구현 상세를 그대로 따라 적은 테스트로 수치를 채우지 않는다. 리뷰에서 반려한다.

| 제외 대상 | 사유 |
| --- | --- |
| `BackendApplication` (Spring Boot `main`) | 기동 코드라서 통합 테스트로 확인한다 |
| `frontend/src/main.tsx` | 라우터 조립만 한다. E2E로 확인한다 |
| `frontend/src/types/**` | 타입 선언만 있고 런타임 코드가 없다 |

## 5. 테스트 계층

| 계층 | 도구 | 위치 |
| --- | --- | --- |
| backend Repository / Service / Controller / 통합 | [코딩 규칙 8장](CODING_CONVENTIONS.md#8-테스트-코드) | `backend/src/test/java/**` |
| frontend 순수 로직, hook, store, api | Vitest | 대상 파일 옆 `*.test.ts` |
| frontend 컴포넌트 | Vitest + Testing Library | 대상 파일 옆 `*.test.tsx` |
| 사용자 흐름 | Playwright | `frontend/e2e/*.spec.ts` |
| 부하·장애 | k6 등 | [부하 명세](LOAD_TEST_SPEC.md). 이 정책의 커버리지 대상 아님 |

### 시간 기반 백엔드 테스트

시간에 따라 결과가 달라지는 테스트에는 고정 시계(`Clock.fixed`)를 주입한다. 테스트 설정의
`spring.task.scheduling.enabled=false`로 백그라운드 스케줄링을 끄고, 잡 실행이 필요한
테스트에서는 `tick`, `run` 등 실행 메서드를 직접 호출한다.

ShedLock(`usingDbTime`)으로 감싼 잡을 직접 호출하는 테스트는 호출 전에 해당 잠금을 푼다
(`UPDATE shedlock SET lock_until = TIMESTAMP '2000-01-01' WHERE name = ...`). 잠금 해제는 `lock_until`을
DB 현재 시각으로 기록하는데, Docker Desktop VM처럼 DB 시계가 1초 안팎 뒤로 보정되는 환경에서는 방금 푼 잠금이
미래 시각으로 남아 다음 호출이 오류 없이 건너뛰어진다(#336). 잠금의 직렬화 자체를 검증하는 동시 호출 테스트는
동시 호출 전에 한 번만 풀고, 호출 사이에는 풀지 않는다.

## 6. 기존 기능 리팩토링 계획

기존 코드는 동작을 바꾸지 않는 선에서 아래 순서로 기준에 맞춘다. 단계마다 독립 PR로 진행한다.

1. **스펙 보강:** 현재 동작을 요구사항 ID와 수락 기준으로 적는다. 문서와 코드가 다르면 근거를 조사하고, 영향이 불분명하면 사용자에게 확인한다.
2. **특성 테스트:** 현재 동작을 고정하는 테스트를 먼저 추가한다.
3. **리팩토링:** 테스트를 유지한 채로 구조를 정리하고, 모듈 커버리지를 95%까지 올린다.

| 순서 | 대상 | 주의 |
| --- | --- | --- |
| T-0 | 측정 도구 도입과 baseline 기록 (7장) | 모든 후속 단계의 전제 |
| R-1 | auth, user | |
| R-2 | concert (backend, frontend) | |
| R-3 | frontend 공통: `api/axios.ts`, `store`, `hooks`, `utils/queueTab.ts` | 다중 탭 정책은 [Frontend 명세](FRONTEND_SPEC.md)와 대조 |
| R-4 | booking, queue | Phase 7 부하 실험 경로다. 동작이 바뀌면 [부하 명세](LOAD_TEST_SPEC.md)의 회귀 기준을 함께 확인한다 |
| R-5 | admin, inquiry (계획 기능 포함), 나머지 frontend 페이지 | |

## 7. 도구 도입 작업 (일부 완료)

백엔드 JaCoCo 측정과 기존 80% 줄, 60% 분기 gate는 AWS 원격에서 검증했다.
[실제 baseline과 범위](BACKEND_TEST_COVERAGE.md)를 따른다. 새 정책의 95% 목표 달성,
당시에는 baseline 비하락과 diff coverage gate를 구현하지 않았다. 이후 T-0 도구 작업의 상태는 아래 표와 [실행 근거](evidence/test-tooling-20261117/README.md)를 따른다. GCP 실행 경로는 중단했으며
이후 검증은 [AWS 전환 기준](CLOUD_TRANSITION.md)을 따른다.

| ID | 작업 | 완료 기준 |
| --- | --- | --- |
| T-0a | backend에 JaCoCo 적용, 리포트 생성 | AWS 원격 검증 완료, [baseline과 근거](BACKEND_TEST_COVERAGE.md) |
| T-0b | frontend에 Vitest, coverage, Testing Library 추가. `package-lock.json` 갱신 | Ubuntu 원격 runner의 최초 측정 완료, [실행과 baseline](evidence/test-tooling-20261117/README.md) |
| T-0c | CI gate: 모듈 baseline 비하락 + diff coverage 95% | 선언 구현, 최종 PR CI 판정 대기. [도구 계약](TEST_TOOLING_SPEC.md) |
| T-0d | 엔진 테스트를 Vitest `src/features/practice/engine.test.ts`로 이전 | 2026-11-24 완료: 기존 23개 수락 사례 유지, 중복 E2E 제거. [측정 근거·남은 커버리지](services/practice.md#구현-내역) |

도입 전에는 커버리지를 "미측정"으로 기록한다. 측정하지 않은 수치를 PASS로 기록하지 않는다.
