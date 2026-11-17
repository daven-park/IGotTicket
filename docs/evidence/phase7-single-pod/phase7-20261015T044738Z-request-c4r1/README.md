# #110 수정 후 C4R1 — request+numeric idle/기존 VM5VU

2026-10-15 사용자 “다음 진행해줘”가 [재검증 계획](../../../PHASE7_REQUEST_C4_RECHECK_PLAN.md)의 실제 범위를 수락했다.
run ID는 `phase7-20261015T044738Z-request-c4r1`이다. 새 실행 폴더를 사용해 이전 C4 FAIL/사후 회수 기록을 유지했다.
이번은0VU idle→PASS 시 기존VM5VU 한 번·bounded cleanup/회복·안전한 증거/종료 점검까지다.
idle milestone·시작 당시 기록과 아래 실제 종료 결과를 구분한다. 실제5VU는 JFR 물리 저장량 gate에서 중단됐고 원래 회복/최종 증거도FAIL이었다.

## 고정 조건·준비

[승인/source metadata](execution-metadata.json), [helper/추가 controller SHA](execution-preparation-summary.json),
[실제 Argo/Pod/artifact](live-readonly-summary.json), [VM18개 전체 SHA/worker0](vm-readonly-summary.json)를 고정했다.
controller source는ddc1a91, dev revision9bcc68c·backend/Collector Ready/restart0·Pod UID3e39790e…,
imagef894…·JAR5fb23b…·agentbbf83c…·backend1/HPA없음·750m/768Mi·기존 입장 정책을 유지했다.
[준비 점검](preflight-01-summary.json)은 queue0·healthUP/API200·Cloud SQL/Redis 정상과SQL 준비 freshness를 통과했다.
[정상 CA](controller-tls-summary.json)와 [VM clock 범위](vm-clock-summary.json)를 확인했고 scope/IAM/credential 복사는 없다.
기존 trace inode2049:664151/663,926bytes는 삭제/ACK 없이 유지했다. 새 trace reader의 시작 전 byte는
baseline skipped이며 새 run 회수 완료·durable ACK로 해석하지 않는다.

## 0VU idle 완료 — PASS

[idle 원래 summary](idle-summary.json), [제어 결과](idle-controller-summary.json), [실제 안전 JSONL](idle-events.jsonl),
[수치 분석](idle-analysis-summary.json)과 [검토 SHA](idle-evidence-review-summary.json)를 보존한다.

| 관측 | 결과 |
|---|---|
| 시간·환경 표본 | 실제121.900초,13개 sample |
| 신규 계정·queue lifecycle | 0 / 0 |
| request expected/arrival/completion/pending | 모두0; stderr0·queue peak0·실패0 |
| numeric | 619행; heartbeat124/Redis client245/loop246/GC pause2/cycle2 |
| numeric seq·clock consistency | baseline101896→102509, max약2.000255ms |
| backend CPU | 0.01739~0.04190core |
| cgroup memory | 614,690,816~618,053,632bytes |
| JFR repository | max15,961,429bytes <16MiB; 증가 추이를 유지해 다음 단계에서도 감시 |
| 종료 | request follow/thread·numeric follow/sampler·소유 port-forward close 확인 |

619행은 연결 준비 범위를 포함한다. baseline 이전/전체GC coverage·exclusive cause는UNKNOWN이다.
0VU는 queue enter를 만들지 않는 관측 단계다. 관측용 health/metrics 읽기 요청은 포함한다.

## VM5VU 시작 당시 상태

idle PASS 뒤 새 전용 계정5개로 `--remote-generator --target-vus 5` 한 번을 진행했다.
warmup60초/측정300초·회복300초·hard deadline660초와 기존 중단/coverage/저장량 gate를 유지한다.
이 시작 기록 시점의 요청 수/RPS/오류/회복·최종 evidence 결과는 미확정이며 증량·자동 재시도는 없다.
새 실행의 실제5VU 결과를 원래 C4 FAIL의 덮어쓰기나 capacity 보증으로 사용하지 않는다.
#108 live retention gate와 기존1250VU exclusive cause UNKNOWN은 유지한다.

