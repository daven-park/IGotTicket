# #134 격리 VM 저장 경계 검증과 첫 drain 실패

2026-10-26 KST 기록이다. [bounded5 실제 결과](../bounded5-readonly-20261026/README.md) 다음의 [유한 실험 진입 계약](../../../PHASE7_BOUNDED_CAPACITY_ENTRY.md)을 구현했다. **최신 실제 통합은 WAITING 주입 사전조건 오류로 중단했고, 원판정과 관측 보완을 기록**이다. 저장량 경계·최악 경로·#134 전체 PASS와100VU 이상 용량은 아직 미확인이다.

## 범위와 고정 조건

기존 `ticketing-k6-load`에 새 소유 source/출력 경로와 loopback PostgreSQL/Redis를 사용했다. 실제 GKE·Cloud SQL·Memorystore 계정/부하·replica/HPA·앱 배포는 변경하지 않았다. VM 자체도 원래 RUNNING을 유지하며 Docker/socket/containerd는 각 작업 후 inactive로 돌린다. 기존 runner18개와 백업17/18/18의 hash/inode/mode를 전후 대조한다.

- 앱은 기존 게시 digest `058524b0ca3b1647aed3621bc928345d22c9e4d12e1a7dd75163bda197dac571`, JAR `a945f1af…`, agent `bbf83c15…`, entrypoint `e9d2a50e…`와 동일 JRE의 SHA를 실제 검증한다. 앱 자원은750m/768Mi·numeric ON이다.
- native Collector0.159.0의 기존 고정 SHA `977816fd…`와 실제 config `aad0c21a…`를 검증한다. absent failed counter를0으로 보충하지 않는다.
- 단위 테스트의 Docker/I/O stub, 실제 loopback RESP socket, 실제 게시 JAR/Collector HTTP 통합은 각각 다른 근거다.
- [VM runtime](../../../../scripts/load/phase7-vm-fixture-runtime.py)·[proxy](../../../../scripts/load/phase7-redis-fixture-proxy.py)·[통합 fixture](../../../../scripts/load/check-phase7-bounded-capacity-local.py)는 기존 runtime 보호 목록을 바꾸지 않는다. 합성 quota clock은 정책 경쟁을 빨리 만들기 위한 변수이며 운영 RPS/VU로 환산하지 않는다.

## 준비 실패와 VM 회귀

[이미지 획득 근거](artifact-acquisition-summary.json)에 최초 pull exit1/stdout0B·stderr289B 폐기와 후속 진단을 분리했다. Docker 설정 없음·익명 manifest401·기존 VM 서비스 계정 인증200을 관측한 뒤, VM 자체 자격 증명의 임시 private Docker 설정으로 같은 digest를 가져왔다. 임시 설정 삭제·inactive3 복귀는 수집한 안전 summary의 실제 판정이다. 원본 stderr가 없어 그289B의 배타적 세부 오류를 후속401로 소급 확정하지 않는다. Mac cloud credentials 복사·권한/scope 확대·새 build는 없다.

첫 회귀 wrapper는 상대 start-directory만 받는 CLI에 절대 경로를 전달해 보고서 생성 전에 중단됐다. 원본 FileNotFoundError·테스트0개를 보존하고 호출 인자만 수정했다.

| 근거 | 판정과 범위 |
| --- | --- |
| 최초 준비 후59개 | 실제 VM PASS·FAIL/ERROR/SKIP0. 같은59개의 반복 결과를118개 독립 성공으로 합산하지 않는다. |
| [중단 신호 보완 후60개](focused-validation-summary.json) | 실제 socket/RESP18 + Docker/I/O stub runtime26 + 진단/파일/신호 경계16. 실제 앱 통합과 구분한다. |
| 첫 실제 통합 전 전체 Python 부하 도구 | 438개 PASS·FAIL/ERROR/SKIP0. 위60개가 포함되므로498개로 합산하지 않는다. |
| [drain 보완 후64개](drain-followup-validation-summary.json) | 18/26/20개 PASS·FAIL/ERROR/SKIP0. 불완전→완전 export, window reset, 즉시3표본 거부, 관측 실행시간의60초 경계 실패를 추가했다. |

