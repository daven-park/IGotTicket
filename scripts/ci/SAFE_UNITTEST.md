# 안전한 unittest 실패 근거 수집

`run-safe-unit-tests.py`는 기존 unittest 판정을 유지하면서 CI 실패를 testcase·예외 종류·소스 위치로 설명하기 위한 실행기다. 실제 클라우드 API·부하를 자체 실행하지 않으며 선택한 저장소 테스트만 discovery/run한다. 이 문서는 구현 계약이며 VM/CI 검증 결과는 별도 근거로 기록한다.

```sh
python3 scripts/ci/run-safe-unit-tests.py \
  --start-directory scripts/load/tests \
  --pattern 'test_*.py' \
  --output "$RUNNER_TEMP/phase7-unit-summary.json"
```

`--start-directory`는 `scripts/load/tests` 또는 `scripts/ci/tests`만 허용한다. pattern은 `test_*.py`, `test_phase7_*.py` 또는 개별 `test_phase7_rollout_guard.py`처럼 `test_`로 시작하는 제한된 형태다. 다른 경로·슬래시·임의 모듈 인자를 받지 않는다. output은 이미 존재하는 저장소 밖 디렉터리의 새로운 절대 경로여야 한다. 기존 파일·symlink·저장소 안 경로에는 기록하지 않는다.

기본 skip은 표준 unittest처럼 성공 판정에 영향을 주지 않으며 건수·SKIP outcome을 남긴다. 선택 `--fail-on-skip`에서만 skip을 실패로 판정한다. expected failure와 unexpected success도 각각 보존한다. VM 검증의 별도 no-skip 정책을 바꾸지 않는다.

보고서에는 UTC 시작/종료, discovery/run 완료 여부, 원래 test exit code와 실행기 exit code, PASS/FAIL/ERROR/SKIP·expected/unexpected outcome과 개수, 안전한 testcase ID, 허용 목록의 exception class 및 저장소 상대 traceback 경로·행·함수만 기록한다. subTest의 parameter repr와 skip reason·exception message·소스 본문·locals·원시 traceback 문자열은 보관하지 않는다. import/load_tests 실패는 원래 exception이 살아 있는 경계에서 안전한 위치를 수집하며, discovery/run 중단도 가능한 partial report를 남긴다.

모듈 import 중 `SystemExit`와 `load_tests` callback 중 `SystemExit`를 구분한다. CPython3.11의 discovery는 import의 `BaseException`을 failed import testcase로 바꾸므로 원래 `import/SystemExit` 안전 위치와 실제 testcase ERROR·exit1을 함께 남긴다. `load_tests`에서 전파된 `SystemExit`로 discovery 자체가 중단되면 partial·infrastructure failure·exit2를 기록한다. 실행기가 표준 loader의 변환 결과를 임의로 재분류하지 않는다. import 회귀는 같은 Python interpreter의 실제 stdlib loader 결과와 비교한다.

Python print뿐 아니라 FD1/FD2·`os.write`·출력을 상속하는 테스트 subprocess를 pipe로 받아 즉시 버리고 byte count만 기록한다. 원시 출력 파일이나 raw CI artifact를 만들지 않는다. 테스트 자체가 별도 파일·로그를 만드는 것까지 이 실행기가 정제해 주는 것은 아니며 해당 테스트 계약과 SECURITY.md를 그대로 적용한다.

출력은 최대128KiB, 실패 기록은 최대100개다. 상한에 도달하면 partial 결과와 overflow를 남기고 exit2로 실패한다. 원래 테스트가 실패했다면 `test_exit_code=1`을 보존한다. 출력 저장 실패도 exit2이며 안전한 stdout 요약에 원래 test 판정과 `report_write_failed`를 남긴다. output 사전 검증 실패 때는 테스트를 시작하지 않는다.

실제 실행한 testcase가0개이면 원래 unittest exit0과 별도로 `no_tests_discovered`·`infrastructure_failed=true`·exit2를 기록한다. 빈 discovery를 검증 성공으로 취급하지 않는다.

새0600 임시 JSON에 fsync/reopen한 뒤 같은 디렉터리의 atomic hardlink로 최종 경로를 생성한다. 기존 최종 경로는 덮어쓰지 않는다. 디렉터리 fsync·임시 파일 제거·최종 파일 inode/내용 재열기를 완료해야 저장 성공이다. raw 원본을 fallback으로 저장하지 않는다. link 이후 디렉터리 fsync나 최종 재열기에서 실패하면 안전한 JSON이 남아 있을 수 있으므로 파일 존재 또는 본문의 `passed` 값만으로 성공을 판정하지 않는다. **CLI exit0·job outcome 성공·안전 stdout의 `report_saved=true`를 함께 확인해야 한다.**

`tests/test_safe_unittest.py`는 별도 임시 저장소에서 실제 실패/오류/subTest·skip·import/load_tests/discovery 중단·FD/subprocess canary·출력 충돌/디스크 실패·기록/byte 상한을 subprocess로 검증한다. 이 구현 단계에서 테스트를 실행했다는 뜻은 아니다.

## Frontend / UX per-test evidence (CI-EVIDENCE)

