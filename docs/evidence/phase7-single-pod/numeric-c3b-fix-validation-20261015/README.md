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
[Draft fix PR #109](https://github.com/daven-park/virtual_room_test/pull/109)를 준비한 뒤
[동일 검증 revision/archive로 실제17개 atomic 교체](actual-install-summary.json)를 완료했다.
worker gate0/0·installed inode2049:439782·17개 SHA가 일치한다.
이전 inode2049:399190/12개 SHA는 `/home/buschanny/.phase7-capacity-runner.backup-4fj4p7yq`에
0700으로 보존했다. install report/manifest와 fixed helper+SOURCES AST는
`/home/buschanny/phase7-c3b-fix-20261014T235409Z`의 private report/recovery-tool에 보존한다.
성공 report의 `temporary_stage_removed=false`는 exchange 후 기존 backup을 의도적으로 남긴 뜻이다.
실제 추출 stage/archive는 제거했다.

[Mac controller→IAP SSH bootstrap hello](actual-hello-summary.json)는17개 SHA 모두 일치한다.
stdin에 JWT/config를 보내지 않고 EOF로 닫아 예상exit2/실제exit2·stdout hello1행·stderr0byte로 종료했다.
이 exit2는 부하 실패가 아니라 설정 없는 worker의 의도된 EOF 종료다. 부하 lifecycle PASS로 해석하지 않는다.
[종료 후 실제 VM](vm-final-readonly-summary.json)은 worker0·17/17 SHA·unexpected0,
Docker/socket/containerd inactive이며 [VM RUNNING](vm-state-summary.json)이다.
[정리/복구 준비](final-cleanup-summary.json)는 source/archive0·backup12/SHA·install report0600·공유 Collector SHA 보존을 확인한다.
[후속 GKE](live-final-readonly-summary.json)도 같은UID/image·두 앱 Synced/Healthy·Ready/restart0다.
PR은 Draft/미병합이며 최신 CI 상태는 PR checks에서 확인한다.

## 보존·한계

기존 Pod 삭제와 trace 미회수 FAIL은 그대로다. 마지막 snapshot에서 적어도7span 상세가 미회수이고
그 이후 전체 손실량은 UNKNOWN이다. [#108](https://github.com/daven-park/virtual_room_test/issues/108)은 별도 보관 gate다.
원래1250VU exclusive cause와 새 numeric profile1000VU capacity는 미확정이다.
계정 생성/실제 부하/replica·HPA·IaC·DB/Redis reset·이미지/values 변경은 수행하지 않았다.
후속 순서는 [수락한 C3-B 계획](../../../PHASE7_NUMERIC_C3B_EXECUTION_PLAN.md)을 따른다.
