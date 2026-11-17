# bounded enter 앱 이미지의 기존 VM 검증

실제 GKE capacity와 구분하는 disposable VM 통합 검증이다. backend source는 `26cb3cad72c3352af27c6e22b734fa2ffd59ee47`, JAR은 `a945f1af88f9f03217d9c4c8b77f8aefd7ac36fd1802bf5c624d06743051b37c`다. [게시용 backend summary](backend-summary.json)와 [OFF/ON 합본](off-on-validation-summary.json)을 후보에 연결했다. 이미지 게시·실제 dev 활성화는 아직 수행하지 않았다.

| 검증 | 결과와 범위 |
| --- | --- |
| backend / Python / focused | 105 / 391 / 23개 PASS, 실패·오류·skip0. 당시 Python391은 load349+CI42의 결합 실행, focused23은 그중 bounded15+remote8이다. source26cb의 실제 실행 근거를 재사용했고 ON 최종 시도에서 다시 실행했다고 쓰지 않는다. 후속 runner 정합 수정의 최종 회귀는 별도다. |
| dev와 동일 JRE | release/libjvm 두 SHA와21.0.12.1+1-LTS·JFR 모듈·JAR/agent/entrypoint·image labels 대조 PASS |
| numeric OFF | 동일 source/JAR/agent/entrypoint/baseJRE로 재빌드한 이미지에서64표본·4비표본의68enter 전체 고정 진단, 비표본 JWT_REVOCATION/REDIS_TIMEOUT503·정리/404 확인.562span·142,393B, 실제 Collector accepted=sent562. OFF/ON 이미지ID 동일성은 주장하지 않는다. |
| numeric ON | [재확인](on-recheck-summary.json)에서 같은68enter/64표본·비표본 span0·전체 요청 고정 진단/표본 HTTP coverage PASS.572span·144,918B, accepted=sent572 |
| 로그 진단 | ON bounded tail216,314B를 줄 경계를 보존한4개 chunk(최대65,374B)로 frozen parser에 전달. unknown/agent ERROR0, scheduler ERROR1 및 Redis/QueryTimeout 고정 타입 확인. 의도한 Redis pause 실패와 로그의 배타적인 인과는 UNKNOWN |
| 소유/복구 | worker0·기존 runner18개 불변, Docker/socket/containerd inactive 복귀, container0·volumes 불변, 소유 source/image/tmp/archive 삭제 PASS |

68enter는 정책 cap 검증용 합성 quota clock을 사용했다. 원래 full 진단6요청과 bounded64표본이 같은 Collector에 있으므로 파일 전체 byte/span/counter를 bounded 요청만의 양으로 해석하지 않는다. 64표본 coverage와68개 전체 요청 고정 진단은 각각 별도로 검사했다. known request70·incremental metrics는 누적 trace 집합이며 전체 enter는74개다. VU/RPS·실제 capacity가 아니다. SDK loss·이전 bounded log tail 밖 coverage·JFR 배타적 원인은 UNKNOWN이며 hard byte bound를 증명하지 않았다.

이 fixture의 표본 coverage는 각 HTTP trace와 orphan 여부다. 누적 역할 union·role_max는 개별 표본의 DB/Redis 역할 완전성을 증명하지 않는다. [#125](https://github.com/daven-park/virtual_room_test/issues/125)의 후속 GkeObserver 검사와 최종 VM 회귀에서 요청별 네 역할을 별도로 요구하며, 이번 앱 smoke proof를 그 gate의 PASS로 재사용하지 않는다.

## 최초 실패와 보완

1. 초기 원격 준비의 BrokenPipe는 VM 프로그램 실행 전 발생했고 원시 stderr는 보관하지 않았다. 전송 코드가 단일 Linux argv 상한보다 큰 구조임을 정적으로 확인해 작은 stdin bootstrap 전송으로 보완했다. 이전 raw 원인을 확정했다고 쓰지 않는다.
2. [첫 OFF 실패](first-off-failure.json)는 private fixture AssertionError의 위치/메시지가 누락돼 원인 UNKNOWN이다. [같은 소스 재검증](off-pass-on-failure.json)에서 OFF는 PASS했지만 ON은 FAIL했다. 이를 성공 기록으로 덮어쓰지 않는다.
3. [ON 최소 진단](on-assert019-failure.json)에서 `VM_FIXTURE_ASSERT_019`·fixture519행까지 확보했다. [정적 분석](assertion-analysis.json)은 parser 입력 상한64KiB와 fixture tail256KiB의 불일치를 확인했다. 관측 키가 없을 때도 ERROR 카운트 비교가 실패하므로 당시 실제 ERROR 발생 여부는 UNKNOWN이다.
4. runtime13·앱 소스/JAR/JRE를 바꾸지 않고 private fixture의 parser adapter와 숫자 snapshot만 보완해 ON 한 번을 재검증했다. 전체 bounded tail을 <=64KiB 줄 단위 chunk로 검사하며 단일 초과 줄/관측 실패는 FAIL한다. 원래 UNKNOWN을 소급 확정하지 않는다.

[파일 checksum 목록](evidence-manifest.json)은 정제된 원본 JSON을 정확한 bytes로 복사한 값이다. 원시 stdout/stderr·JWT/CSV/setup_data·OTLP/JFR·응답은 Git에 저장하지 않았다. backend 테스트 성공·OFF/ON fixture 성공은 최종 runner 회귀/C5/실제1000VU 통과와 다르다.
