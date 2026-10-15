# C4 실행 계획: idle → 기존 VM5VU 도구 gate

> 후속 현재 순서: 원래 C4 FAIL/#110 수정·#111 병합 뒤 [별도 재검증 계획](PHASE7_REQUEST_C4_RECHECK_PLAN.md)을 준비했다. 아래17개 source/실행 조건은 당시 근거다.

> 2026-10-15 사용자 “다음 진행해줘”에 따라 현재 상태·실제 코드와 대조한 검토용 계획이다.
> 사용자가 요청한 계획 설명 → 수락 → 실행 순서를 따른다. 계획 작성 당시에는 읽기 점검·문서/로컬 commit만 수행했다. 후속 수락·실행 결과는 마지막 절을 따른다.

## 목적·현재 사실

follow deadline 수정 이후 numeric/GC·Redis client/event-loop·request trace가 기존 지속 lifecycle과
같이 유지되는지 확인한다. idle은 새 관측 자체의 비용과 신선도,5VU는 실제 요청별 연결·중단·정리를
확인하는 도구 gate다.5VU PASS를1000/1500VU capacity·down 임계치·Pod 확장 근거로 사용하지 않는다.

[이번 읽기·TLS 실패/확인·기록 한계](evidence/phase7-single-pod/numeric-c4-plan-readiness-20261015/README.md)와
[선행 C3-B227개/실제17개 runner·hello·backup](evidence/phase7-single-pod/numeric-c3b-fix-validation-20261015/README.md)을 따른다.
#109는develop7b219dd에 병합됐고#107은 해결 PR을 연결해Closed로 확인했다. #108은Open이다.
두 Argo 앱7b219dd Synced/Healthy, 같은Pod UID3e39790e…/imagef894…·Ready/restart0,
VM17개 SHA 일치·worker0를 확인했다. 인증서 CA가 없는 기본 Python3.9 경로의 사전 점검은FAIL이었고,
기존 정상CA의Python3.14를 명시한 재점검만 통과했다. TLS 검증을 끄거나 시스템 설정을 바꾸지 않았다.

## 고정 조건·작은 예시

backend1/HPA없음·750m/768Mi, Cloud SQL db-f1-micro·Redis BASIC1GiB, 입장 정책과
이미지/JAR/agent/entrypoint·Spring dev/numeric/request/tracing ON을 보존한다. 현재 실제 값은 위 근거에 둔다.
실행 직전 revision·UID/start/restart·image/17개 source SHA·worker0를 다시 고정한다.
원래1250VU exclusive cause·old Pod trace 미회수 FAIL/추가 손실량UNKNOWN은 유지한다.

```json
{
  "vus": 5,
  "revision": "7b219dde4dd28b87b3e25a3a69248b4a1d9263dc",
  "backend_replicas": 1,
  "hpa_enabled": false,
  "cost_policy": "user-managed-no-agent-ceiling",
  "max_runtime_seconds": 660,
  "approval_reference": null
}
```

이 예시는 실행 manifest가 아니다. 수락 전approval/run ID/account pool을 만들어 실행하지 않는다.
비용 금액 상한은 다시 묻지 않는다. 최신 revision/조건이 달라지면 차이를 검토하고 과거 값을 복제하지 않는다.

## 실행 위치와 준비