source-v4 archive는 base `692c848`와 검증한 overlay이며 실행·테스트6개 bytes는 `76000eb`와 일치한다. archive 전체가 그 commit이라고 단정하지 않는다. 이후 drain 후보 역시 base/overlay·개별 source SHA를 별도 기록한다. 모든 회귀 전후 runner/백업과 inactive3는 불변이었다. frozen VM source는 후속 검증 때까지 보관한 뒤 마지막 종료 점검에서 소유 범위만 정리했다.

## 첫 실제 통합 실패와 직접 원인

[원판정과 전체 허용 수치](first-integration-failure.json)를 보존했다. `real_bucket_calibration`의 `fixture_drain_unstable`가 첫 실패다. 실제 cap72 HTTP·재시도 최악 경로·4MiB·별도 JWT503 epoch에는 진입하지 않았다.

| 실제 관측 | 파일/논리 byte | 고유 span | accepted/sent | 의미 |
| --- | --- | --- | --- | --- |
| cleanup 직후 첫 snapshot | 0/0B | 0 | null/null | 아직 lazy counter/trace가 관측되지 않음.0으로 추론하지 않음 |
| 약10.02초 뒤 snapshot | 1/2723B | 9 | 9/9 | 그 사이 실제 export·파일 생성이 관측됨 |

old fixture는 첫 snapshot부터 동일해야 한다고 요구했다. 두 관측의 inventory/counter 변화가 그 assert를 직접 실패시킨 것을 코드 위치와 수치로 확인했다. **HTTP 종료 직후 export가 이미 끝났다는 fixture 가정이 원인**이며 앱 다운·Collector 손실을 확정한 결과가 아니다. 정확한 export 완료 시각·단독 지연 원인·SDK 손실은 UNKNOWN이다.

원래 통합 FAIL은 유지했다. 별도0-offset 보존은 표본1개/9span/2723B·미보존0·독립 verify PASS이고 ACK/rollout false·삭제0·SDK UNKNOWN이다. 이후 SQL/Redis/app3개 container·소유2개 process와 proxy 연결/worker를 정리했고, 기존 source/백업·image/volume inventory·서비스 원복도 PASS다. probe는 이미지 사전 검증에서 별도로 제거됐다. 실패 뒤 보존/서비스 정상은 원래 통합 PASS를 뜻하지 않는다.

## 수정과 재검증 기준

새 DrainWindow는 불완전한 관측을 DRAINING으로 보존한다. actual accepted=sent=고유 span·client coverage·remaining/partial/duplicate0·HTTP in-flight0과 정상 epoch의 요청별 역할을 확인한 뒤, 같은 실제 inventory/counter3개가 실제20초에 걸쳐 유지돼야 통과한다. 파일이나 counter가 바뀌면 안정 구간을 다시 시작하며 처음 관측을 지우거나 시각을 갱신하지 않는다. 관측 실행시간까지 포함한60초 PASS 경계를 검사한다. 숫자 gate5초·reader4초·저장4MiB·역할/보존 기준은 완화하지 않았다.

최초 오류와 release/disarm/정리 오류를 나누고, 실패 때도 최종 계정 수·전체 enter/서버 도착·완료·status 정합을 남기도록 보완했다. JWT/응답/원시 stderr·RESP·OTLP/JFR는 기록하지 않는다. 당시 수정 source의 재검증 계획이었으며 후속 실제 판정은 아래 실행별 기록으로 이어진다.

통합 통과 뒤에도 fresh 실제 Pod/Collector/source/누적 저장 여유를 다시 확인한 한 단계만 실행한다. #134 전100VU 이상, 일반 C5 live retention/reclaim, 원래7-04/05 분산 안전성·확장 비교는 미완료다.


## 두 번째 실제 통합: cap wave 중단과 진단 보완

