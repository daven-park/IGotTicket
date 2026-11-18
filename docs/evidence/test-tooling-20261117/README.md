# T-0 테스트 도구 원격 검증 기록

[계약](../../TEST_TOOLING_SPEC.md)에 따라 Mac에서 테스트와 빌드를 실행하지 않았다.
실행은 GitHub Actions Ubuntu runner를 사용했으며 AWS 앱 EC2와 배포 상태는 변경하지 않았다.
수치와 원래 red 판정은 [정제한 요약](summary.json)에 보존했다. 원시 테스트 출력과 assertion 본문은 보존하지 않는다.

| 실행 | source | 결과 |
| --- | --- | --- |
| [최초 red](https://github.com/daven-park/virtual_room_test/actions/runs/44052626437) | `fbb4531` | TOOL-03 테스트에서 아직 없는 gate 모듈 import 실패. 기존80개 PASS, discovery error1 |
| [측정 도구 green](https://github.com/daven-park/virtual_room_test/actions/runs/44052902187) | `8dee50f` | helper88개 PASS, frontend14개 PASS, skip0. frontend 전체28개 production 파일 포함 |
| [신뢰 baseline red](https://github.com/daven-park/virtual_room_test/actions/runs/44053206048) | `720325f` | base 기준 baseline을 읽는 함수가 없어 신규3개 ERROR, 기존88개 PASS |

frontend 최초 baseline은 줄64/3008, 분기15/40이다. Vitest3.2.7/V8의 측정 분모이며,
테스트가 없는 production 파일도 포함한다. 이 낮은 결과를 그대로 기록하고 95% 달성으로 해석하지 않는다.
테스트 대상은 기존 feature flags, 인증 store와 queue tab 저장 동작이다.
backend 최초 baseline은 [독립 AWS 검증](../backend-test-coverage-independent-20261117/README.md)의 정수 수치를 유지한다.

최종 PR CI는 고정 baseline과 base commit의 baseline 모두에서 줄, 분기 비하락을 검사하고,
실제 PR base SHA에서 변경한 production 줄은 diff-cover95%, 변경 줄의 branch point arm은 JaCoCo/LCOV로95% 검사한다. 현재 manifest 자체의 비하락과 전체 source/report inventory도 검사한다.
이 도구 PR은 production 동작을 변경하지 않으므로 changed production 줄이 없을 수 있다.
그 결과를 전체 모듈95% 달성으로 표시하지 않는다. 최종 green과 source는 PR의 실제 check를 확인한다.

T-0d의 연습 엔진 테스트 이전과 도메인 R-1~R-5 구조 리팩토링은 완료하지 않았다.
미구현 엔진을 정상 baseline에서 green 처리하거나 테스트 삭제로 숨기지 않았다.

독립 리뷰에서 baseline manifest 자체 하락 우회 [#144](https://github.com/daven-park/virtual_room_test/issues/144), 변경분기 gate 누락 [#145](https://github.com/daven-park/virtual_room_test/issues/145), 보고서 inventory 누락 [#146](https://github.com/daven-park/virtual_room_test/issues/146)을 확인했다. 각각 회귀를 먼저 추가하고 보완하며 최종 green과 독립 재검토는 아직 대기 중이다.

## Final implementation and merge confirmation

Implementation aaf1baf passed all8 checks: [PR CI](https://github.com/daven-park/virtual_room_test/actions/runs/44055337617), [repository checks](https://github.com/daven-park/virtual_room_test/actions/runs/44055337599), and GitGuardian. Independent reading review confirmed that blocking findings were fixed. PR #142 merged into develop as1dc22c9, and issues #144, #145, #146 were verified CLOSED.

The final helper suite passed101 tests, frontend14 tests, backend full tests and both image builds. Backend95 and frontend28 tracked production sources matched report inventory. Per-file line/branch records and global counts matched. No production file was changed, so changed branch points were0 and applicable=false. This does not establish95% module coverage.

Earlier pending-review and pending-CI wording above describes the initial recording stage. The current implementation/merge state is this confirmation and summary.json. R-1 is a separate follow-up, not part of the AWS image deployed from6a410d7.
