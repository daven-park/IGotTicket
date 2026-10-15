# #110 수정 후 C4 재검증 계획 — idle → 기존 VM5VU

> 2026-10-15 후속 점검·검토용 계획이다. 사용자가 요청한 계획 설명 → 수락 → 실행 순서를 따른다.
> 계획 작성 시에는 읽기 점검/실행 조건만 기록했다. 후속 사용자 수락·실행 종료 결과는 마지막 절을 따른다.

## 목적과 확인한 현재 사실

request snapshot 범위 단절을 고친 continuous follow가 실제 반복 lifecycle에서도 요청별 BEGIN/END를
유지하는지 확인한다. 새 request 연결·numeric/trace/GC·Redis 관측의 신선도와 오류 기록·정리/회복을 함께 검증한다.
[병합/실제 사전 점검](evidence/phase7-single-pod/request-c4-recheck-readiness-20261015/README.md)을 기준으로 한다.
#111은 develop `9bcc68c`에 병합됐고 검사7개 PASS, #110은 해결 범위/VM18개 일치를 확인한 뒤 CLOSED다.
두 Argo 앱9bcc68c Synced/Healthy, 같은 Pod UID3e39790e…/imagef894…·JAR/agent·Ready/restart0,
VM worker0/18개 source 일치를 확인했다. runtime은 테스트한22d64dd와 동일하며 문서만의 추가 commit과 구분한다.
원래 C4 부하/회복 FAIL과 사후 Cloud Logging 회수, 기존1250VU exclusive cause UNKNOWN은 유지한다.

## 고정 조건·바꾸는 변수