기존 counts, failed_files, process exit와 PASS/FAIL 계산을 유지하고 별도 JSON을 추가한다.
Frontend는 기존 summary 옆 `frontend-test-evidence.json`, UX는 `RUNNER_TEMP/ux-test-evidence.json`
(CI 밖에서는 OS 임시 디렉터리)에 기록한다. 원본 reporter JSON·stdout/stderr는 업로드하지 않는다.
Frontend 기존 artifact 경로를 확장하고 UX에는 `always()` 업로드 단계 하나만 추가한다.
trigger, permissions, secrets, 테스트 선택과 실행 명령의 의미는 바꾸지 않는다.

| ID | 수락 기준 | 합성 fixture 검증 (`tests/test_test_evidence.py`) |
| --- | --- | --- |
| CI-EVIDENCE-01 | Vitest assertion마다 저장소 상대 `file`, describe부터 it까지 문자열 배열 `title_path`, `status`, 정수 ms `duration_ms`를 기록한다. pending/disabled는 skipped로 정규화한다. | `test_vitest_records` |
| CI-EVIDENCE-02 | Playwright 중첩 suite/spec마다 project별 실행 attempt를 기록한다. 위 필드와 `project`, 0부터 시작하는 `attempt`를 허용하며 retry 실패를 최종 성공으로 덮지 않는다. timedOut/interrupted는 failed다. | `test_playwright_records` |
| CI-EVIDENCE-03 | failed 행에만 `failure_class`를 추가한다. 고정 값은 ASSERTION, MODULE_NOT_FOUND, TYPE_ERROR, TIMEOUT, OTHER다. 구조화된 error name/type/code의 정확한 일치만 분류하며 timedOut 상태는 TIMEOUT이다. 메시지·stack에서 종류를 추측하지 않는다. | `test_classification_allowlist` |
| CI-EVIDENCE-04 | SECURITY.md의 JWT 접두 패턴, 개인 키 표식/JSON key, Authorization Bearer, setup_data가 포함된 식별자는 `[REDACTED]`로 대체한다. `redacted_fields`는 대체한 필드 수, `redacted_titles`는 대체한 title component 수다. 경로 이탈/절대 외부 경로도 대체한다. | `test_secret_stripping`, `test_paths` |
| CI-EVIDENCE-05 | 명시한 필드만 새 dict에 복사한다. message, stack, diff, expected/actual, stdout/stderr, attachments, metadata, parameter repr 필드는 저장하지 않는다. | `test_no_raw_payload`, `test_runner_integration` |
| CI-EVIDENCE-06 | 보고서 없음/손상/저장 실패는 고정 evidence error로 명시하고 기존 테스트 판정은 유지한다. evidence 성공을 테스트 PASS로 취급하지 않는다. | `test_runner_integration`, `test_invalid_values` |
| CI-EVIDENCE-07 | Vitest adapter는 task의 `each` flag와 구조화된 error name/type/code만 전달한다. `.each`의 펼쳐진 title component는 `[PARAMETERIZED_TEST]`로 대체하고 `redacted_titles`/`redacted_fields`에 포함한다. 파일 안 assertion 순서인 `case_index`로 대체된 사례들을 구분한다. | `test_parameterized_metadata`, `test_vitest_adapter` |

최상위 필드는 `schema_version: 1`, `runner: vitest|playwright`, `tests`, `redacted_fields`,
`redacted_titles`, `error`다. 정상 `error`는 null, 실패는 `EVIDENCE_UNAVAILABLE`,
`EVIDENCE_INVALID` 또는 `EVIDENCE_WRITE_FAILED`다. 저장 실패는 안전한 stdout에 고정 상태로
알리며 원본으로 fallback하지 않는다. duration 누락은 null, 유효한 비음수 유한 수는 반올림한다.
알 수 없는 상태/잘못된 자료형은 evidence 전체를 거부하고 기존 summary는 유지한다.

Vitest 3.2 기본 JSON reporter는 assertion의 구조화된 error name을 보존하지 않으므로
`frontend/ci-evidence-reporter.mjs`가 표준 JsonReporter의 집계 동작을 유지하면서
allowlist에 속하는 error name/type/code와 매개변수화 제목 여부만 meta에 추가한다.
Python은 이 meta 원문을 복사하지 않고 고정 분류와 안전한 title path만 추출한다.
adapter 없는 입력과 Playwright에서 구조화된 종류가 없으면 OTHER다.
정확한 원인 메시지를 복원할 수 있다는 의미가 아니며, 고정 분류의 한계를 검증 보고서에 남긴다.
일반 title은 reporter가 제공하는 테스트 식별자이며 별도의 parameter 객체를 직렬화하지 않는다.
매개변수화된 title의 정확한 입력값은 의도적으로 복원할 수 없다.
Vitest 3.2의 `.for`와 임의 문자열 보간은 `each` flag가 없어 자동 식별되지 않는다.
해당 방식으로 입력값을 제목에 넣지 않는다. 현재 저장소의 매개변수 테스트는 `.each`를 사용한다.
테스트 작성자는 제목에 민감한 입력값을 넣지 않아야 하며 패턴 탐지가 모든 비밀을 보장하지 않는다.
검증자는 CI source SHA·job 판정·summary·evidence error를 함께 확인해야 한다.
