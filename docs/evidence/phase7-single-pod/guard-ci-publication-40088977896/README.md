# 수정 guard 이미지 게시 — 2026-10-24

PR [#119](https://github.com/daven-park/virtual_room_test/pull/119)의 develop `85be4ef5b81e3b70cd9ff166f8f31297c11ee389` 병합과 필수 검사7개를 확인했다. 병합 tree는 검증한 head `57c4adc9c8aee8883fbf57b4c249316ed345111a`와 같다. 해결 범위를 대조해 #118/#120을 Closed로 재조회했다. 실제 gate가 남은 #116/#108은 유지한다.

[수동 게시 실행40088977896](https://github.com/daven-park/virtual_room_test/actions/runs/40088977896)은 guard만 선택하고 정확한 merge SHA·게시 ON으로 실행했다. 일반 backend/frontend·diagnostic job은 skipped다. source13개/VM proof·native15개/smoke7개·명시 subnet을 인증 전에 통과했고 전용 tag404 확인→push→manifest/config→불변 pull 검증이 성공했다. [게시 결과](ci-publication-summary.json)의 tag@digest를 새 후보와 관측기에 연결한다. 실제 앱 이미지는 교체하지 않는다.

- [준비 결과](ci-preparation-summary.json), [source 대조](source-review-summary.json): Docker28.0.4, native exit0/stderr0, network/context 정리 확인.
- [workflow 단계](ci-workflow-summary.json), [소유 tag 정리](ci-cleanup-summary.json): 모두 성공. cleanup의 pushed=false는 정리 단계가 push를 수행하지 않았다는 뜻이며 실제 게시 성공은 publication의 pushed=true다.
- [artifact 검토](artifact-review-summary.json): 안전 summary5개를 ZIP/JSON 크기·중복key·비정상숫자·민감패턴 검사 후 받은 byte 그대로 보존했다. 원시 workflow 로그/ZIP·credential은 저장하지 않았다.
- [게시 전 실제 baseline](prepublication-baseline-summary.json): 두 Argo 앱 develop85be4ef Synced/Healthy, backend·Collector Ready/restart0. Pod는10월22일 시작된 새 UID이며10월17일 Pod와 같다고 기록하지 않는다. 교체 원인은 이번 읽기로 확인하지 않았다.

이 성공은 이미지 게시의 근거다. UID 음성/fresh 정상 실제 gate·profile3 적용·runner/부하·capacity 성공은 별도 검증한다. 기존 실패와 capacity UNKNOWN을 보존한다.

후보 연결 후 기존 VM에서 [집중24개](vm-observer-v1-result.json)·[전체375개/Helm](vm-full-v1-result.json)가 실패/오류/skip0으로 통과했다. guard5종을 제외한 렌더링은 기존 profile2와 byte/SHA가 같고 unarmed는 실패·synthetic binding은 성공했다. [전송 source](vm-source-verification-summary.json)의 비문서314개는 현재 bytes와 같다. [종료](vm-vm-after-summary.json)와 [소유 정리](vm-remote-cleanup-summary.json)는 runner18/backup/worker0·Docker inactive·VM RUNNING을 보존했다. 최초 helper의 MODE 문자열 치환 SyntaxError는 테스트/원격 프로그램 실행 전 준비 실패로 별도 보존하고 생성 코드 compile 검사를 추가했다.

[새 관측기 baseline](current-fixed-guard-baseline-summary.json)은 새 guard digest를 참조하며 같은 실제 Pod/Argo 상태다. [현재 trace inventory](current-trace-inventory-summary.json)는 파일0/byte0이다. 정상 보존 계약은 nonempty source/known nonce coverage를 요구하므로 빈 자료를 임의 PASS receipt로 만들지 않는다. UID 음성은 synthetic test-only로 구분하고 정상 gate 전에 별도 관측 calibration/정리와 새 실제 보존이 필요하다.
