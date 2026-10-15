# #110 수정 후 C4R1 — request+numeric idle/기존 VM5VU

2026-10-15 사용자 “다음 진행해줘”가 [재검증 계획](../../../PHASE7_REQUEST_C4_RECHECK_PLAN.md)의 실제 범위를 수락했다.
run ID는 `phase7-20261015T044738Z-request-c4r1`이다. 새 실행 폴더를 사용해 이전 C4 FAIL/사후 회수 기록을 유지했다.
이번은0VU idle→PASS 시 기존VM5VU 한 번·bounded cleanup/회복·안전한 증거/종료 점검까지다.
다음은 idle 완료 시점의 milestone이며5VU 최종 결과는 아직 미확정이다. 종료 기록은 후속 절을 따른다.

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