[두 번째 원판정·수치](second-integration-cap-failure.json)는 전체 Python 회귀442개 PASS 후 calibration drain·실제 bucket 정책을 통과했다. 이어진72 HTTP/8계정 cap wave에서 `fixture_wave_worker`로 중단했다. 마지막까지83/83개 요청의 서버 도착·완료·client/server status가 일치했고 numeric538개·reader 오류0, cleanup 세션0·소유 container/process/연결 정리와 기존 runner/백업·image/volume·inactive3 복귀는 PASS다. retry·저장 경계·JWT 별도 epoch는 실행하지 않았다.

조사에서 검증 코드의 계약 결함을 확인했다. `QueueController.enter`는 CREATED201·REUSED200을 반환하지만 wave는201만 허용했다.8계정을 반복 사용하는 동시 요청에서 정상 재사용도 거부할 수 있었다. 뒤의 attempt3 성공 주입 역시 최종 REUSED를 만들면서201을 기대하는 같은 결함이 있었다. **이전 실행은 상태별 분포와 개별 worker 오류를 보관하지 않아, 이 결함이 두 번째 중단의 유일한 원인이었는지는 UNKNOWN이다.** 실제503/timeout이라고 소급 확정하지 않는다.

원래 실패 보존은 export 안정 전 실행돼 `preservation_coverage` FAIL(66개 표본/947span/234,932B)이었다. 종료 후 닫힌 파일은251,450B/1,013span·66개 coverage를 읽기 전용으로 확인했다. 이는 늦게 추가된 export가 있음을 보여주지만 마지막 counter 관측이 없으므로 원래 FAIL 영수증을 PASS로 바꾸지 않는다. HTTP span 최대4,694.090ms·Redis span 최대1,177.024ms를 관측했다. 이 시간만으로 Redis timeout·DB 병목·Nagle을 원인으로 단정하지 않는다. 정제 reader에는 HTTP status가 없어 trace로 원래 상태 분포를 복구할 수 없다.

수정 후보는201/200과 DTO `reused`·UUID 계약을 함께 검사하고, wave별 status/표본 수·각 worker의 고정 오류·전송 분류·서버 FAILURE source/code/status·retry event/attempt 건수를 기록한다. 관측 함수 자체의 예외에도 완료한 worker 집계를 finally에 남긴다. nonce/세션/JWT·응답/원시 stderr는 집계에 없다. 실패 후에도 bounded drain을 먼저 관측하고 strict 보존을 시도하며, drain 실패가 원판정을 덮거나 보존 시도를 막지 않게 한다. TCP_NODELAY 변경은 적용하지 않아 이번 재검증의 변경 변수에 섞지 않는다. 수정본의 실제 검증 결과는 별도 근거로 이어서 기록한다.

[응답 계약·실패 진단 보완 후 VM70개](enter-contract-validation-summary.json)는 proxy18/runtime26/경계26·FAIL/ERROR/SKIP0이며 기존 runner/백업·inactive3 불변을 확인했다. 동일한70개를 앞선64/68/69와 중복 합산하지 않는다. 실제 통합 판정은 이 단위 회귀와 구분한다.


## 세 번째 실제 통합: 정상200·최악 재시도 확인 후 검토 중단

[전체 회귀448개와 통제 중단 근거](third-integration-controlled-stop.json)에서 VM72 HTTP는 신규201 8건·재사용200 64건, selected64/unsampled8, CREATED8/REUSED64·worker 오류0이었다. 이 실행은201-only 결함의 수정 효과를 확인한다. 다만 누락된 두 번째 실행의 개별 status를 소급 복원한 결과는 아니다. 기본 clock의3enter/2표본/1비표본, cap epoch의 drain·개별 역할/전체 counter 정합을 통과했다.

실제 proxy 주입에서 attempt3 성공은 STATUS_SNAPSHOT_MISSING1·2→REUSED3/HTTP200, 소진은 MISSING1·2·3→RETRY_EXHAUSTED3/HTTP503이었다. 의도한 소진503을 앱의 자연 발생 장애나 운영 실패율로 환산하지 않는다. fixture 전용 삭제/재생성 횟수와 서버 attempt를 함께 대조했다.

