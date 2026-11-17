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
