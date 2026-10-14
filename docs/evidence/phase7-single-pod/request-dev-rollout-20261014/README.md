# 새 진단 image 실제 dev 반영·runner·idle — 2026-10-14

사용자 후속 진행 지시로 [values PR #103](https://github.com/daven-park/virtual_room_test/pull/103)의 exact head·검사7개와
기존 dev Ready/기존 image를 확인하고 Draft 해제·merge했다. develop merge revision은 `53fe06a33e4df7c69bf9f6d0ed4de32cd32cfa6c`다.
replica/HPA·자원·DB/Redis·입장 정책·production·IaC/IAM/scope는 변경하지 않았다.

## 반영과 복구 기준

[병합 근거](pr-merged-summary.json), [병합 전 상태](premerge-live-summary.json), [실제 새 image/JAR/agent·UID](post-rollout-artifact-summary.json)를 따른다.
새 image digest84c094ea…·JAR6c6ceb4c…·agentbbf83c15…를 실제 컨테이너와 대조했다. backend/Collector Ready·restart0이고 UID가 교체됐다.
[시작 경고](startup-diagnostic-summary.json)의 connection refused/startup timeout을 보존한다. Pod 생성01:53:17Z→Ready01:55:29Z,
container 시작01:53:26Z→Ready까지123초다. 공개 API의 전체 비가용 시간을 측정한 것은 아니며 원인/CPU 영향은 미확정이다.
후속 Argo 두 앱은 merge revision에서 Synced/Healthy, readiness UP와 공개 frontend/공연API200을 확인했다.
현재 ON profile 복구는 [기존 두 선언·revision](../diagnostic-values-preparation-20261014/rollback-summary.json)을 따른다. 실제 rollback은 미실행이다.

## VM runner source 반영

worker0와 이전9개 source SHA를 대조하고 소유 source만 별도 백업했다. 검증된 merge revision의12개 source와 archive SHA를
대조하여 기존 실제 runner에 반영했다. 설치 실패 시 이전9개를 복원하고 새3개를 제거하는 복구 경로를 준비했다.
[반영·backup SHA·hello gate](runner-install-summary.json)는12개 전체 일치·import/hello 계약·worker0·소유 archive 제거를 확인한다.
이 hello 점검은 실제 worker/계정 전달을 실행하지 않았다. 실제 remote handshake는 아래5VU 단계에서 다시 확인한다.
backup 위치는 VM의 `phase7-runner-backup-<이번 rollout 시각>` 소유 디렉터리다. 사용자 파일/계정 자료는 복사·삭제하지 않았다.

## 최초 idle 미완료와 진단

[최초 idle](initial-idle-summary.json)은 앱·Argo·image·queue empty·Cloud SQL240초 freshness를 통과했지만 trace 파일이 없어 stat/dd 미검증으로 passed=false였다.
agent의 parentbased_always_off 설정에서는 기존 일반 health/조회가 sampled trace를 만들지 않는다. 설정/guard를 완화하지 않았다.
[읽기 전용 공연GET1건](sampled-readonly-probe-summary.json)에 sampled traceparent를 전달하니 HTTP200·accepted/sent7span·trace.jsonl2027bytes를 확인했고
stat/dd·Pod UID 일치를 통과했다. 계정 생성/queue 변경은0이다. 이는 파일의 첫 수집과 읽기 확인이며 queue lifecycle/필수 역할 coverage 검증은 아니다.
[재점검 idle](idle-summary.json)과 [환경 수치](idle-environment.json)는 통과했다. Cloud SQL 표본은 독립240초 정책으로 판정하며15초 gate는 실제false로 보존한다.
Redis INFO interval 오류 증가0과 Collector refused/failed/filter0을 확인했다. INFO lifetime ERR/WRONGPASS/NOSCRIPT 누계는 새 오류/현재 원인으로 해석하지 않는다.
raw metrics/로그/trace·command stderr·credentials는 저장하지 않는다. SDK loss는UNKNOWN, queue trace coverage는 미검증이다.
[VM 시계 점검](vm-clock-summary.json)도 허용 구간을 통과했다.

## 다음5VU 도구 검증 조건

사용자의 후속 진행을 직전 설명의 적용→runner/idle→5VU 순서 수락으로 해석해 [고정 manifest](five-vu-manifest.json)를 준비했다.
manifest 준비 시점에는 계정/부하가 미실행이었다. 후속 [실제5VU·회복·회수 결과](../phase7-20261014T020200Z-newdiag-probe/README.md)를 완료했다. 기존VM·새 전용5계정·5VU 한 단계만 수행하고 자동 증량하지 않는다.
warmup60초·측정300초·정리/회복 최대300초, 기존 오류/지연·관측·OOM/restart·정합성·20MiB 저장 gate를 유지한다.
최초 stop code/nonce·후속 corroboration·점진 trace·cleanup actual/limit·회복·worker/JWT 제거를 기록한다. 오류가 없으면 FAILURE는 미관측으로 남긴다.
새 계정은 최소7일 보존하며 과거 계정 삭제·Redis fault/전체 reset·고부하·확장은 수행하지 않는다.
고부하 재진입 전 GC/Lettuce 직접 관측·저장 공간 운영 공백과 과거 #96/1,250 FAIL·UNKNOWN을 보존한다.

## 후속 완료

[실제5VU tool gate](../phase7-20261014T020200Z-newdiag-probe/README.md)를 통과했다. 고부하·증량·확장은 수행하지 않았고 기존 FAIL/UNKNOWN을 보존한다.