이전 C4와 같은 backend1/HPA없음·750m/768Mi, Cloud SQL PostgreSQL16/db-f1-micro,
Redis BASIC1GiB·입장정책·이미지/JAR/agent·dev/request/numeric/tracing ON을 유지한다.
바뀐 변수는 #110 request 수집 경로다. 기존 snapshot 반복에서 첫 요청 전 identity-fenced follow로 바뀌었다.
판정·자원 예산은 [request source/실패 진단 계약](../scripts/load/PHASE7_RUNNER.md#request-event-continuous-follow--110-2026-10-15)을 따른다.
새 연결 이전 범위는 UNKNOWN이며 EOF/누락을 자동 reconnect/fallback·grace 완화로 숨기지 않는다.

```text
fresh preflight/18개 source → 0VU idle120초(request+numeric 연결 포함)
→ idle PASS → 새 전용 계정5개 → 기존VM5VU: warmup60초/측정300초
→ 최대300초 정리·회복 → 증거/worker0/임시 정리 확인
```

5VU는 동시 사용자5명의 closed-loop lifecycle이며 RPS를 고정하지 않는다.
`enter → WAITING/READY snapshot → exit → snapshot404`를 반복하고 WAITING poll2초·기존max wait120초를 유지한다.
이전 부분 측정806건/68.468초=11.772req/s는 참고치다. 이번 RPS·완료 lifecycle/s·HTTP status와 window p95를 별도 기록한다.
5VU PASS는1000/1500VU capacity·down 임계치·Pod 확장 근거가 아니다.

## 수락 후 실행 순서와 완료 기준

1. **새 실행 준비**: 새 run ID/빈 결과 디렉터리/이번 approval reference를 만든다. 이전 run/원시 summary를 덮어쓰지 않는다.
   최신 develop/Argo·Pod UID/container/image/start/restart·자원/Cloud SQL/Redis·queue0/healthUP/API200,
   controller/VM의 실제 SOURCES18개 전체 SHA·worker0·VM 시간·정상CA를 실행 직전 재검증한다.
   필수 관측이나 고정 조건이 달라지면 계정 생성 전에 멈추고 차이를 기록한다.
2. **idle120초, 계정0/queue enter0**: 기존 numeric/trace·CPU/memory/GC/JFR/Redis/SQL 관측에 새 request follow도 연결한다.
   실험 helper는 현재 RequestEvents/observed_call·safe diagnostic을 사용하고 source 수는 실제 목록에서 대조한다.
   request expected/arrival/completion/pending0, EOF/권한/schema/overflow/identity 실패0,
   numeric sequence/clock/heartbeat·관측 freshness·기존 저장량/Collector gate를 확인한다.
   실패/초기화 예외도 최초 UTC·phase·고정 code/class/location·actual/limit을 남기고 소유 follow/sampler/port-forward를 finally로 닫는다.
   120초 실제 관측 및 필수 수치/interval이 충족되어야 PASS다. native 표본 부재를0ms로 채우지 않는다.
3. **idle gate 통과 시 계정5개 준비**: 기존 controller의 signup/login 예외를 사용한다.
   Mac은 편집/Git/원격제어·현재 GKE/SQL/Redis 읽기 관측과 기존 단계 전 인증 제어에 한정하고 측정 부하는 VM이다.
   credential/JWT는 RAM/소유 private temporary CSV0600만 사용한다. 계정은 [정책](PHASE6_TEST_DATA_POLICY.md)에 따라7일 보존한다.
   부분 인증 실패·생성 수·준비 단계·임시 정리를 기록하고 다른 계정/세션을 재사용하지 않는다.
4. **VM5VU 한 번**: 현재 session의 `--remote-generator --target-vus 5` 및
   `--tracing-enabled --request-diagnostics-enabled --redis-stats-enabled --numeric-enabled`를 함께 사용한다.
   부하 전 request follow 연결/fence·snapshot overlap과 numeric/trace 초기화를 끝내고 hello18개 SHA 일치 뒤 JWT를 전송한다.
   VM이 실제 HTTP 반복을 실행한다. 새 source/부하 패턴·SSE/예매 변경이나 자동 다음 VU는 없다.
5. **실패 중단·finally 정리·회복**: 60초 window 오류율>1% 또는 API p95>2000ms,
   401·Pod 교체/restart/OOM·정합성/정리 실패·발생기 포화·필수 관측 실패를 기존 코드 기준으로 중단한다.
   request40초 coverage/final 미완료·EOF/overflow, numeric heartbeat/sequence/clock/budget,
   Collector loss·JFR16MiB/trace20MiB 위험 gate를 완화하지 않는다.
   pending/uncertain에 bounded cleanup을 수행하고 snapshot404/잔여0·Ready/health/지표와
   load 종료 이후 Cloud SQL 표본을 회복300초/stage hard deadline660초 안에 확인한다.
   fast15초·SQL240초와 준비180초 freshness를 구분한다. 최초 stop·최종 evidence·cleanup·recovery 결과를 독립 보존한다.
6. **증거·종료 검토**: manifest/baseline·summary/session/JSONL에 source SHA·request BEGIN/END/known nonce·trace/numeric를 남긴다.
   오류가 있으면 발생 window/원인 확정/UNKNOWN·actual/limit·회복/사후 health 시각을 구분한다.
   원시 JWT/CSV/setup_data/argv/stderr/OTLP/JFR는 Git에 저장하지 않는다. source/archive/백업·worker0·임시JWT/소유 프로세스 종료도 확인한다.
   보안·문서 링크 검사와 작은 task commit으로 기록하고 실패 후 자동 재시도·증량하지 않는다.

## 기존 trace 보존과 다음 gate

이번 점검에서 기존 trace prefix663,926bytes/inode를 그대로 확인했다. IncrementalTraces의 시작 cursor는
기존 byte를 baseline으로 건너뛰므로 그 값을 새 run의 회수 완료·durable ACK로 해석하지 않는다.
기존 파일/과거 근거를 지우지 않으며 새 nonce/offset과 numeric baseline 이전 범위를 분리한다.
#108의 live Collector retention/동시 reclaim·Pod 교체 전 자료 보존은 별도 C5 gate다.
그 실제 근거 전에는100~1500VU나 replica/HPA 확장으로 넘어가지 않는다.

수락할 범위는 **fresh preflight → request+numeric idle120초 → PASS 시 기존 인증 제어로5개 계정 준비 →
기존VM5VU 한 번 → 안전한 증거·bounded cleanup/회복·worker0/임시 정리·기록**이다.
비용 금액 상한은 다시 묻지 않는다. 기존 VM RUNNING을 유지하며 scope/IAM/credentials 복사를 변경하지 않는다.
IaC apply·증설·DB/Redis reset·새 image/values·redis-fault 재생성·main production 변경·새 PR/push는 포함하지 않는다.
문서만의 독립 PR을 만들지 않고 다음 실제 구현/검증 PR 범위와 함께 처리한다.

## 2026-10-15 후속 수락·실행 시작

사용자 “다음 진행해줘”로 위 실행 범위를 수락했다. [C4R1 fresh preflight·idle121.9초 PASS·기존VM5VU 후속 근거](evidence/phase7-single-pod/phase7-20261015T044738Z-request-c4r1/README.md)를 따른다.
이 시작 기록 시점의5VU 부하/회복 최종 결과는 미확정이며 다음 단계 자동 실행은 없다.

## 2026-10-15 C4R1 종료 — idle PASS / VM5VU 관측 중단

[원래 FAIL·직접 원인·별도 종료 후 상태](evidence/phase7-single-pod/phase7-20261015T044738Z-request-c4r1/README.md)를 보존했다.
새 request 수집639/639·trace639nonce coverage를 확인했으나 JFR 물리16MiB 한도 초과로 numeric producer가 실패해 전체 부하/회복은FAIL이었다.
다음은 [#112 JFR 보완 제안](PHASE7_JFR_REPOSITORY_REMEDIATION_PLAN.md)의 수락이며 새 실행/배포·확장은 하지 않는다.
