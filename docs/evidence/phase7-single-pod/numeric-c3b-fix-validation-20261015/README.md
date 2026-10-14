# C3-B follow 결함 수정·VM runner 검증 — 2026-10-15

## 문제 → 변경 → 검증

[#107](https://github.com/daven-park/virtual_room_test/issues/107)의 원인은 finite API prefix의3초 deadline이
지속 follow에 상속된 것이다. [최초 FAIL·실제3s/0 대조](../numeric-c3b-readiness-20261015/README.md)는 보존한다.
[source](../../../../scripts/load/phase7-numeric-source.py)는 follow만0으로 분리하고 genuine EOF를 sticky FAIL로 유지한다.
실패 UTC·phase·process 종료코드·owned terminate·bounded stderr 고정 분류·actual limit을
[observer](../../../../scripts/load/phase7-numeric-observer.py)의 안전한 실패 이벤트에 연결했다.
분류는 단독 원인 확정이 아니며 raw stderr/명령 인자/JWT는 저장하지 않는다.

[VM227개 회귀](validation-summary.json): source `8a2a7a29ffd76313f492498e9235f1c5bfd2a877`,
archive `d63d09d8b78faa0d37e04dd483c7738325f18c93608ef886b1e7f116a452d972`.
fail/error/skip0·Helm lint0이다. mock child의3초 자연EOF와 timeout0의3.5초 이상 지속, 실제 권한 종료7,
stderr canary 비노출·sticky code·finally thread/process 종료를 새로 검증했다.
기존 identity/seq gap·reader budget·배치 rollback/restore/lease 회귀를 포함한다.
VM validation stage/archive를 제거했고 actual runner/공유 cache·inactive service를 보존했다. Mac에서 테스트하지 않았다.

[실제 저장소 코드의 GKE 읽기](fixed-runtime-summary.json): monkeypatch 없이6sample/seq13212→13257,
clock consistency 약2ms, numeric fail0·follow finally 종료.
[정제 숫자 근거](fixed-numeric-source-evidence.jsonl)는 numeric50행·baseline1·sample6이며
GC coverage/exclusive cause는 UNKNOWN이다. 짧은 읽기 결과를 capacity/idle/5VU PASS로 표현하지 않는다.

[실제 runtime](live-readonly-summary.json)·[환경/회복 읽기](live-preflight-summary.json):
developd34cdeb 두 앱 Synced/Healthy, Pod UID3e39790e…·imagef894…·JAR5fb… 유지,
Ready/restart0·frontend/concert200·queue0·Hikari pending/timeouts0. Cloud SQL RUNNABLE/Redis READY,
SQL 지표는180초 준비 기준으로만 통과했다. 엄격한15초 gate는 통과로 주장하지 않는다.

## 실제 VM 적용 경계

[교체 전 VM](vm-readonly-summary.json)은 worker0·기존12개/inode2049:399190이다.
Draft fix PR 준비 후 검증한 동일 revision/archive의17개 source를 atomic helper로 교체하고
credential 없는 hello17개 SHA/EOF 종료를 검증한다. 아직 이 기록 시점에 실제 runner 교체는 미실행이다.

## 보존·한계

기존 Pod 삭제와 trace 미회수 FAIL은 그대로다. 마지막 snapshot에서 적어도7span 상세가 미회수이고
그 이후 전체 손실량은 UNKNOWN이다. [#108](https://github.com/daven-park/virtual_room_test/issues/108)은 별도 보관 gate다.
원래1250VU exclusive cause와 새 numeric profile1000VU capacity는 미확정이다.
계정 생성/실제 부하/replica·HPA·IaC·DB/Redis reset·이미지/values 변경은 수행하지 않았다.
후속 순서는 [수락한 C3-B 계획](../../../PHASE7_NUMERIC_C3B_EXECUTION_PLAN.md)을 따른다.
