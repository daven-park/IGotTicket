# 2026-10-26 bounded5·회복·무삭제 누적 snapshot 검증

[최신 full5 재진단](../numeric-diagnostic-retest-20261025/README.md) 뒤 같은 source·Pod·backend1·Cloud SQL/Redis·입장 정책·부하 VM을 유지한 **실제 bounded5 측정·회복·종료 후 점검·누적 읽기 전용 보존 하위 gate가 PASS**했다. 준비 중 오류와 최초 VM mock 오류도 아래에 원판정과 함께 보존한다. 최신 profile의1000VU 용량이나 전체 Phase7 완료를 뜻하지 않는다.

범위는 동일5VU 한 번과 **유한 무삭제·읽기 전용 누적 snapshot 하위 gate**다. [진입 기준](../../../PHASE7_BOUNDED_CAPACITY_ENTRY.md)에 따라 [#134](https://github.com/daven-park/virtual_room_test/issues/134)의 cap 동시성·최악 요청 경로·저장 여유·중단 후 drain VM 근거 전100VU 이상은 실행하지 않는다. 일반 C5의 live ACK/reclaim/unlink guard는 미구현이며 이 하위 gate를 전체 C5·Phase7 완료로 해석하지 않는다.

## 고정 조건과 누적 집합

- source: `c3b5dc8eff2505f76a4529d2926387316891a44a`; develop merge: `842e7e312b09172d86bf61cc06f040f42ab7baa1`. controller20/worker18의 기존 runtime bytes와 앱 이미지·시간 판정식·5초/4초 기준은 유지한다. 이 준비로 새 이미지를 게시하지 않았다.
- backend1/750m/768Mi·기존 Cloud SQL/Redis·입장 정책을 유지하고, 기존 VM을 lifecycle 발생기로 사용한다. replica/HPA 변경·증설·live trace 삭제·Pod 재생성은 범위에 없다.
- 선행 PASS full5의843개 sampled enter와 과거 FAIL의269개를 분리한다. 과거 FAIL은 known nonce 집합에만 포함하며 PASS 선행 단계로 승격하지 않는다.
- 실제 독립 검증한1112개(269+843)/9519span/2454029byte를 누적 seed로 고정한다. 두 client 집합을 다시 계산해 seed와 정확히 대조하며 seed를 중복 합산하거나 server의 unknown trace ID를 역편입하지 않는다.
- 이후 bounded의 모든 enter00/01 건수를 summary와 대조하고 sampled nonce만 누적 보존에 더한다. [표본 정책](../../../PHASE7_BOUNDED_TRACE_PLAN.md)은 cap64·10초 bucket당1개·cleanup00이며, 표본 수 제한을 byte/span hard bound로 해석하지 않는다.

## 실행 전 발견한 문제와 보완

원본 후보와 각 freeze·manifest·tar·harness·결과를 별도로 보존했다. 다음은 실제 앱 장애나 bounded 부하 실패와 구분한 준비 이력이다.

| 구분 | 발견·보완 | 검증 범위·한계 |
| --- | --- | --- |
| [#133](https://github.com/daven-park/virtual_room_test/issues/133) run ID 계약 | 후보가 stage manifest의 run ID를 account group과 같다고 가정했다. 실제 session 계약인 `run_id=group-Nvu`, `account_run_id=group`으로 맞췄다. | 실제 source/선행 manifest 대조와 정상·잘못된 suffix 거부 case. 새 bounded 실행 전에 발견했다. |
| #133 고정 실패 코드 기록 | registry 공백으로 구체 원인이 generic code로 뭉개질 수 있었다. 고정 control225개·tracked preservation24개만 허용하고 phase·UTC·예외class·허용 파일명/함수/line·errno를 기록한다. | 알려진 외부 Stop/PreservationFailure를 보존하고 임의 메시지·JWT canary는 폐기한다. 원시 예외 메시지·argv를 저장하지 않는다. |
| 실패 후 관측 누락 | 최종 summary 미생성·cleanup 잔여 등 입력 오류로 post-stop 실제 조회까지 생략될 수 있었다. 입력 실패를 기록한 뒤 VM→live→VM 관측을 이어가도록 분리했다. | readiness baseline이 없으면 SHA 고정 부모 baseline을 과거 조건 비교용으로만 사용하고 post PASS를 내리지 않는다. fallback도 무효면 live FAIL·두 VM 관측을 보존한다. C5 입구의 stage/recovery/evidence PASS·cleanup0 조건은 유지한다. |
| [#135](https://github.com/daven-park/virtual_room_test/issues/135) golden/proof 연결 | metadata의 SHA만 고정하고 참조 golden bytes와 원본 proof를 소비 지점에서 검증하지 않던 누락을 발견했다. | VM/API 전 원본 proof SHA·golden SHA·정확한 map/path·17/18 count를 검증하고, 한 번 검증한 map을 모든 경로에 전달한다. 내용/SHA/provenance 불일치 시 transport0을 검증한다. |
| harness 정적 준비 실패 | placeholder 치환이 다른 identifier까지 바꿔 SyntaxError가 발생했다. 고정 준비 실패 JSON을 남기고 치환을 수정했다. | 당시 VM·테스트·계정·부하는 시작하지 않았다. 코어/앱 실패로 합산하지 않는다. |

위 보완 후 core 독립 검토 critical0을 확인했다. 이는 실제 VM fixture나 현재 Pod의 PASS를 대체하지 않는다. 기존 source·검사 임계값·실패 거부 계약은 완화하지 않았다.

## 실제 VM mock: 첫 오류와 정정·재검증

첫44개 VM mock은 **40PASS/4ERROR(KeyError), assertion FAIL0**이었다. 네 case는 C5 성공·CLI 실패 거부·독립 verify 실패 receipt 보존·stderr canary 폐기 경로이며, 모두 `c5-preserve.py:7 main`의 고정 위치를 남겼다. 원본 보고서의 test ID·예외class·위치·원판정을 유지한다.

초기에는 fixture의 `_golden` 누락을 의심했지만 frozen test/tar와 해당 source line을 대조해 정정했다. `_golden`은 이미 있었고, bind stub metadata의 `source_sha256`이 빠져 있었다. **명시적 synthetic18 source map 연결만 수정**했으며 코어·실패 거부 조건을 바꾸지 않았다. 최초 tar/harness/결과를 덮어쓰지 않고 v3 입력과 별도 O_EXCL 결과 경로를 사용했다.

v3는 **44개 PASS, FAIL0/ERROR0/SKIP0**이다. 첫44개와 같은 case의 재실행이므로88개 성공으로 합산하지 않는다. 두 실행 모두 실제 업무/GKE API·계정·부하0이었고, 전후 실제 runner18·백업17/18/18의 내용/inode·worker0·Docker/socket/containerd inactive3을 보존했다. 소유 임시 source 정리도 PASS다. 이는 순수 AST/I/O-stub 검증이며 실제 부하 결과가 아니다.

## 실제 readiness와 bounded5 결과

실제 readiness는 `2026-10-25T15:33:28Z`(한국 시각26일00:33경)에 PASS했다. 새 관측 시각을 사용했으며 과거 activation/receipt 시각을 갱신하지 않았다. 현재 source·Pod/두 container identity·Argo842·고정 환경·queue/Hikari·public API·SQL freshness와 VM worker/source/백업을 다시 확인했다.

Collector snapshot3개는 계획 offset0/10/20초에 수집했고 모두 저장량2454029byte·accepted=sent=9519로 동일했다. 정수 counter/오류 조건·identity/file 안정·저장량4MiB 미만을 요구했다. 잠시 안정된 snapshot과 counter 일치로 SDK loss0·원자적 freeze·중단 후 최대 overshoot를 선언하지 않는다.

전용5계정으로 warmup60초와 measurement300초를 완료했다. 실제 lifecycle은 기존 VM에서 발생했고 중복 실행 latch/readiness180초·기존 중단 기준을 유지했다. run group은 `p7-bound5-20261025T153035Z`, stage는 `p7-bound5-20261025T153035Z-5vu`다. 한국 시각26일00:43경 stage 제어기가 종료했고,00:44경 실제 post-stop·00:45경 보존 검증을 마쳤다.

| 실제 판정 | 결과와 근거 |
| --- | --- |
| bounded5 측정·회복·요청/trace 정합 | PASS. [stage summary](stage-summary.json): 측정3583요청/300초=11.9433RPS, p95 19.8402ms, 측정 완료 lifecycle718건. 전체 요청4263건의429/5xx/transport 오류0. |
| 전체 enter 진단과 상세 표본 | enter855건 모두 서버 도착/완료855·pending0. 상세 trace는36개 선택/819개 비선택,312span/89364B·요청별 필수 역할/coverage PASS. 비선택819건의 상세 child timing은 UNKNOWN이며429 차단으로 표본을 줄인 것이 아니다. |
| cleanup·JWT·회복 | cleanup_verified855, pending cleanup0/uncertain0. 임시 JWT 제거·소유 제어기/pipe 종료 PASS. 계정5개 생성/삭제0은 기존 보존 정책대로다. |
| 종료 후 실제 VM→live→VM | [post-stop summary](post-stop-summary.json) PASS. 두 VM 조회 worker0·source18/백업17·18·18 내용/inode 보존·서비스 inactive3. 같은 Pod/두 container·Ready/restart0·OOM 없음·queue0·Hikari pending0/timeout 불변·public API200·두 Argo 앱 develop842 Synced/Healthy·SQL fresh를 직접 확인했다. |
| 새 sampled 합집합·0-offset snapshot·독립 receipt | [누적 보존 summary](cumulative-preservation-summary.json) PASS. 기존 실패269+정상 full843+현재 bounded36=1148개,9831span,2543393B 전체 검증·미보존0. CLI1회/exit0·삭제0이며 각 client ID와 payload/manifest/receipt SHA를 독립 대조했다. |
| 일반 C5 live retention/reclaim/unlink | 미구현·이번 범위 밖. `durable_ack=false`, `rollout_ready=false`, `atomic_source_snapshot=false`를 유지한다. |
| 100VU 이상 및 최신 profile 최대 용량 | #134 선행 근거 전 보류·capacity UNKNOWN. |

현재 stage trace 증분89364B와 Collector lifecycle 누적2543393B를 구분한다. 누적 accepted=sent=9831/refused·filtered·receiver_failed0이다. failed counter는 검증된 조건부 미존재(null)이며0으로 추론하지 않았다. counter 일치나 보존 성공으로 SDK loss0을 주장하지 않는다(SDK UNKNOWN).

summary 내부 진단 ring의 `diagnostic_events_dropped=1261`은 그대로 남겼다. 별도 전체 JSONL7569행을 독립 대조했으며 ring 값만으로 요청 증거 무손실을 선언하지 않는다. 제어기의 `remote_completion=UNKNOWN`/`worker_zero_confirmed=false`도 원판정을 유지하고, 이후 실제 VM worker0 조회를 별도 근거로 사용한다. 과거 numeric 오류는 이번에도 재현되지 않았고 원래 FAIL·원인 UNKNOWN을 바꾸지 않는다.

실패 시 증량·자동 재시도를 멈추고 최초 오류와 후속 cleanup/회복/보존 오류를 구분한다. post-stop 서비스 정상은 원래 stage FAIL을 바꾸지 않는다. 실패 bounded의 sampled trace도 버리지 않으며, client 소유 ID·실제 종료·cleanup 상태를 검토한 별도 실패 진단 보존 절차로 회수한다. 이를 PASS 선행 단계로 사용하지 않는다.

## 다음 절차와 검증 범위

1. [#134 VM fixture](../../../PHASE7_BOUNDED_CAPACITY_ENTRY.md)의 실제 Collector cap 동시성·최악 요청 경로·4MiB 경계·중단 후 in-flight/export drain·누적 저장 여유를 구현하고 검증한다. 현재는 설계만 완료했다.
2. 이 근거와 fresh 실제 조건이 통과하면100→200→300→500→750→1000을 단계별로 검토한다. 직전 결과에 따라1250/1500까지 가능하며 첫 문제에서 중단·원인 검사·복구·누적 보존을 수행한다.
3. 단일 Pod 한계와 확장 필요성 보고 뒤 원래7-04 분산 안전성/7-05 확장 비교를 이어간다. 안전 gate 전 replica/HPA는 변경하지 않는다. 일반 live C5는 별도 미완료로 유지한다.

[VM mock](mock-validation-summary.json)·[fresh preflight/readiness](preflight-summary.json)·stage·post-stop·누적 보존은 서로 다른 검증이다. 독립 검토 critical0이며 이번 저장소 변경은 문서/정제 근거만 포함한다. backend/frontend 전체 회귀·전체 CI를 새로 실행한 것으로 기록하지 않는다. 원시 stdout/stderr·JWT/토큰 CSV·응답·OTLP/JFR·개인 경로·자격 증명은 포함하지 않았다.

커밋 전 문서 링크1979개/실패0, staged Gitleaks·reachable history404개 commit 검사 PASS와 staged diff 공백 검사를 확인했다. 보조 패턴 검색의 실행 문서 일치는 기존 금지 용어 `setup_data` 설명이며 새 비밀값이 아니다. 전용 검사는 무유출 전체 보증을 대신하지 않는다.