## VM5VU 실제 종료 — 관측 중단 / 원래 회복 FAIL

[원래5-summary](5-summary.json), [strict diagnostics JSONL](5-diagnostics.jsonl), [manifest](5-manifest.json),
[stage baseline](5-baseline.json), [계정/종료 ledger](session.json), [controller 종료](five-vu-controller-summary.json),
[독립 component 분석](run-completion-analysis-summary.json)을 보존한다. 마지막 분석은 원래 FAIL을 변경하지 않는다.

| 항목 | 실제 결과 |
|---|---|
| 중단 요청 | 실행273.498초, `observation_failed` |
| 측정 구간 | 예정300초 중213.875초; warmup60초 별도 |
| HTTP | 전체3,180건 / 측정2,523건; 429·5xx·전송 오류0 |
| **부분** 측정 성능 | 11.7966req/s, API p95 33.0946ms; 전체300초 성공 수치가 아님 |
| lifecycle | 측정 완료506회, 전체634회; 종료 정리 후 입장639건 삭제 확인 |
| request 수집 | known enter nonce639개와 BEGIN/END639/639·server201·중복0, 집합 일치 |
| trace | 639nonce/5,522span, coverage/required roles true·orphan/partial/remaining0·SDK loss UNKNOWN |
| numeric | 1,689행, producer 실패1회. 준비 baseline102849와 실제 stage102969를 분리, 마지막 보존 seq104641 |
| 종료 정리 | cleanup5시도/5성공·소진0, pending/uncertain0 |
| 원래 회복·최종 증거 | 중단+300초인573.501초에 회복FAIL, 최종 evidenceFAIL, controller exit1 |

numeric1,689행은 heartbeat282/Redis client795/loop562/GC pause25/cycle25다.
준비·실제 stage의 baseline 사이 구간과 마지막 보존 seq104641 이후 coverage는UNKNOWN이다.
최초 실패 seq104649 앞의7개 seq(104642~104648)는 원래 JSONL에 보존되지 않아 별도 gap으로 남긴다. producer 손실량으로 단정하지 않는다.
최종 실패 wrapper의 `request_evidence={}`와 별도로 원래 strict JSONL의 client nonce/서버 row 집합을 대조해
639건의 request component coverage를 확인했다. 전체 단계/회복의FAIL과 요청별 수집 결과를 구분한다.
`stop_cause_corroboration.server_cause=UNKNOWN`은 HTTP503 trigger가 없는 경로의 별도 서버 corroboration 값이다.
직접 numeric 실패 원인은 아래 producer/코드 근거로 확인했다.

## 직접 원인 확정·수치·출처

[producer 실패 heartbeat 사후 strict 회수](jfr-producer-failure-diagnosis.json)와
[원인 연결](jfr-root-cause-summary.json)을 원래JSONL/FAIL과 별도 보존했다. 원시 로그는 RAM에서만 읽었다.

1. 마지막 정상 heartbeat seq104641은 `repository_bytes=16,771,507`, `failure=NONE`이었다.
2. 최초 실패 heartbeat seq104649는 **16,799,855bytes >16,777,216bytes(16MiB)**,
   **22,639bytes 초과**, `failure=REPOSITORY`였다. schema/숫자 검증 후 실패 enum이 일치하는 원래 row만 보존했다.
   실패 heartbeat를 정상 row로 변환하거나 원래 증거 gate를 통과시키지 않았다.
3. 같은 이미지 소스의 `Phase7GcStream.repositoryBytes()`는16MiB 초과 시 `buffer.fail(REPOSITORY); close()`를 수행한다.
   reader가 `numeric_producer_repository`를 감지하고 numeric observer가 `observation_failed`를 요청했다.
   따라서 관측 도구의 물리 저장량 한도 도달이 직접 중단 원인이다. Pod 처리 한계·GC에 의한 HTTP 지연의 증거로 사용하지 않는다.
4. [측정 중 파일 metadata](jfr-repository-metadata-during-stage.json)는 기존 chunk12,601,617bytes와
   갱신 중 chunk4,024,585bytes(합16,626,202)를 확인했다. 파일 내용은 읽지 않았다.
   [실패 후 metadata](jfr-repository-metadata-after-failure.json)는JFR close 이후 파일0개/0bytes였다.
   agent가 repository 파일을 삭제/초기화하지 않았다. producer의첫 실패 enum은 계속REPOSITORY였다.

