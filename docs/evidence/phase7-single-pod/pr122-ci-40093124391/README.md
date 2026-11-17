# PR122 안전한 CI 실패 진단

2026-10-24 [repository-checks 실행40093124391](https://github.com/daven-park/virtual_room_test/actions/runs/40093124391)의 정확한 head는 `e2c9471235df0ff648a1566644cd94b19c3e5dab`이다. 이 기록은 수정 전 실패이며 후속 성공으로 대체하지 않는다.

| 검사 | 실제 결과 | 최초 안전한 위치와 원인 |
| --- | --- | --- |
| CI helpers | 50개 중49 PASS·1 FAIL | `test_safe_unittest.py:114`: import의 SystemExit를 stdlib loader가 failed-import testcase로 변환하는데 fixture가 discovery 전체 중단을 기대했다. [#124](https://github.com/daven-park/virtual_room_test/issues/124) |
| rollout guard | 40개 중39 PASS·1 FAIL | `test_phase7_rollout_guard.py:359`: 정상 Helm 출력의 quoted target을 구 substring assertion이 unquoted로 기대했다. 실제 구조 검사와 별개인 테스트의 표현 가정이다. [#123](https://github.com/daven-park/virtual_room_test/issues/123) |
| tracing Helm / numeric values | 7 / 6 PASS | 실패 없음 |
| Phase7 runner | 365개 중363 PASS·1 FAIL·1 SKIP | 같은 guard assertion 실패. skip은 생략된 검증이며 전체 회귀 PASS가 아니다. |

안전한 test ID·예외 분류·경로/행으로 두 실패를 특정했다. CPython 표준 loader의 import 변환과 load_tests callback의 실제 중단을 분리하는 회귀, YAML 문자열 대신 command/args·CM mount·RBAC의 실제 구조를 비교하는 회귀로 수정한다. 실행기 본체의 판정을 성공으로 바꾸지 않는다. 이 CI는 backend capacity·실제 배포·부하 검증이 아니다.

[수신 artifact와 파일 SHA/실패 요약](artifact-review-summary.json), [CI helper](documents/ci-helpers.json), [rollout guard](infrastructure/rollout-guard.json), [tracing Helm](infrastructure/tracing-helm.json), [numeric values](infrastructure/numeric-values.json), [runner](phase7-runner/phase7-runner.json)는 정제된 JSON의 정확한 bytes다. artifact ZIP은 메모리에서 크기·서비스 checksum·파일명·JSON schema/민감 패턴을 검사한 뒤 저장하지 않았다. stdout/stderr·예외 메시지·응답·원시 ZIP/CI 로그는 내려받거나 Git에 저장하지 않았다.

각 원래 exit와 FAIL/SKIP을 보존한다. 후속 수정 후 VM/CI 결과는 별도 revision과 실행 ID로 기록하며, 이 실패의 cause와 cleanup 없는 CI 범위를 소급 바꾸지 않는다.
