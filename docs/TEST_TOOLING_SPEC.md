# 테스트 측정 도구와 baseline 계약

2026-11-17, 리팩토링 T-0의 구현 계약이다. [테스트 정책](TEST_POLICY.md)의 95% 목표를 낮추지 않는다.
기존 기능의 관측 baseline과 새 코드의 gate를 분리하며, 전체 리팩토링 완료를 뜻하지 않는다.

| ID | 관찰 가능한 수락 기준 | 검증 위치 |
| --- | --- | --- |
| TOOL-01 | `npm run test:coverage`는 기존 frontend의 Vitest 테스트를 jsdom에서 실행하고 JSON summary, LCOV, HTML을 만든다. 브라우저나 앱 서버를 실행하지 않는다. | `frontend/src/config/features.test.ts`, `frontend/src/store/authStore.test.ts`, `frontend/src/utils/queueTab.test.ts`, PR CI |
| TOOL-02 | frontend의 모든 실제 `src/**/*.ts`, `src/**/*.tsx`를 분모에 포함한다. 정책에서 허용한 main, types와 실행 대상이 아닌 테스트 코드는 제외한다. 테스트가 없는 실제 파일도 0%로 보고하며 추적 production 파일 목록과 summary, branch 보고서의 파일 목록을 대조해 누락을 거부한다. 파일별 summary/JaCoCo counter와 실제 DA/BRDA 또는 line ci/mi/cb/mb를 검산하며 전체 합계도 일치해야 한다. | Vitest coverage include, CI artifact의 파일 목록 |
| TOOL-03 | backend JaCoCo와 frontend JSON summary의 줄, 분기 비율을 측정된 고정 baseline과 정확한 정수 비율로 비교한다. 반올림으로 하락을 숨기지 않는다. 누락, 음수, 분모0, covered가 total 초과인 자료는 실패한다. | `scripts/ci/tests/test_coverage_gate.py` |
| TOOL-04 | PR의 실제 base SHA를 기준으로 production 변경 줄은 diff-cover95%, 변경 줄에 위치한 branch point의 arm은 JaCoCo cb/mb와 LCOV BRDA로95% gate를 적용한다. 변경 branch point가 없으면 applicable=false로 표시한다. 문서, 테스트만 바뀌는 경우와 production 보고서 누락을 구분한다. | PR CI, diff-cover JSON artifact |
| TOOL-05 | frontend baseline 최초 수치는 Ubuntu 원격 runner의 실행 결과와 source SHA를 기록한 뒤 고정한다. 현재 manifest 자체의 줄, 분기 비율이 base manifest보다 낮으면 actual이 높아도 거부한다. PR을 두 번 나눠 floor를 낮추는 우회를 허용하지 않는다. | `scripts/test/coverage-baseline.json`, PROGRESS |
| TOOL-06 | 테스트 실행기는 stdout, stderr, assertion payload를 artifact나 로그에 복사하지 않는다. 원본 JSON도 임시 디렉터리에서 제거하고 숫자와 상태만 보존한다. 실행 실패를 보고서 존재만으로 PASS로 바꾸지 않는다. | `scripts/ci/run-frontend-tests.py`, CI job exit |

## 기존 구현의 특성 테스트

| ID | 수락 기준 | 테스트 |
| --- | --- | --- |
| FE-AUTH-01 | 로그인 상태 저장 시 사용자 역할에 따라 admin 여부를 계산하고, clear 시 토큰과 사용자 정보를 모두 비운다. 새 store 로드 시 저장 상태를 복원한다. | `frontend/src/store/authStore.test.ts` |
| FE-FLAG-01 | 문의, 관리자 flag는 문자열 `true`일 때만 켠다. 빈 값, 대소문자 변형과 임의 문자열은 끈다. | `frontend/src/config/features.test.ts` |
| FE-QUEUE-01 | 탭 client ID는 같은 session에서 유지하며, 공연별 session은 분리한다. 없는 session은 null, 손상된 JSON은 지우고 null로 반환한다. | `frontend/src/utils/queueTab.test.ts` |

연습 게임 엔진은 아직 미구현이다. 기존 `frontend/e2e/practice-engine.spec.ts`의 의도된 red 계약을
정상 baseline의 PASS로 바꾸거나 새 기능을 이번 도구 작업에 섞지 않는다. T-0d 이전은 별도 후속 작업으로 유지한다.
R-1 이후의 production 구조 변경은 해당 도메인의 스펙과 red 실행 근거를 먼저 추가한다.

## 실행과 완료 기준

UX 검증의 원격 진단은 [CI-EVIDENCE 허용 목록](../scripts/ci/SAFE_UNITTEST.md#frontend--ux-per-test-evidence-ci-evidence)의 테스트별 식별자·상태·고정 실패 분류를 보존한다. assertion payload, 별도 테스트 입력값과 원시 출력을 저장하지 않는다. Playwright 원본 JSON은 메모리에서만 처리한다. 예약된 연습 게임 red와 분리해 `booking-room-queue.spec.ts`만 PR CI에서 실행한다.

단위 테스트와 빌드는 Mac 로컬에서도 실행할 수 있다(2026-12-11). 최종 판정은 GitHub Ubuntu runner의 PR CI 결과다.
기존 AWS 앱 EC2에서 테스트하지 않으며, 이 도구 변경은 서버 배포나 추가 유료 자원 생성을 포함하지 않는다.
첫 red 실행, 최초 frontend baseline, 최종 gate 판정은 각각 다른 source SHA와 함께 기록한다.