독립 검토가 저장 경계 직전 fast64의 감시 누락을 발견했다. 이미4MiB를 넘은 뒤 새8 HTTP를 시작해 in-flight PASS를 만들 수 있는 수락 공백이었다. 저장 경계 실행 전에 정확한 소유 argv/uid를 다시 확인해 SIGTERM으로 정상 중단했다. retry drain 중 `fixture_interrupted` 원판정은 유지한다. 실패 경로의 bounded drain과70표본/957span/238,483B·미보존0·독립 보존 PASS, 세션0·소유3container/2process/연결 정리·기존 runner/backup·image/volume·inactive3 불변을 별도 확인했다. 이 통제 중단은 앱 다운이 아니다.

후속 후보는 fast64에도 같은 budget gate를 적용하고 관측된 stop 뒤 새 wave를 차단한다. SQL lock 획득 후에도 새 worker를 발행하기 전 실제 저장량을 다시 읽는다. 이미 초과한 상태에서 in-flight0이면 그대로 실패하며 새 요청으로 성공 조건을 만들지 않는다. 첫 초과 관측·stop snapshot을 남기고 span 한도 선행 중단은 저장량 중단과 구분한다. 이 검사는 polling이며 비동기 파일의 물리적 최초 byte 초과 시각이나 이미 제출된 worker의 HTTP 시작0을 증명하지 않는다. TCP 변경은 적용하지 않았다.

[저장 경계 guard 후 VM73개](storage-stop-validation-summary.json)는 proxy18/runtime26/경계29개·FAIL/ERROR/SKIP0과 기존 runner/백업·inactive3 불변을 확인했다. 관측된 초과 후 신규 worker 발행 차단, fast cohort의 동일 gate, 대체 span 한도 분류 회귀를 추가했다. 이후 실제 통합은 아래 네 번째 FAIL 기록으로 이어진다.


## 네 번째 실제 통합: WAITING 주입 전제 불충족으로 중단

[네 번째 원판정과 전체 허용 수치](fourth-integration-injection-failure.json)에서 전체 회귀451개 PASS 후 cap72는 신규201 8건·재사용200 64건, 실제 HTTP in-flight peak72/선택64와 표본64/비표본8을 확인했다. 모든 cap 응답과 서버 진단이 일치했고 해당 wave의 예기치 않은503은0이다. WAITING_MEMBER_MISSING28건 후 attempt2 재사용28건도 관측해 단순201/200 집계와 실제 경로를 구분했다. 이 수치는 VM 합성 quota의 짧은 경쟁 검증이며72VU 지속 용량이나 GKE 성능이 아니다.

attempt3 성공200 주입은 다시 확인했으나 소진 주입에서 proxy의 `fixture_waiting_required`가 먼저 발생했다. proxy는 attempt1·snapshot0·삭제0·재생성0에서 중단했고 앱은 `CONTROLLER / REDIS_TIMEOUT / 503`을 기록했다. fixture는 HTTP503만으로 의도한3회 소진을 성공 처리하지 않고 `fixture_retry_injection_unverified`로 실패했다. 원래 서버503과 주입 실패·최종 proxy 오류는 모두 보존한다. 실제 GKE Redis 또는 Cloud SQL 장애로 분류하지 않는다.

직접 실패 조건은 `_delete`의 `zranks>0 AND session status=WAITING` 거부다. 이 함수가 실패하면 proxy의 소유 연결이 닫히고 앱 Redis 요청이 정상 완료되지 않는 경로를 코드와 고정 오류로 확인했다. 다만 두 하위 조건을 기존 summary가 기록하지 않아 **순위 조회 부재와 실제 세션 상태는 NOT_RECORDED**, scheduler가 READY로 전환했는지는 UNKNOWN이다. scheduler 활성 상태의 경쟁이 가능한 것은 실제 코드의 가설이며 이번 실행의 배타적 원인 확정은 아니다. disposable Redis/앱은 finally에서 정리돼 원래 세션 상태를 사후 조회할 수 없다.

