# Request event continuous follow — #110 VM 검증

> 후속 병합 상태: [#111 develop9bcc68c/실제 재점검·#110 Closed](../request-c4-recheck-readiness-20261015/README.md)를 확인했다. 아래 Draft/OPEN은 적용 당시 기록이다.

2026-10-15 사용자가 [수정 계획](../../../PHASE7_REQUEST_EVENT_STREAM_PLAN.md)을 수락해 구현·기존 VM 회귀를 수행했다.
수락 범위는 실제 수정/Draft PR/push/동일 검증 runner 교체·credential 없는 hello까지다.
실제 새 계정·부하/idle·5VU 재실행은 포함하지 않는다. 이번 단계의 마지막 상태는 아래 후속 적용 기록을 따른다.

## 문제 → 변경 → 검증

[원래 C4 FAIL](../phase7-20261015T012230Z-numeric-c4/README.md)에서 client201 요청10건은 server BEGIN/END와
trace가 있었으나 반복 snapshot의 현재 로그 노출 범위가 이동해 관측에서 누락됐다. 이는 Pod capacity 실패가 아니다.
`phase7-request-source.py`가 첫 요청 전에 identity-fenced follow를 연결하고 bounded strict event를 보존한다.
Snapshot은 overlap 대조에만 사용하며 follow coverage를 대신하지 않는다. 서버 선도착·늦은 client nonce를 연결한다.
고정 예산·40초 coverage·중단/진단/정리 계약은 [runner](../../../../scripts/load/PHASE7_RUNNER.md#request-event-continuous-follow--110-2026-10-15)를 따른다.

| 시도 | source / 실제 결과 | 근거 |
|---|---|---|
| 1 준비 | `8a840da`; archive checksum mismatch, 테스트 미실행·FAIL | [최초 실패](attempt-1-preparation-summary.json) |
| 2 회귀 | `0198162`; Python241 / failure0 / error0 / skip0, Helm0·PASS | [전송](attempt-2-transfer-summary.json), [검증](attempt-2-validation-summary.json) |
| 3 최종 회귀 | `22d64dd`; Python242 / failure0 / error0 / skip0, Helm0·PASS | [전송](attempt-3-transfer-summary.json), [검증](attempt-3-validation-summary.json) |

최종 source는 `22d64dd87878232776344293281b3f24649e6072`, Git archive SHA256은
`912f945a2d5cc35a6a539e4677f13fd31e2c20d0d85154c8ab4e93ab76cc3fe1`이다.
문서만 추가한 후속 PR head와 runtime 검증 commit을 구분한다. SOURCES는 신규 module을 포함한18개다.

시도1은 전송 완료를 await하지 않고 검증을 시작한 원격 작업 제어 오류다. 검사 시점의 archive SHA가
기대값과 달라 테스트 전에 중단했다. 전송 완료→SHA 대조→실행을 순서대로 기다리는 경로로 수정했다.
당시 raw archive 부분 byte는 별도 보관하지 않았고 실패 근거를 삭제하거나 PASS로 바꾸지 않았다.
각 회귀의 finally에서 소유 source/archive를 제거하고 실제 runner inode/전체 SHA 유지와 services 상태를 확인했다.

최종 검증은 기존 `ticketing-k6-load` Linux VM에서 수행했다. Mac은 편집/Git/정적검사/원격제어·기존 GKE 읽기 관측만 수행했다.
실제 child pipe로 snapshot에10건이 사라진 상태를 재현해 follow BEGIN/END10/10·pending0과 늦은 client 등록을 확인했다.
추가로 snapshot overlap 중복/상충, 진짜 누락과40초 grace/final FAIL, EOF/partial tail/분할 Forbidden stderr,
line/raw/queue/snapshot cap·느린 consumer, finite timeout/silent follow, identity/restart/expected fence,
thread 생성 실패와 finally 종료, 완료 nonce 만료, 고정 진단의 remote bridge/canary 비노출을 검사했다.
이 숫자는 mock/회귀의 결과이며 실제 서비스 부하 성과나1500VU 수용을 뜻하지 않는다.

## 적용 전 고정 조건

[읽기 점검](live-readonly-summary.json)은 두 Argo 앱 develop `7b219dd` Synced/Healthy,
Pod UID `3e39790e-aea6-40df-892c-357670a7de33`, backend 이미지 digest `f894979a83538b8a34ec25fa165f928998e55599b6e46644dc35705776e770dd`,
JAR/agent SHA 유지·Ready/restart0/OOM0를 확인했다. trace 파일663,926bytes/inode는 읽기 inventory만 확인했고 삭제하지 않았다.
[초기 VM](vm-readonly-summary.json)과 [적용 전 VM](vm-install-baseline-summary.json)은 worker0·기존17개 source/
inode `2049:439782`, docker/docker.socket/containerd inactive를 확인했다. `passed`는 worker0 점검이며
새18개와의 SHA 불일치/신규 module 미설치는 교체 전의 예상 상태다. 최종 source 일치는 후속 적용 gate에서 확인한다.

## 실제 runner 적용·종료 gate

[Draft fix PR #111](https://github.com/daven-park/virtual_room_test/pull/111)을 develop 대상으로 생성하고
본문에 `Closes #110`, [이슈 연결](fix-pr-summary.json)을 확인했다. #110은 미병합 OPEN이며 #108도 유지한다.
[같은 검증 archive 재전송](actual-transfer-summary.json) 후 worker0/exclusive lease와 기존 전체 SHA/inode를
대조해 [atomic runner 교체](actual-install-control-summary.json)를 수행했다. 신규 target inode는 `2049:439885`다.
[완료 source 대조](completion-source-review-summary.json)는 최종 테스트 commit22d64dd/동일 archive/18개 manifest와
[실제 hello18개 SHA](actual-hello-summary.json)가 모두 일치함을 확인했다. credential/config를 보내지 않고 stdin EOF로
worker가 exit2인 예상 거부 경로로 종료했고 stderr0·hello1행이었다. HTTP 부하를 시작하지 않았다.

기존17개 전체 파일/hash/inode `2049:439782`는 VM private0700 backup
`/home/buschanny/.phase7-capacity-runner.backup-sxux06e2`에 보존했다.
새 manifest/0600 install report/최소 recovery tool은 VM 소유 디렉터리
`/home/buschanny/phase7-request-stream-20261015T030606Z`에 유지한다. 선행12개 backup도 유지한다.
install report의 `temporary_stage_removed=false`는 exchange 뒤 그 디렉터리를 복구용 backup으로
보존한 결과다. 소유 검증 source/archive 제거와 구분한다. 실제 rollback은 필요하지 않았다.

[최종 정리](final-cleanup-control-summary.json)는 worker0·18개 hash 일치·17개 backup hash/0700·0600 report,
소유 source/archive 잔여0·기존 shared Collector SHA/cache·선행 backup 보존·Docker/socket/containerd inactive를 확인했다.
[후속 GKE 읽기 점검](post-live-readonly-summary.json)은 같은 Argo revision/Pod UID/이미지/JAR/agent·Ready/restart0와
trace inode/663,926bytes 유지(내용 읽기/삭제 없음)를 확인했다. [제어 경로 종료 점검](controller-final-state-summary.json)은 대상 follow/port-forward0·자격 증명 생성 없음·VM RUNNING을 확인했다.
PR 최신 head CI 결과는 [PR checks](https://github.com/daven-park/virtual_room_test/pull/111/checks)를 따른다.

## 다음 절차와 해석 경계

다음은 사용자 PR 검토/병합과 #110 해결 검증·Closed 재조회다. 실제 C4 idle/VM5VU 재실행은
병합/source gate 뒤 별도 실행 계획을 설명·수락받아 진행한다. #108 live retention gate 전에는 고부하/확장으로 넘어가지 않는다.
원래 C4 부하·회복 FAIL, 사후 Cloud Logging 회수, #108 보존 gate와 기존1250VU exclusive cause UNKNOWN은 유지한다.
source 시작 이전/새 연결 공백은 UNKNOWN이다. 실제 node logfile/inode rotation 이력을 조사했다고 주장하지 않는다.