producer heartbeat는 JVM 시계, 수신/stop은 controller/VM의 시계다. numeric clock consistency는 JVM 내부
wall/monotonic 정합성이고 host 간 정밀 offset을 뜻하지 않는다. 출처별 시각·seq를 유지하며 단독 감지 지연을 과도하게 확정하지 않는다.
GC **관측** 스트림 close와 JVM GC 자체를 구분한다. 이후 GC 관측은 불가하며 producer failure는 sticky다.
파일0bytes·앱UP를 관측 복구로 사용하지 않는다. 전체 producer/reader 실패 뒤 native numeric coverage도UNKNOWN이다.

소스는 maxAge60초/maxSize8MiB를 지정하지만 실제16MiB 물리 한도를 유지하지 못했다.
[RecordingStream API](https://docs.oracle.com/en/java/javase/21/docs/api/jdk.jfr/jdk/jfr/consumer/RecordingStream.html#setMaxSize(long))의
chunk 보관 제어와 [Java21 옵션](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html#advanced-runtime-options-for-java)의
기본 maxchunksize12MB를 대조했다. **실제 JVM 유효 chunk 설정/보관·해제 조건의 단독 메커니즘은 아직UNKNOWN**이며
동일 JDK의 VM 재현 대상으로 남긴다. 현재 dev에 새 recording/강제 rotation/dump·Pod 재시작은 하지 않았다.

## 종료 후 상태·정리·회복의 구분

[종료 후 앱/SQL/Redis 점검](post-preflight-summary.json)은 healthUP·frontend/concert200·waiting/active0,
Hikari pending/timeouts0·SQL connections8(앱6/관리2), SQL CPU약9.1%를 확인했다.
load 종료 이후 SQL 원시 표본도 확인했다. 이는 **원래 회복 deadline 이후 별도 점검**이며 원래FAIL을 바꾸지 않는다.
[같은 Pod/Argo/artifact](post-live-readonly-summary.json)는 UID/이미지/JAR/agent·Ready/restart0/OOM0,
두 앱9bcc68c Synced/Healthy를 확인했다. 원래 trace inode는 유지됐고 현재2,096,082bytes다.
초기663,926bytes와 새 reader가 읽은1,432,156bytes를 분리했다. trace 삭제/ACK/reclaim·추가 저장소 생성은 없다.

[실제 VM](post-vm-readonly-summary.json), [source/backup/cache/worker 최종 점검](vm-final-state-summary.json)은
18개 source SHA·target inode·기존17개 private backup/0600 report·선행 backup과 shared Collector SHA 유지,
worker0·Docker/socket/containerd inactive·VM RUNNING을 확인했다.
[소유 프로세스/JWT 정리](owned-process-and-jwt-cleanup-summary.json)는 follow/port-forward0·임시JWT 디렉터리0을 확인했다.
계정5개는 run 종료 후 최소7일 보존하며 자동 삭제하지 않는다. JWT 파일 삭제와 서버 token 폐기는 구분한다.
[최종 안전 evidence 검토/SHA](completion-evidence-review-summary.json)는 원래 실패/안전한 사후 진단을 함께 보존한다.

## 다음 제안·범위

이 문제는 [bug #112](https://github.com/daven-park/virtual_room_test/issues/112)에 등록했다.
다음은 [JFR 물리 repository 보완 계획](../../../PHASE7_JFR_REPOSITORY_REMEDIATION_PLAN.md)의 설명·수락 후
기존 VM에서 동일 JDK/실제 filesystem의 chunk 경계·보관/해제 재현→고정 예산 내 수정/회귀·실패 진단 보완이다.
새 이미지 게시/values·Pod 적용/부하 재실행은 별도다. #108 보존 gate 전 Pod 교체/고부하·확장은 진행하지 않는다.
이전 C4 FAIL·이번 C4R1 FAIL·기존1250VU exclusive cause UNKNOWN과 새 profile capacity UNKNOWN은 유지한다.
