# 2026-10-25 bounded 진단 이미지 실제 전환

PR [#122](https://github.com/daven-park/virtual_room_test/pull/122)의 exact head `02ef64f1b954667f55a8b4df44436eafa4642649` 필수7개 성공과 develop merge `ef6ce97dc20c939d4db312322bd94a1342988216`를 확인했다. 시각은 별도 표기가 없으면 UTC이며 날짜 제목은 KST다. [허용 목록 요약](rollout-summary.json)은 실제 보존·최초 중단·동일 작업의 후속 검증을 구분한다.

## 최초 중단과 확정 범위

새 보존 CLI1회에서 기존 Pod의9span/2,563byte·요청1개 coverage와 독립 receipt를 확인했다. immutable 외부 CM 생성 뒤 제어기가16:01:14에 `hook_not_in_owned_operation`으로 중단했다. 작업 종료 요청도 exit1/stderr87byte·고정 indicator 없음으로 실패해 최초 activation FAIL·복구 UNKNOWN을 유지한다.

이후16:01:35 재조회에서 동일 App UID·operation 시작16:01:09·merge revision의 네 PreSync hook과 Argo 작업이 Succeeded였다. 새 backend Pod도 생성됐다. 등록 함수는 App operation snapshot을 먼저 읽고 Kubernetes 객체를 뒤에 조회하므로, 실제 hook 생성이 Argo 상태 반영보다 빠를 때 정상 객체도 거부하는 시간차 결함이 있다. 이번 이력도 그 가능성을 뒷받침하지만, 중단 직전 resources snapshot이 없어 정확히 어느 레코드가 누락됐는지는 UNKNOWN이다. 종료 오류를403/422·권한 문제로 단정하지 않는다. [#126](https://github.com/daven-park/virtual_room_test/issues/126)에 원인 범위와 보완을 기록했다.

## 동일 작업의 후속 실검증

새 Sync·TTL 연장·receipt 갱신·rollback 없이 원래 작업만 다시 검증했다. 최초 실패 파일은 수정하지 않고 SHA로 후속 근거에 연결했다. App UID/spec·exact operation 시작/요청 hash·merge/CI/Project·CM UID/body와 이미 관측한 hook4 UID/생성 시각/content를 대조했다.

실제 guard Pod의 승인 digest·exit0·complete·target/2,563byte 검증을 확인했다. 새 Pod `78c10669-6578-479f-80fa-40671803d1cb`의 승인 이미지·JAR/agent/entrypoint·JRE·numeric3·JFR repository 권한/물리 budget·native heartbeat·readiness UP·frontend/concert200과 두 container Ready/restart0을 확인했다. 같은 소유 UID의 hook4/Pod와 외부 CM 정리를 통과했고 새 desired target을 유지했다. 후속 검증 PASS는 최초 제어기 실행을 PASS로 고친 결과가 아니다.

backend1·자원/입장 정책·Cloud SQL/Redis·production은 유지한다. VM runner/idle/full5·bounded5/C5와 최신 capacity는 별도 후속 gate이며, 이 전환만으로 용량 또는 Phase7 전체 완료를 주장하지 않는다. 원시 stderr/응답·OTLP/JFR·토큰은 저장하지 않는다.

## 제어기 보완 후보 회귀

원래 controller를 보존하고 별도 후보에 hook 등록15초 제한 재조회·후보 UID/content/operation 고정·교체 즉시 거부와 종료 오류 고정 분류/동일 작업 충돌 제한 재확인을 추가했다. [VM mock29개 결과](controller-mock-summary.json)는29 PASS/failure0/error0이며 실제 API·계정·부하는 호출하지 않았다. 최초 tar directory entry를 file로만 가정한 준비 실패는 test 미시작으로 보존하고 extraction 검증 수정 뒤 별도 결과로 통과했다. 설치된 runner18·현재/과거 백업·inode/hash/0700·worker0·daemon inactive3을 전후 대조하고 소유 원격 자료를 제거했다. 후보는 private 실행 도구이며 새 실제 rollout에서 사용한 결과가 아니다. #126은 남은 도구 관리/적용 검증을 위해 Open을 유지한다.
