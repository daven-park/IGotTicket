# 새 진단 image·VM5VU 도구 gate — 2026-10-14

run ID `phase7-20261014T020200Z-newdiag-probe-5vu`, develop `53fe06a`, 새 image digest84c094ea…에서 실행했다.
[실제 적용·runner/idle·초기 파일 진단](../request-dev-rollout-20261014/README.md)을 선행 gate로 확인했다.
사용자의 후속 진행을 앞서 설명한5VU 순서 수락으로 해석했고 기존VM·새 전용5계정·한 단계만 실행했다.
단일 Pod·750m/768Mi·Cloud SQL db-f1-micro·Redis BASIC1GiB·입장5/s·READY최대50 조건과 기존 중단/정리/회복 기준을 유지했다.
replica/HPA·IaC/IAM/scope·production·전체 reset/fault를 변경하지 않았다. Mac은 원격 제어/인증과 기존 읽기 관측 예외, 실제 부하는VM이다.

## 결과

| 항목 | 실제 결과 |
| --- | --- |
| warmup / 측정 | 60초 / 300초 |
| 측정 요청 / 완료 lifecycle | 3,559건 / 714건 |
| API p95 / 요청률 | 25.254ms / 11.863req/s |
| 전체 entered / cleanup_verified | 846 / 846 |
| 전체 완료 lifecycle | 845; 종료 시 진행 중 세션도 finally 정리 |
| 429 / 5xx / transport·관측 실패 / OOM·restart | 모두0 |
| 부하·회복·근거 회수 | PASS / PASS / PASS |
| 입장 client↔server BEGIN/END↔trace | 846개 전체 대조, pending0 |
| span / accepted·sent delta | 7,283 / 7,283·7,283 |
| coverage / 필수 역할 | complete / HTTP·DB acquire/query·Redis 모두 확인 |
| orphan / 미회수 / partial tail / duplicate | 모두0 |
| 점진 읽기 / 가장 긴 점진 poll / final | 74회 / 2.7479초(4초 budget) / 0.493초(15초 budget) |
| 읽기 bytes / 최종 Collector 저장량 | 1,902,367bytes / 1,864KiB;20MiB 위험 gate 유지 |

[완료 summary](five-vu-completion-summary.json), [전체 단계 summary](5-summary.json), [모든 안전한 진단 이벤트](5-diagnostics.jsonl),
[실행 manifest](5-manifest.json), [직전 baseline](5-baseline.json), [계정/source 장부](session.json)를 따른다.
실제 remote handshake12개 SHA 일치와 bounded cleanup의 마지막1개 계정 exit/snapshot 삭제 확인을 기록했다.
이번 정상 실행은 장애 시 재시도 개선 효과나 FAILURE code/stop nonce의 live 재현 검증이 아니다. 오류/stop은 미관측이며 SDK loss는UNKNOWN이다.

## 종료 후 회복·정리

Cloud SQL의 실제 종료 후 표본을 기다려 회복했다. 마지막 actual/limit과 post_load_db_sample은 완료 summary에 보존한다.
Redis session residual·waiting/active0, CPU·memory·Hikari pending/timeouts·DB app/management connections를 대조했다.
[종료 후 dev](post-run-live-summary.json)는 Argo 두 앱 Synced/Healthy·UID 유지·backend/Collector Ready/restart0·frontend/공연API200이다.
[worker/JWT/VM 정리](post-run-cleanup-summary.json)는 worker0·Docker/socket/containerd inactive·private JWT directory0을 확인한다.
임시 JWT 파일 제거는 계정 삭제/토큰 서버 무효화를 뜻하지 않는다. run 계정5개는 최소7일 보존하고 종료 시점을 보수적 기준으로 삼아
**2026-10-21 02:14:43 UTC 이후** 별도 승인된 run별 정리를 검토한다. 과거 계정은 삭제하지 않았다.
사용자 VM RUNNING과 이전9개 runner source backup을 유지했다. [제어기 종료](five-vu-controller-summary.json)는 exit0·raw stderr0·자동 증량없음을 기록한다.

## 보안·한계·다음 단계

[필드·파일 SHA 검토](evidence-review-summary.json) 후 JWT/금지 key·SECURITY.md 검사를 적용한다.
토큰 CSV·setup_data·raw backend 로그/OTLP·SQL/Redis key·stdout/stderr·credentials는 Git에 넣지 않았다.
이 결과는 새 image와 진단/회수/정리/회복 도구의5VU 검증이다. 기존profile1000VU 성과를 새profile로 이월하거나 최대 capacity/1250VU 원인 해결로 표현하지 않는다.
다음은 고부하 전 GC pause/Lettuce client 지연 직접 관측·Collector 저장/보관 공백 검토, 조건 고정과 별도 한 단계 실험 준비다.
현재 점진 읽기는 Collector 파일을 비우지 않는다. 기존1250VU FAIL·#96 UNKNOWN·20MiB gate와 분산 안전성 전 증량 금지를 유지한다.