실패 후 bounded drain과70표본/1,072span/267,173B·미보존0·독립 보존 PASS,87/87 서버 도착·완료·status 정합, numeric928개·reader 오류0을 확인했다. 소유3container/2process·연결과 세션0, 기존 runner/backup·image/volume 불변·inactive3 복귀는 PASS다. 저장 경계·JWT 별도 epoch는 실행하지 않았다. #134 전체/100VU 이상과 원래 Phase 완료는 pending이다.

[새 프로세스에서 다시 연4개 보존 영수증](independent-receipts-summary.json)은 각각 pinned manifest/payload와 byte/span/coverage 판정을 재검증했다. 두 번째 `preservation_coverage` FAIL도 그대로 확인했으며 다른 보존 PASS로 덮지 않았다. 모든 receipt의 ACK/rollout false·삭제0을 유지한다. 이후에는 WAITING 사전조건의 attempt·실제 ZRANK 관측 수·허용 enum 세션 상태를 실패 전에 남기도록 보완하고, 상태 경합을 재현/제어한 다음 저장 경계 실험을 재개해야 한다. guard를 완화하거나 production 입장 정책을 바꾸어 통과시키지 않는다.


## 진단 보완과 현재 결론

[WAITING 진단 후 VM76개](waiting-diagnostic-validation-summary.json)는 proxy21/runtime26/경계29개·FAIL/ERROR/SKIP0과 기존 runner/백업·inactive3 불변이다. 실패 전 attempt·ZRANK 관측 여부·허용 enum 세션 상태를 보관하고, ZRANK 부재일 때 기존 short circuit과 추가 Redis 읽기0을 유지한다. READY/EXPIRED/ABSENT/임의 상태·canary 비노출을 실제 loopback socket 회귀로 확인했다. guard와 TCP 설정·production 정책은 바꾸지 않았다. 새 진단은 과거 값을 복구하지 않으며 실제 앱 통합은 추가 실행하지 않았다.

현재 #134는 OPEN이며 실제 저장 경계·최종 overshoot/여유·별도 JWT503 epoch가 pending이다. 다음은 WAITING/READY 전제 재현과 상태 제어 검증 후 해당 경계를 다시 실행하는 것이다. 이후 fresh 실제 누적/Pod/Collector gate와 한 단계 부하, 원래7-04/05가 남는다. 실제1,000VU/다운 임계치·확장 효과 또는 Phase7 전체 완료로 기록하지 않는다.


## 최종 회귀·종료 상태

[최종 VM 전체 회귀454개](final-regression-summary.json)는 FAIL/ERROR/SKIP0이며 위76개가 포함된다. 앞선451/448/442/438개 결과와 중복 합산하지 않는다. source-v12는 base `c4588f3`와 검증한 overlay이고 실행·회귀6개 파일 SHA를 각각 기록했다. archive 전체가 최종 commit이라고 단정하지 않는다. 진단 변경 후 실제 앱 통합은 재실행하지 않았으며 최신 실제 원판정은 네 번째 FAIL이다.

[소유 임시 source12개 정리](owned-source-cleanup-summary.json)는 모든 원본 file map/SHA·소유자·0700·symlink 부재·활성 실행 부재를 확인한 뒤 해당 source 디렉터리와 생성 Python cache만 제거했다. 원래 runner18개·backup17/18/18의 hash/inode/mode·기존 worker0·서비스 inactive3는 전후 동일했다. 정제 trace/보존 영수증·과거 FAIL 자료는 삭제0이며 기존 image/volume/cache를 prune하지 않았다. Docker는 종료됐고 VM은 원래 RUNNING을 유지한다. 실제 GKE/Cloud SQL/Redis 상태를 이번 종료 점검에서 새로 조회한 것은 아니다.
