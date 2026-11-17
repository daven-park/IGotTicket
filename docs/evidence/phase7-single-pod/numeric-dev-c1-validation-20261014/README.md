# C1 숫자 로그·dev/JFR/JRE 후보 검증 (2026-10-14)

사용자 “다음 진행해줘”로 [C1](../../../PHASE7_NUMERIC_DEV_ROLLOUT_PLAN.md)을 수락했다.
Mac은 편집/Git/정적 검사/기존 VM 원격 제어만 수행했다. 실제 빌드·회귀·mock/fixture는
기존 `ticketing-k6-load` VM에서 수행했다. 이 근거는 VM 소유 JRE fixture이며 실제 dev 적용·용량 결과가 아니다.

| 단계 | 고정 소스·결과 |
| --- | --- |
| 최초 [VM 검증](source1-summary.json) | `45ad522` backend103 PASS·JAR/agent/script SHA·entrypoint 검사·OFF6/6/49 spans PASS. runner/CI196 기대값2곳 FAIL, ON100초 startup timeout·cleanup PermissionError |
| [소유 실패 fixture 정리](failed-fixture-cleanup.json) | 실행 시각·owner·private mode·단일 JFR 경로 대조 후 정확한 owned 임시 경로만 제거. 이전 FAIL 보존 |
| 수정 [VM 검증](source2-summary.json) | `67fe7a0` runner/CI200 fail/error/skip0·Helm lint PASS. backend 파일/JAR 동일성 확인 후 최초103 결과/JAR 재사용 |
| JRE numeric OFF | backend750m/768Mi·agent/Collector·요청6/6·49 spans·numeric0·회복 session 삭제·finally PASS |
| JRE numeric ON | 동일 제한·요청6/6·48 spans·GC tail1/heartbeat26/Redis window47/loop lag51·회복/정리 PASS |
| 연속 numeric source | Docker logs transport에서 같은 snapshot/follow/seq/clock 로직. baseline210→286, sample21, seq gap0·failure0·오류 요청 대조1. 실제 kubectl/GKE 검증은 후속 idle gate |
| 시각/원인 | UTC/monotonic bracket consistency2.0018ms. 절대 UTC 정확도나 전체 GC 수집 coverage 증명이 아니다. GC coverage·단독 원인 UNKNOWN |
| 실제 JRE repository | UID/GID0/0, mode0700, jdk.jfr module 확인, OOM false/restart0·고정 entrypoint. GKE UID/fsGroup 동작은 적용 후 별도 검증 |
| 종료 | container0/volume0, Docker/socket/containerd 원래 inactive 복구. 소유 raw OTLP/JFR/credential 임시 자료 제거, VM RUNNING 유지 |

JAR은 [backend 근거](backend-summary.json)의 `5fb23b47…`, entrypoint는 `85c3cbf5…`다.
[게시 후보](../../../../scripts/ci/phase7-publication-candidate.json)는 이 근거를 고정하며 활성 dev profile/values/tools lock을 덮어쓰지 않았다.
[최종 VM 검사](source3-summary.json)는 `41c7905` runner/CI201 fail/error/skip0·Helm lint·실제 local image의 publisher SHA/label/entrypoint 검사와 잘못된 profile/repository/options·mount 없음·기존 repository·symlink 거부7개를 통과했다.
backend103/JAR와 JRE fixture 결과는 파일 동일성 검사로 재사용했다. owned VM source3개·archive/JAR 경로0·local image tag 제거·worker0·JVM/Collector0·container0/volume0·원래 서비스 inactive를 확인했다. shared tool/Gradle/Docker build cache는 보존했다.

첫 ON 실패는 fixture가 service startupProbe 선언보다 짧은100초를 사용하고 root-owned private JFR
bind directory를 일반 사용자 TemporaryDirectory로 정리한 문제다. 전용 anonymous disk volume과
300초 fixture startup 기준으로 수정했다. 새 검증은 ON 전체145.449초/OFF114.770초지만 기동·작업·정리가
합쳐진 각1회 수치이므로 overhead·최대 용량·GC 병목 수치로 사용하지 않는다. 최초100초 실패 당시
startup 완료 상태/자원 표본은 부족해 기동 지연의 독점 원인은 UNKNOWN이다.
고부하 중단/회복 gate와 backend resource·replica·HPA·DB/Redis·trace20MiB gate는 변경하지 않았다.

고정 오류 주입은 소유 fixture Redis를3.5초 pause하여 JWT_REVOCATION/REDIS_TIMEOUT→503을 확인했다.
이 테스트의 의도된 ERROR는 고정 scheduler/type marker로 분류했다. observer 실패·계정/queue 청소 실패와 구분하며
실제1250VU의 단독 root cause 확정으로 쓰지 않는다. `NOSCRIPT`4는 fixture Redis script cache miss/fallback이고
timeout 요청의 응답 code와 동일한 오류 카운터가 아니다. 원시 stdout/stderr/stack·SQL/Redis 인자·JWT·JFR은 Git에 없다.

다음은 C2 게시/구현 PR 검토→C3 별도 values/runner 적용→C4 idle/5VU→C5 live trace retention gate→C6 단계별 용량 재검증이다.
이 C1에서는 push/PR·registry 인증/게시·GKE 쓰기·실제 계정/부하·확장을 수행하지 않았다.

최종 원격 검증 harness에서 cleanup loop의 변수 이름이 summary 이름을 바꿔 완료 JSON이 별도 파일명으로 저장됐다.
완료 source SHA·PASS·owned artifact0을 확인한 뒤 안전한 완료 JSON을 원래 summary 이름으로 반영했다.
검증 내용은 재실행/변경하지 않았으며 `summary_filename_corrected`로 이 기록 경로 보완을 표시했다.