- 반복 lifecycle·회귀/mock/빌드는 기존`ticketing-k6-load` VM에서 수행한다. VM은RUNNING 유지한다.
- 현재 bridge는 GKE/SQL/Redis 읽기 관측을 Mac에서 수행한다. Cloud credentials/VM scope·IAM은 바꾸지 않는다.
- [현재 runner의 인증 준비 예외](../scripts/load/PHASE7_RUNNER.md#기존-vm-부하-발생과-로컬-관측-분리)는
  controller의 단계 전5개 signup/login이다. 측정 부하는 VM이다. 이번 실행 수락 범위에 이 기존 예외도 명시한다.
  인증 준비까지 VM으로 옮기는 변경은 아직 구현되지 않았으며 이번 계획의 완료 사실로 표시하지 않는다.
- controller/read-only helper는 검증한`/opt/homebrew/bin/python3`를 명시한다. 매번 Python 경로/version·CA 존재와
  인증서 검증을 확인한다. PATH/CA 전역 변경·TLS 우회·credential을 새 경로에 복사하는 방법은 사용하지 않는다.
- idle 실행 제어는 repo 밖 owned private helper로 구성하고 기존 source/observer를 사용한다.
  단계·UTC·지표별 수집 시각·최초 failure class/code/errno·source 위치·finally 종료를 allowlist로 남긴다.
  probe 시도별새 파일을 만들고 원래FAIL/summary를 덮어쓰지 않는다. 새 runtime 코드가 필요하면 먼저VM 회귀 후 적용한다.

## 수락 후 순서·파일·완료 기준

1. **fresh preflight**: [환경 준비기](../scripts/load/prepare-phase7-environment.py)로 실제 Argo/UID/artifact/자원·queue0·
   Cloud SQL/Redis·UP/API200·worker0·17개 hash를 재대조한다. JFR repository 물리 사용량·producer heartbeat와
   [숫자 관측](../scripts/load/PHASE7_NUMERIC_RETENTION.md)/[trace](PHASE7_SERVER_TRACING.md) 준비 조건도 확인한다.
   이전 trace inventory0을 새 실행의 회수 완료/ACK로 간주하지 않는다. UID/hash·필수 관측이 다르면 계정을 만들기 전에 중단한다.
2. **idle120초**:0VU·신규 계정0·queue enter0으로 numeric sequence/clock/heartbeat·GC observed events·native latency/loop,
   CPU/throttling·memory·Collector loss/저장량·JFR usage·SQL sample 시각을 비교한다.
   numeric독립 sampler와 기존 observer 예산을 유지한다. error/지표 누락·EOF·producer failure가 생기면 중단/종료하고
   해당 window·고정 code/class/location·actual/limit을 보존한다. 소유 follow/port-forward/sampler를 finally로 닫는다.
3. **idle gate 검토**: 필요한 지표와 interval을 실제 수집했는지 확인한다. native 명령 표본이 없으면0ms로 채우지 않는다.
   numeric baseline 이전 coverage·전체GC coverage/단독 원인은UNKNOWN이다. 부족한 관측은 원인을 확인한 뒤 멈춘다.
4. **5개 신규 전용 계정 준비**: 별도run ID·무작위 credential·JWT를 RAM/소유 private temporary CSV0600으로만 관리한다.
   run 계정7일 보존·임시JWT 삭제/서버폐기 구분은 [테스트 데이터 정책](PHASE6_TEST_DATA_POLICY.md)을 유지한다.
   기존 계정/세션을 무단 재사용·일괄 삭제하지 않는다. 부분signup/login 실패도 준비 phase/생성 수/정리 상태를 기록한다.
5. **VM5VU 한 번**: [session](../scripts/load/run-phase7-session.py)의`--remote-generator --target-vus 5`와
   `--tracing-enabled --request-diagnostics-enabled --redis-stats-enabled --numeric-enabled`를 함께 사용한다.
   hello17개 SHA를JWT 전송 전에 대조한다. warmup60초→측정300초, poll2초·기존120초max wait를 유지하고
   `enter → WAITING/READY snapshot → exit → snapshot404`를 반복한다. SSE/booking·자동100VU 증량은 없다.
6. **중단/정리/회복**: 아래 기존 gate를 유지한다. finally에서 pending/uncertain 대상에 bounded cleanup을 수행하고
   최대300초·stage hard deadline660초 안에 잔여 세션0·404·health/지표·종료후SQL표본을 검증한다.
   최초stop과final trace/numeric 증거 실패·cleanup/recovery FAIL은 독립적으로 남긴다. 늦은UP를 원래회복PASS로 바꾸지 않는다.
7. **근거·종료**: manifest/runner hash·baseline·5-summary/session·diagnostics·request/trace nonce/numeric evidence를
   allowlist로 검토한다. safe evidence SHA·failure 타임라인·확정/미확정·backup·worker0·소유 임시JWT/프로세스 정리를
   기록하고 SECURITY/links 검사와 task commit을 만든다. 앱/VM source를 자동rollback·재배포하거나 부하를 재시도하지 않는다.

## 중단·회복 gate

기준은 [runner/실패·정리 계약](../scripts/load/PHASE7_RUNNER.md)과 실제
[window/회복 코드](../scripts/load/run-phase7-queue.py), [pool-aware-v2](../scripts/load/phase7-gke-observer.py)다.

- 60초 window 오류율>1% 또는API p95>2000ms는 중단한다.401·Pod 교체/restart/OOM·정합성/정리 실패·
  generator 포화·관측 누락/예산 초과도 기존 조건대로 실패한다. HTTP503 자체와 마지막stop code를 구분한다.
- finite snapshot/fence3초, numeric sample4초·heartbeat/flush5초, sequence/identity/clock/line/batch/window는 그대로다.
  EOF를 자동 reconnect로 숨기지 않는다. JFR 물리16MiB/trace20MiB 위험·Collector loss 기준은 유지한다.
- fast metrics15초, Cloud SQL은별도원시sample시각으로240초 gate다. 준비180초·SQL240초를 fast15초PASS로 쓰지 않는다.
- 회복은 frozen Hikari max/앱·관리DB 분리, pending/timeout·queue0·CPU/memory/Ready와
  **load 종료 이후 SQL 표본**이 필요하다. 오류 종료/관측·cleanup/recovery FAIL이면 증량·재시도하지 않는다.

## 수락 범위와 이후

다음 제안 수락 범위는 **fresh preflight/정상CA controller → idle120초 → 위 기존 인증 제어 예외의5개 계정 준비 →
기존VM5VU 한 번 → 안전한 request/trace/numeric 기록·bounded cleanup/회복·worker0 확인**이다.
VM mock/회귀는 새 코드가 필요할 때 기존VM에서만 한다. 부하 전에 원래FAIL과추가 자료 손실 범위를 보존한다.

이 계획은IaC apply·증설/replica/HPA·DB/Redis reset·rawJFR/OTLP 보관·새image/values 변경·storage 생성·
종료한redis-fault 재생성·100~1500VU를 포함하지 않는다. main production 경로를 유지한다.
C4 PASS 뒤에도 [#108](https://github.com/daven-park/virtual_room_test/issues/108)의 Pod 교체 전 자료 보존과
C5 live retention/동시reclaim gate를 별도로 준비한다. C6 증량은 그 실제 근거 이후다.
문서만의독립PR은 생성하지 않으며 PR 생성 시 해결 이슈 연결/병합 후Closed 확인은 [Git 규칙](GIT_RULES.md)을 따른다.

## 2026-10-15 후속 수락·실행 시작

사용자 “다음 진행해줘”로 위 C4 범위를 수락했다.
[fresh preflight·idle122초 PASS·VM5VU 후속 근거](evidence/phase7-single-pod/phase7-20261015T012230Z-numeric-c4/README.md)를 따른다.
idlePASS 뒤 같은 조건의5VU 한 번을 시작했으며 이 시작 기록 시점의최종 부하/회복은 미확정이다.
새 이미지/values·runner 교체·증설·전체 reset·다음VU 자동 실행은 없다.

## 2026-10-15 이번 C4 실행 종료 — idle PASS / VM5VU FAIL

[원래 중단·사후 회수·종료 점검](evidence/phase7-single-pod/phase7-20261015T012230Z-numeric-c4/README.md)을 보존했다.
VM5VU는 request snapshot의 log 범위 단절로10건의 BEGIN/END를 놓쳐 관측·회복 gate가 FAIL이었다.
Cloud Logging의10/10 정상 처리 로그와 trace를 대조했지만 원래 FAIL은 유지했다.
같은 Pod/서비스 정상·queue0·worker0·JWT 정리를 별도로 확인했고 재시도/증량은 하지 않았다.
다음은 [#110 수집 보완 계획](PHASE7_REQUEST_EVENT_STREAM_PLAN.md)의 수락 범위다.
