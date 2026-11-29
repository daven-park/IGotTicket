# Phase 7 지속 queue REST runner

2026-11-17 사용자 확인: GCP 환경은 종료됐으며 새 테스트와 빌드는 AWS 원격 환경을 사용한다.
이 문서의 기존 GCP VM 이름과 접속 절차는 과거 실행 근거이며 재시작 지시가 아니다.
Mac에서 무거운 테스트와 빌드를 실행하지 않는 원칙은 유지한다.
현재 백엔드 검증은 [테스트와 커버리지](../../docs/BACKEND_TEST_COVERAGE.md)를 따르며
새 AWS 검증 서버 사용은 실제 부하나 기존 앱 배포를 승인하지 않는다.

[EC2-SPLIT-02 실행 절차](../../docs/AWS_EC2_TEST_RUNBOOK.md#부하-사전-점검과-종료)에서 별도 AWS 발생기의 테스트 DNS/TLS/IP 사전 검사와 5 VU 수락 조건을 확인한다.

2026-10-24 추가한 opt-in [bounded trace 후보](../../docs/PHASE7_BOUNDED_TRACE_PLAN.md)는 기본 full tracing과 별도로 선언한다. 전체 요청 진단과 표본 span coverage를 구분하며 새 이미지 capability·동일 조건 검증 전 실행하지 않는다.

배포 guard의 #116 명시 client/안전 진단과 VM 검증은 [guard 계약](PHASE7_ROLLOUT_GUARD.md#명시적-in-cluster-client-계약--116)을 따른다.
이 보완은 queue runner 적용/실제 부하 재개를 뜻하지 않는다.

## 개념과 예시

기존 k6 burst는 VU당 한 번 실행한다. 새 [runner](run-phase7-queue.py)는 한 VU에 사전 인증
계정 하나를 연결하고 `enter → snapshot WAITING/READY → exit → snapshot 404`를 반복한다.
반복하는 closed-loop 모델이므로 VU는 고정 RPS가 아니다. 대기가 늘면 완료 lifecycle/RPS가
줄어들 수 있다. SSE·token 발급·예매·signup/login은 호출하지 않는다.

Python 표준 라이브러리 HTTP와 thread를 사용해 lifecycle·관측·정리를 같은 프로세스에서 제어한다.
k6 setup/원시 summary를 만들지 않는다. 500 thread의 생성기 포화는 실제 실행 전 검증해야 하며,
`generator_saturated`가 참이면 측정은 실패다. mock 처리량은 GKE capacity 근거가 아니다.

```python
# 실제 코드는 상태 확인·중단·오류 처리와 finally cleanup을 포함한다.
while not stopped:
    enter_queue()
    wait_until_ready()
    exit_and_verify_absent()
```

## 순서·파일과 로컬 검증

1. [Phase 7 실행 gate](../../docs/PHASE7_SINGLE_POD_CAPACITY.md)를 확인한다.
2. 아래 회귀 테스트로 5 VU mock 반복, finally cleanup, window와 관측/회복 gate를 검증한다.
3. [manifest 예제](phase7-run-manifest.example.json)의 미확정 필드를 채운다. 예제는 실제 실행 승인이 아니다.
4. 아래 GKE 환경 준비기로 고정 조건·내부 관측 경로를 확인하고 metric 신선도/비용 gate를 확정한다.
5. 사용자와 예산·계정 수·실행 조건을 확정한 뒤 5 VU 예비 검사를 한 번 실행한다.
6. 성공 summary의 회복 결과를 확인하고 승인된 비용·범위 내 다음 단계는 별도 실행으로 진행한다.

```sh
python3 -m unittest discover -s scripts/load/tests -v
python3 scripts/load/run-phase7-queue.py --help
```

[테스트](tests/test_phase7_runner.py)는 localhost mock 서버만 사용한다. 긴 시간의 gate는 합성
시간축으로 검증하고 HTTP 반복 테스트의 시간만 단축한다. 실제 GKE 5 VU 검사는 미실행이다.
`--local-mock`는 리터럴 loopback origin만 허용한다. CLI의 시간 조건은 mock 모드에서도 고정이며,
자동으로 localhost 앱을 테스트 대상으로 삼지 않는다.

승인 이후 단일 단계 실행 인터페이스는 아래와 같다. 현재 실행하지 않는다.

```sh
python3 scripts/load/run-phase7-queue.py \
  --manifest /outside-repo/run-manifest.json \
  --tokens /outside-repo/private/tokens.csv \
  --observer /outside-repo/read-only-observer \
  --output /outside-repo/phase7-probe-summary.json \
  --execute-approved-stage
```

manifest에는 비밀값을 넣지 않는다. 승인 참조와 고정 조건이 미확정이면 cloud 모드는 거부한다.
비용은 금액/통화 상한 또는 사용자의 명시적인 비용 위임 정책으로 검증한다. 이번 사용자는 비용 확인을
해제했으므로 `cost_policy=user-managed-no-agent-ceiling`을 기록한다. 이 값은 기본 승인이 아니다. 이 검사는 사용자의 승인 여부나 비용 지출을 외부에서 인증/제한하는 기능이 아니다.
예산은 실행자가 확인해야 한다. 더 큰 VU에는 이전 단계의 통과·회복 summary가 필요하며
runner는 다음 단계를 자동 실행하지 않는다.

토큰은 CSV header `accessToken`, VU별 서로 다른 JWT `sub`, 남은 TTL 720초 이상이어야 한다.
repo 밖 권한 600 파일만 허용한다. JWT expiry decode는 서명 검증이 아니며 서버가 인증한다.
입력 CSV는 호출자가 소유하므로 runner가 삭제하지 않는다. 호출자가 repo 밖 TemporaryDirectory와
finally/trap으로 준비·삭제해야 한다. 신규 계정/토큰 준비는 현재 승인되지 않았으므로 수행하지 않았다.
토큰 만료의 401은 즉시 중단하며 자동 로그인·refresh하지 않는다.

## 관측 adapter 계약 — 읽기 전용 수집 경로 검증, 실행 gate 미충족

`--observer` 방식은 shell 없이 실행되는 읽기 전용 executable이다. 인증 데이터·응답·환경 전체를
전달하지 않으며 PATH/HOME만 전달한다. stdout JSON 64KiB 이하, exit 0, 호출 5초 이내가 필요하다.
HOME을 이용하는 로컬 gcloud/kubectl 자격 증명은 adapter가 자체적으로 사용하되 출력하지 않는다.
관측은 부하 전/부하 중/회복 중 수집한다. 부하 중 관측은 별도 thread에서 수집해 HTTP window 판정을 막지 않는다. 최신 sample이 없거나 필수 지표 하나라도 없으면 즉시 실패한다.
최신 시각을 붙여 과거 지표를 새 관측으로 위장하면 안 된다. 실제 지표별 수집 시각·누락을 adapter가
검증해 `observed_at`에 가장 오래된 관측 시각을 사용한다. 수집 오차/갱신 주기는 실행 전 확인한다.

필수 JSON 필드:

| 필드 | 계약 |
| --- | --- |
| `observed_at` | epoch seconds, 가장 오래된 필수 관측이 15초 이내, 미래 오차 최대 5초 |
| `pod_uid` | 실제 단일 backend Pod 식별자. runner 내부 비교에만 사용, 보고서 비노출 |
| `restarts`, `oom_events` | 음이 아닌 정수. 최초 관측 대비 증가·변화 감지 |
| `ready`, `health_up`, `integrity_ok`, `metrics_recovered` | boolean. 누락·추측 기본값 금지 |
| `residual_sessions` | 이 run의 정확한 계정 명단 기준 잔여 세션 수. UUID/계정/JWT 출력 금지 |
| `error_rate` | 최근 관측 구간의 예기치 않은 오류율, 0..1 |
| `cpu_cores`, `cpu_throttled_ratio`, `memory_bytes` | backend CPU·throttling·메모리 |
| `hikari_active`, `hikari_pending`, `hikari_timeouts` | 앱 pool 상태·timeout 누적 수 |
| `db_cpu_ratio`, `db_connections`, `redis_latency_ms` | DB/Redis 관측값 |
| `waiting`, `active` | 대상 공연 queue gauge |
| `generator_cpu_ratio`, `generator_memory_bytes`, `generator_saturated` | 발생기 자원 및 포화 flag(0 또는 1) |

모든 수치는 유한한 음이 아닌 number이며 ratio는 0..1이다. 정수 counter를 소수로 보내지 않는다.
`integrity_ok`는 run 계정의 소유권/세션 정합성 검사 결과, `metrics_recovered`는 실행 전 baseline과
비교한 CPU/pool/DB/Redis/queue 회복 결과다. 두 값을 항상 true로 반환하는 adapter는 실제 gate가 아니다.
Cloud Monitoring의 갱신 지연이 이 계약보다 크면 이를 숨기거나 임의로 완화하지 않고, 신선한 수집
경로를 준비하거나 관측 기준 변경을 먼저 합의한다. [GKE 관측](../../docs/PHASE6_GKE_MONITORING.md)을 따른다.

관측 중 UID 변경·restart·OOM·정합성·발생기 포화와 관측 실패는 즉시 중단한다. health/readiness는
baseline과 회복 gate에서 반드시 통과해야 한다. 부하 중 health 수치는 실패 판정의 추가 근거다.

## 중단·정리·회복과 검증 기준

시간·threshold의 기준은 [Phase 7 계획](../../docs/PHASE7_SINGLE_POD_CAPACITY.md)이다.
최근 완전한 60초 window를 매초 판정한다. 해당 window의 오류율/p95가 기준을 넘으면 중단하며,
추가 60초를 더 기다리지 않는다. warm-up도 보호 감시에 포함한다. 정상 lifecycle exit/삭제 검증의
지연도 queue API에 포함하되 중단 후 정리/회복 요청은 window에서 제외한다. 429는 별도 집계한다.

enter 응답 유실·5xx는 서버에 세션이 생성됐을 수 있으므로 보수적으로 즉시 중단한다.
같은 run 계정/concert/clientId의 idempotent enter로 세션을 확인하고 exit한다. 이는 새 세션을
만들 수도 있으므로 recovery에서만 수행하고 반드시 404까지 검증한다. 전체 Redis/DB reset은 없다.
WAITING deadline 초과, EXPIRED·비정상 상태/인증·HTTP 계약 위반, 삭제 확인 실패는 즉시 실패다.

SIGINT/SIGTERM은 신규 lifecycle을 멈추고 진행 중 HTTP 종료를 기다린 뒤 finally에서 정리한다.
정상·중단 모두 계정별 잔여 session을 병렬 정리하고 회복 gate를 확인한다. 회복에는 backend
Ready/health, run 잔여 세션 0, 오류·지표 회복, UID/restart/OOM 유지가 모두 필요하다.
부하 전 baseline 실패는 queue 요청을 시작하지 않는다. 5분 회복 실패 시 자동 증량/재실행하지 않는다.
프로세스 종료·SIGKILL·네트워크의 비정상 지속 응답에서는 finally 실행이나 엄밀한 wall-clock 종료를
보장할 수 없다. 정확한 run 계정·세션을 별도 조사하며 timeout/TTL은 정리 성공을 대신하지 않는다.

summary는 수치·allowlist 중단 사유·회복 여부·run ID·manifest SHA256만 저장한다. 단계 전체 측정
p95와 window p95, READY 관측 지연·측정 요청률·완료 lifecycle·429/5xx/transport 오류·자원 지표를
구분한다. JWT 문자열이 검출되면 저장을 거부한다. stdout에는 단계 통과/실패만 출력한다.
기존 파일을 덮어쓰지 않는다. 단계 통과는 측정 구간 READY 관측 1회 이상과 모든 회복 gate 통과가
필요하다. 아직 500 VU 생성기·실제 관측·capacity·클라우드 비용은 검증하지 않았다.

## GKE 환경 준비와 내장 관측

[환경 준비기](prepare-phase7-environment.py)는 dev context를 고정하고 replica/HPA, Pod 이미지 digest·자원,
Argo 상태, Ingress, DB/Redis 사양, 실제 이미지의 base/production 설정과 환경 override를 확인한다.
내부 Prometheus·cAdvisor와 Cloud SQL CPU/연결을 읽고, 원본 YAML·Secret·OAuth token을 출력하지 않는다.
DB 연결은 database별 시계열을 합산하며 가장 오래된 실제 sample 시각을 보존한다. cAdvisor rate는
실제 sample timestamp의 차이로 계산하고, sample이 갱신되지 않으면 rate=0으로 위장하지 않는다.

```sh
python3 scripts/load/prepare-phase7-environment.py \
  --internal-origin http://127.0.0.1:18082 --manage-port-forward \
  --output /outside-repo/environment.json \
  --manifest-output /outside-repo/run-manifest.json
```

port-forward는 관측된 Pod에 고정하고 loopback에만 bind하며 finally에서 종료한다. 이 명령은
계정 생성·로그인·queue enter·VM 시작·apply를 수행하지 않는다. manifest 예산/승인/run 계정은 미확정으로
남는다. `execution_ready=false`는 실패를 숨긴 성공 값이 아니라 실제 실행 준비가 아직 미완료라는 뜻이다.

[내장 GKE observer](phase7-gke-observer.py)는 runner의 `--gke-observer-config`로 선택한다.
설정 JSON은 `{ "internal_origin": "http://127.0.0.1:18082", "baseline": <환경 준비기 보고서> }`다.
기존 `--observer`와 함께 지정할 수 없다. runner가 port-forward 생명주기를 관리한다.
JWT subject 목록은 메모리에서만 넘기며 backend 환경의 Redis 비밀번호는 Pod 내부 builtin printf에서
읽어 nc stdin AUTH로 보낸다. 비밀번호·토큰을 command arg·로컬 파일·로그로 보내지 않는다.
Redis `EVAL_RO`는 run user/concert index와 세션 HASH·waiting/active membership·owner만 확인하고
숫자 residual/invalid만 반환한다. 정합성 검사는 한 Redis read-only 연산으로 수행하며 SCAN/reset/write는 없다.
빈 계정 목록으로 실제 integrity gate를 통과할 수 없다. 환경 점검의 0명 Redis transport 검증은
실제 run 계정 정합성 검증 결과가 아니다.

HTTP 회복 오류율은 runner의 최근 queue 응답 window에서 전달한다. Redis 지연은 Lettuce command
sum/count의 interval delta 평균이며 p95가 아니다. 생성기 CPU/RSS는 현재 runner 프로세스를 측정한다.
회복 비교는 baseline 대비 CPU `max(0.375 core, baseline×2)`, 메모리 baseline+Pod limit의 10%,
Hikari pending=0·active≤baseline+1·timeout 증가 0, DB CPU≤max(0.5, baseline×2)·연결≤baseline+2,
waiting/active baseline 유지로 준비했다. 실제 승인 전 검토할 판정 기준이며 변경·증설을 수행하는 로직이 아니다.
Cloud SQL 회복에는 부하 종료 이후 timestamp가 필요하다. 캐시된 과거 정상 값으로 회복을 통과시키지 않는다.

2026-10-03 실제 경로 점검에서 Cloud SQL sample age가 15초를 넘었다. 현재 엄격 gate를 유지했으므로
실제 실행은 거부된다. 제안은 Pod/API/내부 지표를 15초 이내로 계속 감시하고 Cloud SQL에는 수집 주기와
공개 지연을 고려한 240초 한도를 따로 적용하며 회복은 반드시 부하 종료 이후 sample로 판정하는 것이다.
후속 진행 요청에 따라 빠른 지표 15초/Cloud SQL 240초의 기준을 적용했다. 실제 sample timestamp를 각각 저장하며 누락·초과는 중단한다. [공식 metric 주기/지연](https://docs.cloud.google.com/monitoring/api/metrics_gcp_c),
[조회 API](https://docs.cloud.google.com/monitoring/api/ref_v3/rest/v3/projects.timeSeries/list)를 참고한다.

실제 계정 없이 센서 경로·RESP framing/누락/합산/포트 정리·mock gate를 검증했다. 실제 run-level observer
주기·계정 소유권·회복/생성기 포화의 GKE 검증은 첫 5 VU 단계에서 남으며, 지금 capacity 결과는 없다.

## 실제 단계 실행과 기록

[세션 실행기](run-phase7-session.py)는 5→100→200→300→500→750→1,000 VU를 지원한다.
자동으로 모든 단계를 실행하지 않는다. 통과·회복 summary를 확인한 운영자가 다음 VU 숫자를
stdin에 입력해야 해당 단계를 시작하며, 실패 단계에서는 프로세스가 종료한다.
같은 전용 run 계정을 필요한 수만큼 늘려 최대 1,000명만 생성하고 각 단계 직전 JWT를 재발급한다.
가입·로그인은 측정 밖에서 순차 처리한다. session.json에 계정 수·시각·stage 결과·실행기 source hash를
저장하고, 숫자 heartbeat를 출력한다. environment/manifest/summary는 비밀값 없는 allowlist 자료만 보관한다.

```sh
python3 scripts/load/run-phase7-session.py \
  --manifest /outside-repo/approved-session-manifest.json \
  --output-dir /outside-repo/new-session-evidence \
  --internal-origin http://127.0.0.1:18082
```

계정 credential은 세션 프로세스 메모리에만 유지한다. 종료하면 같은 계정으로 자동 재시작하지 않고
해당 run의 정리/기록을 확인한다. 계정 삭제나 전체 데이터 reset을 하지 않는다. stage마다 단일 Pod·
이미지 digest·자원·정책·Argo revision을 확인하며, 다음 stage 전 회복 검증을 생략하지 않는다.

### 첫 실제 gate에서 확인한 sampler 수정

cAdvisor sample 캐시가 15초 신선도 gate를 넘을 수 있어 실제 예비 검사에서 중단했다.
현재 빠른 CPU·memory·throttling은 backend cgroup을 read-only exec로 직접 읽는다.
v1/v2 단위를 검증하고 실제 조회 시각의 차이로 rate를 계산한다. cAdvisor 경로는 과거 근거/보조
점검용으로 남겼다. 메모리는 cgroup 사용량 기준이며 기존 working-set과 수치 정의를 혼동하지 않는다.
새 summary는 원문 exception 없이 allowlist `observation_failure_counts`를 기록한다.

### 검토 후 같은 단계 재검증

관측 실패 등으로 중단·회복한 실행은 덮어쓰지 않는다. 원인을 조사하고 실패 기록을 보존한 뒤,
새 account_run_id·새 output 경로와 직전 정상 단계의 summary를 연결한 manifest에만
`run-phase7-session.py --resume-reviewed`를 사용한다. `validate_manifest`의 선행 단계 부하/회복 통과 검증은 유지된다.
비밀번호를 보관하지 않으므로 새 pool을 만들고 기존 계정은 7일 보존한다.
이 옵션은 단계 건너뛰기나 실패한 summary를 선행 정상 근거로 사용하는 것을 허용하지 않는다.
관측 예외는 component/category allowlist 코드만 기록하며 응답·명령·자격 증명은 기록하지 않는다.

## 실패·중단 진단 로그 계약

Pod 교체 전 Argo/guard의 Python 진입 전·후 오류 수집은 [profile2 검증 관측 계약](PHASE7_GUARD_CHECK.md)을 따른다.
부하 runner와 별개인 읽기 전용 도구이며, 실제 권한/Argo 적용과 새 부하를 자동 시작하지 않는다.

실패는 단순 `fail` 출력으로 끝내지 않는다. 정상 부하 판정과 진단 증거 수집을 분리하고,
중단 → finally 세션 정리 → 회복 관측 → 실패 원인/미확정 사항 기록 순서를 지킨다.
실제 세션 runner는 단계별 `<VU>-diagnostics.jsonl`을 생성하고 이벤트마다 flush한다.
파일은 repo 밖 output 디렉터리·mode600에 저장한다. 검토한 안전 필드만 Git 근거로 옮긴다.
진단은 [구현](phase7-diagnostics.py)이 정의하는 allowlist로 추출한다.

| 로그/이벤트 | 남기는 근거 | 문제를 판단하는 방법 |
| --- | --- | --- |
| 공통 | run ID·VU·UTC epoch 시각·상대 경과 시간·warmup/measurement/recovery 구간 | summary/source hash 장부와 같은 실행을 연결한다 |
| `stage_preparation_started` / `session_exception` | 인증·환경 준비 시작, 안전한 예외 유형·errno·종료 코드 | 측정 밖 준비 실패를 capacity 실패와 구분한다 |
| `http_failure` | enter/snapshot/exit 구분·HTTP status·지연·cleanup 여부, transport 오류 category/errno | 5xx·timeout·DNS·TLS·로컬 자원 한계와 cleanup 요청 실패를 구분한다. 429 및 cleanup의 404는 예상 상태일 수 있다 |
| `observation_failure` | Pod/cgroup/app/Redis/Cloud SQL/generator component·실패 코드, 명령 returncode/timeout | 어떤 관측 경로가 실패했는지 확인한다 |
| command stderr indicators | 권한·DNS·TLS·연결·timeout·rate limit·로컬 자원 한계 고정 코드 | stderr는 메모리에서 분류만 한다. indicator는 단서이며 확정 원인이 아니다. 미일치는 원인 미확정으로 기록한다 |
| `stop_requested` | 최초 중단 사유·직전 60초 window·마지막 안전 관측 | 중단 trigger와 직전 CPU/메모리/Redis/DB/오류율을 시간순으로 비교한다 |
| `worker_exception` / `cleanup_exception` | 안전 예외 category/errno | worker 구현 실패와 run-scoped 세션 정리 실패를 구분한다 |
| `recovery_sample` | Ready/health·잔여 세션·지표 회복, 항목별 actual/limit/passed | SQL connections 12 > limit11 같은 실패 조건을 직접 설명한다. 종료 이후 SQL sample 조건도 별도 기록한다 |
| `recovery_passed` / `recovery_failed` | 최종 판정, 미정리/불확실 enter 개수 | 제한 시간 내 회복과 더 늦은 추가 관측을 구분한다 |
| `diagnostic_logging_failed` | 로그 쓰기 실패와 메모리 근거 | 부하를 중단한다. 증거 파일이 완전하다고 기록하지 않는다 |

전체 안전 이벤트는 JSONL에 기록하고 summary는 최근1,000개와 제외된 과거 이벤트 수를 보관한다.
높은 오류율에서도 첫 실패 증거는 JSONL에서 찾고 마지막 중단·회복은 summary에서 찾는다.
SIGINT/SIGTERM은 중단·정리 흐름을 따른다. SIGKILL·프로세스/장비 장애는 finally 완료를 보장하지
못하므로 JSONL의 마지막 이벤트와 별도 읽기 전용 점검으로 판정한다. flush는 전원 장애 시 내구성 보장이 아니다.
Standalone queue CLI는 summary에 진단을 포함하며, 실행 중 JSONL이 필요한 실제 실험은 session runner를 사용한다.

### 기록·설명 순서와 검증 기준

1. run ID·revision·source hash·고정 조건과 실제 중단 시각을 확인한다.
2. JSONL에서 최초 HTTP/관측 오류 → stop_requested → cleanup/회복 순서로 타임라인을 만든다.
3. 최초 실패 component·category·returncode/errno·stderr indicator를 기록하고 수치와 비교한다.
4. Pod UID/restart/OOM·Ready·health·세션 잔여, SQL/Redis/생성기 상태와 회복 actual/limit을 설명한다.
5. 사실·원인 가설·미확정·추가로 필요한 로그를 구분한다. 앱 오류 원문/trace가 없어 확정하지 못했다면 그대로 적는다.
6. 실패 실행은 덮어쓰지 않고 수정 내용·mock/회귀 검증·다음 동일 단계 재검증을 별도 run으로 연결한다.

JWT·비밀번호·Authorization/Cookie·이메일·user/session ID·전체 명령 인자·원본 stderr/stdout·
환경변수·kube Secret·원시 API 본문·무정제 stack trace/앱 로그를 저장하거나 출력하지 않는다.
서버 로그·Kubernetes 이벤트 추가 수집이 필요하면 이 보안 기준에 맞는 추출기를 먼저 준비한다.
원인 파악을 위해 안전하게 추출하지 못한 원문을 Git/보고서에 붙이지 않는다.
과거500 VU 실패의 원본 stderr는 없으므로 새 구조로 사후 복원했다고 주장하지 않는다.

완료 기준은 오류 주입 테스트로 component/exitcode/errno·타임라인·회복 actual/limit 기록,
민감한 sentinel 비노출, 로그 저장 실패 시 중단, summary 용량 제한과 JSONL 전량 보존을 확인하는 것이다.

### 2026-10-08 실제 진단으로 확인한 해석·후속 구현 요건

[새 profile1,250 VU 사건](../../docs/PHASE7_REQUEST_DEV_ROLLOUT.md#2026-10-08-새-request-profile-1250-vu-진단-중단)에서
`cleanup_failed`의 최초 trigger는 enter503이었다. 현재 runner는 enter0/5xx의 세션 생성 불확실성에도
이 코드를 쓰므로 JSONL의 최초operation/status/cleanup/nonce를 반드시 대조한다. stop의 마지막
observation은 초기baseline일 수 있으며 이를 실패 순간의 CPU/Redis 값으로 표현하지 않는다.
exit404·삭제 확인 snapshot404·server503·client timeout도 각각 집계한다.

아래는 2026-10-08 당시 **미구현 후속 요건**이다. 이후 정리 제어는 다음 bounded-cleanup-v1 절에서
구현·VM 검증했고, 직접 failure code·trace 회수·GC/Lettuce 계측은 아직 후속 작업이다.

- 최초stop에 안전한 실제 trigger operation/status·nonce·고정 failure code를 연결한다.
- 서버JWT/컨트롤러 datastore timeout을 nonce 고정 코드로 직접 기록한다. 같은 thread의
  BEGIN~END 수동 대조에 의존하지 않으며 rawcause/SQL/Redis key/exception 원문은 저장하지 않는다.
- uncertain-enter recovery에 동시성·속도·retry budget을 두고 추가enter와 정리 지연을 별도 기록한다.
- trace를 점진 회수하고 expected nonce·parent·Collector counter로 완전성을 확인한다. storage
  risk 중단과 실제 eviction/loss를 구분하며 상한을 무시하거나 증거 삭제로 통과시키지 않는다.
- 보조 reader 실패에도 실행 시각·단계·고정 reason·예외 유형·검토한 source 위치·정리 결과를 남긴다.
  구체 원문이 폐기돼 이유를 확인할 수 없으면UNKNOWN으로 유지한다.
- GC pause 시간 구간·CPU throttling·Lettuce event-loop 대기를 허용 수치로 관측하고 Redis 서버의
  같은 구간 지표와 대조한다. span error=false만으로 호출자 timeout을 부정하지 않는다.

구현 후 검증은 기존 VM의 mock/오류 주입·민감 sentinel 비노출·정리 budget·trace coverage
회귀부터 수행한다. 실제 도구/고부하 재시험과 dev 적용은 준비 결과·범위를 제시하고 수락받은
다음 단계다. 원래 부하/회복FAIL은 별도 후속 health 정상이나 새 성공 결과로 덮어쓰지 않는다.

### bounded-cleanup-v1 — 2026-10-12

사용자 수락 범위는 정리 재시도 제한·VM mock/회귀·문서/로컬 커밋이다. 실제 dev 부하·계정
생성·배포·replica/HPA 변경은 포함하지 않는다. 이전 사건의 직접 Redis timeout과 근본 원인
미확정 상태를 유지하며 이번 변경을 원래 장애 해결로 표현하지 않는다.

기준은 [runner의 DEFAULT_CLEANUP_POLICY](run-phase7-queue.py)이며 현재 기본값은 다음과 같다.

| 제어 | 기본 정책 |
| --- | --- |
| 정리 HTTP 동시성 | 최대8; enter/exit/snapshot과 중단 후 finally가 같은 semaphore 사용 |
| 정리 HTTP 속도 | 전체 요청 시작 허가를25회/초 간격으로 제한; API별 별도 quota가 아님 |
| 계정별 시도 | 최대3회; 중단 후 finally와 이후 recovery가 횟수를 공유 |
| 실패 backoff | 0.5초부터 지수 증가, 최대2초; 첫 시도가 적은 계정부터 우선 처리 |
| 회복 시간 | 최초 중단 후 정리부터 기존300초/전체hard deadline 이내; retry가 시계를 재시작하지 않음 |
| 회복 판정 | snapshot404 삭제 확인·pending/uncertain0·기존 health/정합성/지표 gate 유지 |

한 시도는 uncertain 계정의 동일 clientId enter와 알려진 session의 exit/snapshot을 포함한다.
서버 응답 유실 시에도 snapshot404로만 삭제 확인한다. deadline/시도 소진은 pending/uncertain을
지우지 않으며 recoveryFAIL로 남긴다. 중단 전에 이미 시작한 HTTP는 이 제어가 소급 취소하지 않는다.
정상 lifecycle에서 중단 전 exit/snapshot은 측정 부하로 유지한다. 중단 이후에는 동일한 정리
budget을 적용한다. 지연된 in-flight 호출이 끝나더라도 deadline 이후 recoveryPASS를 기록하지 않는다.

복구 scheduler는 최대8개의 account 작업만 동시에 제출하고 완료를 수거하며 그 사이 기존
주기로 observe를 수행한다. 전체VU수의 한 round를 기다린 뒤에야 관측하는 방식은 제거했다.
`cleanup_budget_started`·`cleanup_attempt_limit_reached`는 policy/숫자만 기록한다.
summary/session에 `cleanup_policy`, summary에 attempted/exhausted 계정수·pending/uncertain,
counts에 attempts·enter/exit/snapshot 정리 요청·rate wait 횟수를 보존한다. 계정 index·JWT·UUID는
private ledger에만 남기고 JSON/JSONL에 직렬화하지 않는다. 최초 stop_reason은 후속 정리로 바꾸지 않는다.

검증 대상은 [정리 회귀](tests/test_phase7_cleanup.py)의 동시성/HTTP 공통 속도·계정별 cap/backoff·
첫 시도 우선·1,250개 mock 계정 전체 삭제·관측 지속·공유 deadline·응답 유실·민감 sentinel 비노출,
기존 runner/원격 bridge/session/진단 회귀다. 시간 축소 fixture는 rate/backoff도 명시적으로
축소하며 실제 기본값의 live 처리량 검증으로 합산하지 않는다. 기존 VM의 전체121개 회귀는
실패/오류/skip0으로 통과했다. 별도 기본 policy의1,250개 정상 mock 정리는155.033초에 완료됐고
정리 HTTP3,750건·관측32회·pending/uncertain/session0을 확인했다. 초기120개 회귀와 최종121개
회귀는 서로 다른 실행이며 합산하지 않는다. 런타임 소스 SHA는 같고 finally 회귀만 추가됐다.
fake transport1ms 조건이므로 실제 Redis 장애 회복·GKE capacity·25RPS 적정성을 입증하지 않는다.
[실행 소스·tool SHA·판정·정리 근거](../../docs/evidence/phase7-single-pod/cleanup-policy-validation-20261012/README.md)를 따른다.

### SQL 연결 조사 계측

Cloud SQL num_backends는 기존 total과 별도로 허용 DB label(ticketing/cloudsqladmin/postgres/template1)을 추출한다.
앱/관리 연결과 Hikari active/idle/total/max/min을 baseline·관측에 보존한다.
이 계측 추가 자체는 기존 회복 limit을 변경하지 않는다. 시각이 다른 SQL과 Hikari 수치의 단순 합계 일치를 주장하지 않는다.
문제/대안/기술 선택·전후 결과는 [트러블슈팅](../../docs/PHASE7_TROUBLESHOOTING.md)에 기록한다.

### 회복 정책 pool-aware-v2

기존 total-baseline+2는 정상 유휴pool 유지도 회복실패로 세었다.
후속 GKE observer는 앱DB 연결과 frozen Hikari max·total/idle, 관리DB 연결을 분리해 검증한다.
앱DB limit은 baseline의`hikari_max + max(0, ticketing_connections - hikari_total)`,
관리DB limit은 baseline cloudsqladmin+2다. Hikari total/idle은 frozen max 이하를 요구한다.
기존 active/pending/timeout·CPU/메모리·queue/health·종료후SQL sample 조건은 유지한다.
manifest/session/summary에 회복정책 버전을 남기며 과거 summary는 변경하지 않는다.
component별 pod/cgroup/app/redis/cloudsql/generator 경과시간과 실패sample의 실제 fast age도 기록한다.
근거와 대안은 [트러블슈팅](../../docs/PHASE7_TROUBLESHOOTING.md)에 기록한다.

후속 진단은 cleanup 확인용404·의도된429를`http_expected`, 실제 예외를`http_failure`로 구분한다.
POST exit는 enter와 별도 operation으로 기록한다. kubectl Client.Timeout/EOF/exec streaming 고정패턴과 stderr byte 개수도 기록하며 원문은 보관하지 않는다.

인증/환경 준비 중 SIGINT·SIGTERM도`session_interrupted` 이벤트로 남기고 임시JWT 정리를 수행한다.


### 현재 실행 위치 정책 — 2026-10-06

사용자 요청으로 Mac 로컬 실행을 최소화한다. 회귀 테스트·mock HTTP·Java/컨테이너 빌드·
실제 부하 발생은 기존 `ticketing-k6-load`에서 수행하는 것이 기본이다. Mac은 편집/Git/원격
제어와 문서 링크·비밀정보 같은 가벼운 정적 검사에 한정한다. VM 접근 실패를 이유로 Mac
테스트/빌드/부하로 자동 fallback하지 않는다. 아래 과거 기록의 로컬/mock 실행은 당시 근거다.

| 작업 | 실행 위치·조건 |
| --- | --- |
| backend Gradle/Testcontainers, Phase 7 Python/mock, Collector 연동 | 기존 VM의 도구/여유 자원/권한 확인 후; 부하와 동시에 실행하지 않음 |
| 앱/JAR·이미지 build | 기존 VM 우선; 이미지 push·배포는 별도 실행 범위에 따름 |
| 실제 lifecycle 부하 | 기존 VM; 현재 중단/cleanup/회복 gate 유지 |
| GKE/SQL/Redis 관측·인증 제어 | VM scope 제한을 해결하지 않은 현재 bridge의 Mac 읽기/제어 예외 유지 |
| 편집·Git·안전한 결과 확인·가벼운 정적 검사 | Mac 허용 |

원격 검증은 source revision/hash를 고정하여 실제 실행한 코드와 연결한다. 이전할 소스는
Git 추적 파일의 검토된 snapshot이며 `.env`·JWT CSV·setup_data·ADC/kubeconfig/SSH 개인 키·
Terraform 상태·원시 운영 로그를 VM 저장소에 복사하지 않는다. 테스트 DB/Redis는 VM 내부의
소유한 임시 Testcontainers만 사용하고 GKE/Cloud SQL/관리형 Redis 데이터를 초기화하지 않는다.
검증용 Docker/Java 등이 없으면 필요한 준비와 영향을 기록하며, 새 인프라/IAM을 자동 변경하지 않는다.
검증 종료 뒤 소유한 프로세스·컨테이너만 정리하고 사용하던 중지 VM은 다시 중지한다.

원격 관측으로 전체를 옮기려면 현재 VM service account scope/IAP/control 경로를 먼저 검증해야 한다.
Mac credentials를 복사하거나 VM scope/IAM을 자동 늘리지 않는다. 해당 예외가 있어도 Mac에서
부하를 발생시키는 것은 아니다. 현재 준비된 요청/Redis reader의 실제 원격 실행은 아직 미검증이다.

### 승인된 VM 회귀 검증 순서 — 2026-10-06

현재 사용자 수락 범위는 기존 VM 접근 복구와 아래 검증·정리다. GKE 실제 부하·이미지 push/PR/배포와
인프라 확장은 포함하지 않는다. 관리 CLI/앱 접근 제한의 재개 조건은
[실패 기록](../../docs/PHASE7_TROUBLESHOOTING.md#승인된-vm-검증-재개-시도--2026-10-06)을 따른다.

1. `ticketing-k6-load`의 현재 상태와 startup script 유무를 확인하고 최초 상태를 기록한다.
   중지 상태라면 승인 범위에서 시작한다. SSH 실패 시 원인을 분류하고 검증 단계로 넘어가지 않는다.
2. VM에서 Java 21/Python/Docker/Helm/Collector/agent의 버전·사용 권한과 CPU/메모리/디스크 여유를 확인한다.
   Docker 접근은 daemon 확인과 임시 컨테이너 실행 권한까지 확인한다. 누락 도구는 버전·공식 출처·
   checksum·디스크 영향·설정 변경 여부를 제시한 뒤 수락을 받아 준비한다. 도구가 없다는 이유로 skip을 PASS로 취급하지 않는다.
3. 보안 검토한 Git 추적 소스 snapshot의 commit ID와 전송 archive SHA-256을 기록하고 VM에서 hash를 대조한다.
   dirty 변경·개인 설정·빌드 산출물·운영 인증 자료는 포함하지 않는다. 이미 존재하는 작업 폴더는 덮어쓰지 않는다.
4. VM 전용 작업 폴더에서 `./backend/gradlew -p backend test bootJar`로 전체 backend 회귀와 현재 JAR을 검증한다.
   Testcontainers의 임시 PostgreSQL/Redis를 사용한다. 테스트 수/실패/skip과 JAR SHA-256을 기록한다.
5. 검증된 Collector binary를 `PHASE7_COLLECTOR_BIN`으로 지정하고
   `python3 -m unittest discover -s scripts/load/tests -p 'test_phase7_*.py'`를 실행한다.
   mock HTTP와 reader 회귀, 실제 Collector privacy gate의 실행 여부·실패·skip을 구별한다.
6. [서버 추적 전용 검사](../../docs/PHASE7_SERVER_TRACING.md#로컬-검증)의 검증된 agent/Collector 도구 경로와
   Java 21 경로를 지정해 `check-phase7-tracing-local.py`를 VM 내부에서 실행한다.
   여기서 local은 VM loopback과 소유한 임시 Docker DB/Redis이며 실제 dev 시스템이 아니다.
7. 실패하면 고정 code·단계·시간·원인 확정 범위와 안전한 수치만 기록하고, 해당 수정 범위의 회귀를 재실행한다.
   운영 credentials나 원시 앱/OTLP 로그를 결과로 회수하지 않는다. 전체 검증 성공 전 배포 단계로 넘어가지 않는다.
8. 소유한 프로세스/컨테이너/volume만 정리하고 잔여 여부를 확인한다. 이번 작업에서 시작한 VM은 다시 중지해 확인한다.
   사용 중이던 VM의 임의 중지나 전체 Docker prune은 하지 않는다. 실패한 검증도 정리 결과와 함께 문서에 남긴다.

이 절차의 첫 VM 전체 회귀는 [2026-10-06 검증 기록](../../docs/PHASE7_TROUBLESHOOTING.md#vm-전체-회귀지연-주입정리-완료--2026-10-06)에서 완료했다.
Docker/socket/containerd는 검증 후 중지·자동 시작 해제 상태다. 후속 VM 테스트 시 명시적으로 시작하고
종료 후 다시 중지한다. 운영 인증 환경을 전달하지 않고 전용 작업 폴더/캐시와 기존 sudo를 사용한다.
이 실행의 소스 revision과 이후 Linux tools lock/문서 커밋을 구분하며, 새 코드 변경 시 해당 범위의 회귀를 다시 수행한다.

### 기존 VM 부하 발생과 로컬 관측 분리

`run-phase7-session.py --remote-generator`는 승인된 `ticketing-k6-load`에만 연결한다.
[SSH bridge](phase7-remote-generator.py)는 IAP SSH stdin/stdout으로 관측 요청과 안전한 이벤트를 전달한다.
JWT는 암호화된 SSH stdin과 두 프로세스 메모리에서만 전달하며 VM 파일·argv·env에 저장하지 않는다.
VM에서 반복 lifecycle·중단·finally cleanup을 실행하며 CPU/RSS도 해당 VM 프로세스에서 측정한다.
GKE/SQL/Redis 읽기 관측과 인증 준비는 기존 로컬 권한으로 유지한다.
VM 서비스 계정 scope 부족 때문에 새 IAM 권한이나 scope를 추가하지 않았다.
관측 연결이 닫히면 부하를 중단하고 정리를 시도하며 검증 summary 없이 종료하면 성공으로 처리하지 않는다.
원시 SSH stderr/프로토콜 입력은 기록하지 않는다. 단계별 동일 중단/회복 gate와 사용자 검토를 유지한다.
VM은 다른 VPC이므로 공개 ingress 경로를 유지하고 위치 비교로 기록한다. 실험 종료 후 다시 중지한다.

후속 bridge는 JWT 전달 전에 원격 소스의 SHA-256 일치를 확인한다(당시 5개, burst observer 추가 후 6개). 불일치 시
`remote_source_gate_failed`로 중단하며 승인된 VM에 최신 실행기 파일을 먼저 동기화해야 한다.
검증된 hash는`remote_source_verified` 이벤트에 기록한다.
SSH stderr는 메모리에서 최대64KiB만 유지하며 `remote_transport_failed`에 returncode·고정 분류·
총 byte수/잘림 여부만 기록한다. 원문은 저장하지 않는다. 잘못된 JSON/envelope는
`remote_protocol_failed`로 남긴다. 세션 요약 없이 종료한 원격 실행은 통과로 인정하지 않는다.
이 보완은20261003T090502Z 부하 종료 후 적용했으므로 실제 run source hash와 구분한다.


### 승인된1,500 VU 후속

지원 단계에1,250/1,500을 추가했다. 세션 기본 상한은1,000으로 유지하며
이번 후속은 `--resume-reviewed --remote-generator --target-vus 1500`으로 실행한다.
1,250은1,000 성공/회복 근거가 필요하고1,500은1,250 성공/회복 근거가 필요하다.
스레드 생성 실패는 `generator_worker_start_failed`와 안전한 EAGAIN 분류로 중단·정리·summary를 남긴다.
VM 발생기 프로세스의FDsoft 한도는 `max(existing_soft, 2*VU+64)`이며
`generator_fd_budget`에 전후/하드 한도를 기록한다. 시스템/VM 설정 변경은 없고
hard 한도 부족은 `generator_fd_gate_failed`로 부하 시작 전 중단한다.

후속1,250 VU 실행은enter5초timeout2건에서중단·회복했고1,500은미실행이다.
마지막1,000이벤트만유지하는summary에서최초이벤트가제외될수있으므로
원인조사는항상전체JSONL과summary를함께읽는다. 전체로그는토큰/응답본문없이유지한다.
LB latency와클라이언트전체경과시간은같은측정구간이아니며원인판정에개별요청correlation이필요하다.


### 원인 조사용 요청 구간 로그

`transport_trace`는 숫자 시간과 고정 phase, 임의 request_id만 보관한다.
connect는 DNS/TCP(HTTPS이면 TLS 포함), send는 마지막 송신 호출, response_headers는 헤더 대기,
response_body는 제한된 본문 읽기 시간이다. 실패 phase와 이미 완료된 구간을 함께 기록한다.
enter에만 사용자와 무관한 `phase7Request` query 번호를 추가하고 성공도 `http_trace`로 기록한다.
진단 번호는 metric label로 사용하지 않는다. 실제 LB 대조는 예비 검사 후 확인한다.
타임아웃·fresh TCP·중단·finally 정리는 유지한다. 진단 부하/URL 조건 변경은 새 run에 기록한다.
도구 준비와 재시험 gate는 [트러블슈팅 후속 준비](../../docs/PHASE7_TROUBLESHOOTING.md)를 따른다.

### 수초 burst 관측

`phase7-burst-observer.py`는 부하 시작 전 초기 수집을 검증하고 JVM/GC/Hikari/Lettuce와
Linux 발생기 CPU interval·RSS·thread·FD·TCP retransmission을 목표 1초 간격으로 수집한다.
실제 간격은 collection 시간 + 1초이며 timestamp와 collection_seconds를 함께 보관한다.
서버 metric label은 모두 제거하고 명시된 숫자 metric만 합산한다(max는 최대값).
Tomcat thread metric은 현재 배포에 없어서 수집 완료로 주장하지 않는다.
VM TCP 수치는 호스트 전체 누적값이고 context switch는 main thread 기준이라 요청별 원인이 아니다.
첫 CPU interval은 비교점이 없어 null이다. 기존 발생기 포화 gate는 유지하고 interval 값은 진단 증거다.
Sampler 실패는 observation_failed 중단이며 cleanup/recovery는 기존 finally로 수행한다.
JSONL 동시 쓰기는 session lock으로 직렬화한다. 추가 수집은 부하 조건 변경으로 manifest에 기록한다.

`collect-phase7-ingress.py --diagnostics <safe-jsonl> --output <safe-json>`은
임의 진단 번호를 LB 로그와 대조한다. 원시 로그는 메모리에서만 읽고 상태/latency/번호만 저장한다.
조회 한도 도달은 불완전 결과로 실패한다. 조회 직후 unmatched는 로그 지연 가능성이 있어
원인 증거로 단정하지 않고 수집 지연 후 다시 조회한다. 실시간 누락을 요청 미도달로 표현하지 않는다.


## 서버 내부 tracing 진단 옵션

[서버 추적 준비·gate](../../docs/PHASE7_SERVER_TRACING.md)를 따른다.
`--gke-observer-config`에 `tracing_enabled: true`를 명시하면 sidecar 상태·수치형 Collector 지표·
저장 용량을 관측하고 실패 시 `observation_failed`로 종료한다. 기본은 비활성이다.
알려진 enter nonce와 traceparent ID는 같고 다른 API에는 sampled header를 붙이지 않는다.
실험 후 `collect-phase7-traces.py --pod ... --context ... --request-ids ...`로 dev 정제 파일을
메모리로 검사한 결과만 출력한다. 예상 server trace·parent 누락은 성공으로 간주하지 않는다.
export drain 후 accepted/sent/filter 수치와 대조하고 DB/Redis 계측 검증은 별도 gate다.

세션 실행에서는 `--tracing-enabled`를 함께 지정한다. 계정 생성 전에 승인된 진단 이미지/agent
설정을 확인하고 모든 단계의 GKE observer에 감시 옵션을 전달한다. 원격 발생기도 고정 tracing
실패 코드와 허용된 숫자 지표를 보존한다. 활성 profile을 선언만 하고 감시를 생략하지 않는다.

준비 중단에도 `preparation_step`, `failure_code`, 허용된 exception 종류와 검토한 runner/env 소스의
`failure_location`을 남긴다. 알 수 없는 오류 문장은 `unclassified_failure`로 처리한다.
일반 contract_error만 남은 과거 실행의 원인을 이후 재검사 성공으로 확정하지 않는다.

Collector reset 검사는 누적 span counter와 uptime에만 적용한다. RSS와 저장량 gauge 감소는
reset 근거가 아니다. LB reader는 고정 statusDetails 및 nonce별 match를 남긴다.
LB에서 backend를 선택하지 못한 요청의 서버 trace 부재를 계측 유실로 해석하지 않는다.
원래 회복 FAIL과 수정 후 별도 읽기 전용 정상 점검은 별도 기록한다.

실제 승인 tracing profile이 활성화된 Pod에서는 `--tracing-enabled` 누락을 계정 생성 전에
`tracing_observation_required`로 차단한다. 일반 무계측 baseline에서는 관측 OFF를 허용한다.


### 서버 입장 event 추가 대조

선택적 서버 진단 기능을 배포·활성화한 뒤에는
[request reader 계약](../../docs/PHASE7_SERVER_TRACING.md#2026-10-06-요청-event-reader--로컬mock-검증)에 따라
known enter nonce를 server 진입/완료/재시도 사유와 대조한다. 기능은 아직 기본 OFF·미배포이며
reader는 로컬 fixture만 검증했다. coverage 누락은 LB 선택 실패·로그 상한/rotation과 함께
판단하며 원시 로그를 Git/이슈에 저장하지 않는다. 기존 runner 실행/중단 기준은 유지한다.

### 준비 구현: 새 이미지·요청 event·Redis 숫자 관측 (2026-10-06, 미배포)

`build-phase7-observe-image.py`는 VM Linux amd64에서 검증된 bootJar/agent를 임시 context로
복사하고 승인 base digest에 `--load`로 build한다. SHA/source revision을 image label로 기록하고
컨테이너 내부 SHA를 다시 비교한다. push 옵션은 없다. Docker login은 VM 기존 identity만 사용하며
Mac credential을 복사하지 않는다. local image ID는 registry digest가 아니다.

`phase7-request-profile.json`의 image가 null인 동안 Helm request flag를 켤 수 없다.
기존 tools lock profile은 rollback용으로 유지하며 preflight가 JAR/agent SHA를 실제 컨테이너에서
확인한다. 새 profile publish/검토 후 정확한 image digest·dev·1 replica·tracing·request flag가 필요하다.
활성 dev values는 이번 준비에서 변경하지 않는다.

향후 승인된 session은 `--tracing-enabled --request-diagnostics-enabled --redis-stats-enabled`
조합을 사용한다. request flag/runtime 불일치는 계정 생성 전에 거부한다. Redis INFO 관측은 독립 opt-in이다.
runner의 enter 이벤트가 nonce와 발생기 epoch를 observer에 전달한다. read-only `kubectl logs`는
가장 오래된 미완료 요청 시작 -2초부터 겹쳐 읽고, 완전히 수집된 nonce는 pending에서 제거한다.
중복 fetch가 누적 counts를 늘리지 않으며 reader는 한 입력의 중복 BEGIN/END·schema 오류를 거부한다.

- pending 최대 8,192개, 원시 입력 2 MiB, exec/log command timeout 5초, 미완료 grace 40초.
- client timestamp가 5초 이상 미래거나 전달이 40초보다 늦으면 clock/delay gate 실패다.
  서버와 VM clock 정렬을 보장하지 않으며 두 epoch를 안전한 evidence에 함께 남긴다.
- BEGIN/END/시도 사유는 `request_server_evidence` JSONL에 nonce별 기록한다. summary에는 숫자만 남긴다.
  기존 summary last 1,000-event 한계와 전체 JSONL 스트림의 역할을 구분한다.
- truncation risk/schema/coverage/clock/pending/duplicate와 timeout/command/network 오류는
  `observer_requests_*` 고정 code로 중단한다. grace 이후 누락이나 finally 누락은 FAIL이며
  미관측을 서버 미도달로 단정하지 않는다. container log rotation·LB 거절·flag·clock을 교차 확인한다.
- 종료 시 observer final collection을 다시 실행하고 `evidence_collection` 결과를 summary에 기록한다.
  final 실패는 PASS를 거부하되 최초 stop reason과 실제 recovery 결과를 덮어쓰지 않는다.
  원격 bridge도 safe code/numeric counts만 전달하며 collector 실패가 cleanup을 대체하지 않는다.

Redis INFO server/clients/stats/cpu/commandstats/latencystats 숫자와 interval delta는
`redis_stats` allowlist로 summary에 들어간다. gauge 감소는 정상이고 counter/uptime reset,
필수 sample 누락/schema/timeout은 `observer_redis_stats_*` 고정 code다. 최초 interval은 null,
새 command의 delta와 명령 0회의 평균은 미관측이며 zero latency로 만들지 않는다.
CPU 집계·lifetime percentile은 RTT나 개별 요청의 Redis 시간과 같지 않고 Lua 내부 command는 합산하지 않는다.
INFO/exec 수집 자체의 오버헤드와 시각을 남기고 기존 15초/Cloud SQL 240초 freshness gate는 유지한다.

원시 backend 로그·INFO·stderr·OTLP·헤더·본문·JWT는 Git/summary에 저장하지 않는다.
원격 source handshake와 session ledger는 새 reader/observer 파일의 SHA도 확인한다.
검증은 VM의 mock bridge/Helm/일회용 PostgreSQL·Redis·실제 agent/Collector·새 이미지로 진행한다.
현재 구현·검증 진행과 남은 적용 gate는 [트러블슈팅](../../docs/PHASE7_TROUBLESHOOTING.md#요청-eventredis-runner-연결-준비--2026-10-06)을 따른다.

Redis command `failed_calls`의 증가만으로 요청 실패 원인을 확정하지 않는다.
INFO `errorstats`에서 허용된 고정 error prefix와 `total_error_replies` 숫자도 함께 수집한다.
원시 error 메시지와 알 수 없는 prefix 이름은 저장하지 않는다. 새로운 prefix의 delta는 이전 total error가
실제 0이었을 때만 0 baseline으로 계산한다. 그 외에는 미관측이며 `ERRORSTATS_DISABLED`는 관측 실패다.
NOSCRIPT는 script cache fallback과 교차 확인하며 정상 fallback도 실패 counter에 포함될 수 있다.
[Redis INFO 계약](https://redis.io/docs/latest/commands/info/),
[Spring Data script fallback](https://docs.spring.io/spring-data/redis/reference/redis/scripting.html)을 참고한다.

원격 bridge 회귀는 실제 subprocess/stdin 전송에서 신규 numeric allowlist와 reset 중단 code,
cleanup/recovery 및 synthetic private sentinel 비노출을 함께 확인한다. 로그 command timeout에도
pending 숫자를 보존하며 malformed trace/numeric payload는 고정 contract 실패로 처리한다.

### 사용자 수락: CI 진단 이미지 게시

VM storage-ro 차단 뒤 기존 CI WIF 경로의 진단 게시를 수락했다. 이는 Mac/VM credential 복사나 VM IAM/scope 변경의 예외가 아니다. [CI 게시 계약](../../docs/PHASE7_IMAGE_PUBLICATION.md)의 exact artifact/digest/실패/정리 gate를 따른다. 이미지 게시 성공 이후에도 활성 dev values/rollout과 idle/5 VU 도구 gate는 별도다.


## fixed-failure-v1 구현 (2026-10-12)

서버 진단 nonce의 BEGIN→FAILURE→END를 strict reader로 읽는다. FAILURE의503은 매핑 의도이며 이후 write/chain 예외로 END status0/THREW가 될 수 있다. 응답 전달 성공으로 해석하지 않는다. JWT_REVOCATION은
REDIS_TIMEOUT/REDIS_UNAVAILABLE/UNKNOWN, CONTROLLER는 REDIS_TIMEOUT/DB_TIMEOUT/
DATASTORE_TIMEOUT/UNKNOWN과 status503만 허용한다. 예외 메시지 대신 호출 지점·bounded typed
cause를 사용한다. 진단OFF/invalid nonce/context clear 후에는 nonce 로그가 없다. HTTP 응답은 유지한다.
최초 stop에는 operation/status·enter의 검증 nonce·HTTP_RESPONSE/TRANSPORT_ERROR와 UNKNOWN을
붙인다. 후속 stop_cause_corroboration은 고정 서버 증거를 연결하며 원래 reason/trigger를 수정하지 않는다.
증거가 없으면 UNKNOWN으로 남긴다. snapshot/exit UUID·원시 warning·메시지는 저장하지 않는다.
소스 구현은 현재 dev에 미배포다. VM 검증 상태는 [구현 계획](../../docs/PHASE7_DIAGNOSTIC_IMPLEMENTATION_PLAN.md)을 따른다.


## incremental-trace-v1 구현 (2026-10-12)

[점진 회수기](phase7-trace-stream.py)는 부하 시작 전 Pod UID·file device/inode·현재offset을
고정한다. 기존파일·기존 미완성 line prefix를 새run span으로 읽지 않는다. chunk/line512KiB,
회차1MiB/4초, 최종8MiB/15초, 최대300,000span·100,000nonce로 메모리·시간을 제한한다.
raw chunk/tail은 메모리 전용이며 완료 line은 기존 strict reader를 통과해야 한다.
known enter nonce/span/parent/role/start/end/duration/error만 trace_span_evidence JSONL로 flush한다.
client event보다 먼저 온 trace는 bounded memory에서 기다린다. 같은 nonce/span의 동일 중복은
제거하고 내용 충돌은 FAIL이다. child가 먼저 온 경우 최종 coverage에서 parent를 확인한다.

trace_stream_failure에는 시각·incremental/final·고정code·예외형·source file/function/line·수치를
기록한다. Pod 변경·truncate·미회수/partial rotation·counter reset·용량/읽기/로그 실패는
관측 FAIL이며 원래 부하 reason/최초 trigger를 수정하지 않는다. 정상 drained rotation은
회수된 범위의 사실이며 poll 사이 생겼다 사라진 데이터의 무손실 증명은 아니다.
최종 known nonce HTTP/parent coverage·전체 역할 HTTP/DB acquire/DB query/Redis command,
partial tail·미회수 byte·Collector accepted/sent 시작값 대비 차이를 기록한다. 숫자 차이는
nonce별 loss 증명이 아니고 SDK loss는 UNKNOWN이다. final request 실패도 trace flush를 건너뛰지 않는다.

8MiB×백업2/20MiB 위험 gate는 유지한다. 점진 읽기는 저장 공간을 비우지 않는다. read budget
초과·누락·역할 미확인은 수집 성공으로 바꾸지 않는다. 새 실제 부하 전 idle/5VU에서 overhead,
실제 rotation 명명·tool/profile source SHA·safe reader·새 로그를 별도 검증해야 한다.
VM 전체 회귀·IO/flush mock·정리는 [근거](../../docs/evidence/phase7-single-pod/diagnostic-validation-20261012/README.md)로 확인했으며 현재 dev 이미지·기존 VM 부하 runner에는 미반영이다.


## C1 numeric 관측 후보 연결 (2026-10-14)

실행 조건·schema/sequence/clock/byte limit·GC observed union·UNKNOWN·고정 오류와 finally는
[숫자 관측 계약](PHASE7_NUMERIC_RETENTION.md#c1-숫자-로그-연결runtime-후보-계약-2026-10-14)을 따른다.
`run-phase7-session.py --numeric-enabled`는 검토된 numeric profile에서만 사용한다.
tracing/request 옵션도 일치해야 하며 계정 생성 전 readiness와 stage 전 current-JVM baseline을 확인한다.
기본 OFF이며 실제 dev/VM 설치·idle·5VU는 [C 단계별 계획](../../docs/PHASE7_NUMERIC_DEV_ROLLOUT_PLAN.md)을 따른다.
모든 숫자 로그 오류는 UTC 시각·고정 code·예외 유형·허용 source 위치·중단/정리와 연결한다.
원시 stdout/stderr·JFR·JWT를 저장하지 않는다. Mac은 편집/Git/원격 제어·read-only 관측 예외만 유지한다.

## C3-A runner 배치 준비 (2026-10-15)

[배치 helper](deploy-phase7-runner.py)는 Linux VM에서 검토한 revision/archive SHA와
remote `SOURCES` 17개 manifest를 받아 동작한다. source는 archive로 고정하고 별도 manifest에
각 파일 SHA를 기록한다. helper 자체는 worker가 import하지 않아 handshake set은17개를 유지한다.

1. 기존 worker0, 같은 사용자 소유·symlink 없는 source/target/parent와 private lock을 확인한다.
2. target 바깥 `.이름.deploy.lock`의 exclusive lease를 획득한다. 새 bootstrap은 같은 파일의
   shared lease를 hello 전에 획득하고 worker 종료까지 유지한다. direct `--worker` CLI는 거부한다.
3. 소유 임시 directory에 전체 set을 복사·fsync·SHA 검증한다. 예상 밖 target 파일과 활성 worker는 거부한다.
4. `renameat2(RENAME_EXCHANGE)` 한 번으로 directory를 교환한다. filewise fallback은 없다.
   installed set과 기존 backup을 다시 검증하며 성공한 backup은0700으로 보존한다.
5. 교환 뒤 오류는 같은 inode로 역교환하고 기존 SHA를 대조한다. 복구 실패는 두 directory를 보존한다.
   cleanup 실패도 고정 code·단계·예외형·errno·UTC로 기록하고 원문 예외는 출력하지 않는다.

C3-A 검증은 **VM 소유 임시 target만** 사용한다. 실제 `/home/buschanny/phase7-capacity-runner`
교체는 C3-B 수락 뒤 실행한다. 오래된 비협조 worker도 `/proc` worker0 gate로 차단하며,
동시 작업자는 기존 CLI를 직접 시작하지 않는다. SIGKILL/VM 장애는 Python rollback이 실행되지 않을 수 있으므로
고정 manifest와 남은 directory/inode를 먼저 대조한다. crash recovery 완료를 자동 선언하지 않는다.
기존 runner는 현재 12개이므로 source 동기화 전 hello17개 일치 gate는 실패가 정상이다.

[새 dev 적용 계획](../../docs/PHASE7_NUMERIC_C3_ROLLOUT_PLAN.md)과
[복구본](../../deploy/helm/virtual-room/files/phase7-numeric-rollback.json)은 별도 GitOps 적용 경계를 따른다.

성공 뒤 C3-B의 후속 hello/runtime 검사에서 실패하면 `--target <owned-target> --restore-report <install-json>`로
같은 helper의 복구 경로를 사용한다. 기존 source subset도 복원할 수 있다. installed/backup inode와 전체 SHA,
worker0·exclusive lease가 모두 일치해야 하며 모르는 파일을 덮어쓰지 않는다. 이전 권한은 보존하고
성공 backup은0700으로 좁힌다. 복원 후 새 set은 displaced directory에 보존하며 자동 삭제/worker 시작은 없다.
이 경로도 C3-A에서는 VM 임시 target만 검증한다.

bootstrap 잠금/소유권/읽기 실패도 hello 대신 고정 `bootstrap_failed` JSON으로 전달한다.
부모는 `runner_busy`/`runner_lock_ownership`/`runner_bootstrap_failed`로 준비 단계에서 중단하고
JWT stdin을 쓰지 않는다. raw traceback/stderr를 근거에 저장하지 않는다.

## C3-B follow 수명·실패 진단 (2026-10-15)

`phase7-numeric-source.py`는 follow에만 `--request-timeout=0`을 적용한다.
snapshot/fence/서버 시계 요청은 kubectl3초·subprocess3초, sampler4초, heartbeat/flush5초를 유지한다.
진짜 EOF·권한 오류·identity 변경·sequence gap은 sticky FAIL이며 자동 reconnect하지 않는다.

`numeric_observation_failed.source_diagnostics`는 source 구성요소·phase(follow/fence/clock/snapshot/initialize/sample),
최초 failure UTC·process 종료코드(미종료/미확인은null)·소유 terminate 여부·stderr byte 수,
고정 분류와 follow/snapshot timeout·sample/heartbeat/stderr 한계를 기록한다.
stderr 분류는 `context_deadline_exceeded`, `client_timeout`, `timeout`, `forbidden`,
`unauthorized`, `connection_refused`, `tls_error`, `unclassified`만 출력한다. 분류는 원인 확정 자체가 아니며
동시에 여러 값이 가능하다. raw stderr는32KiB 한계·64byte 분류 suffix로 RAM에서만 처리하고 close에서 suffix를 제거한다.
EOF/stderr thread의 경합은 thread별50ms만 기다리며 fail을 성공으로 바꾸지 않는다.
source file/function/line은 observer의 기존 허용 위치를 따른다. 명령 인자·원문·JWT는 포함하지 않는다.
소유 finally 종료는 자연 EOF와 구분하며 최초 실패코드를 후속 cleanup 오류로 덮어쓰지 않는다.

2026-10-25 `NumericEvidence.ready()`의 `numeric_not_ready`에는 선택적인
`readiness_diagnostic`을 남긴다. 실제 판정 upper/heartbeat sequence·observed/flush/loop/고정 failure,
음수를 포함한 두 age와5000ms 한계·각 실패 조건 bool을 허용한다. 같은 upper를 만든 시계 probe가
있을 때만 실제 Pod 정수초·RPC 왕복ms·계산 upper를 함께 기록한다. 계산은 기존
`Pod초×1000+1000+int(RPC왕복ms)`이며5초 freshness/4초 sample budget·호출 횟수는 유지한다.
숫자·고정 bool·허용 failure enum만 남기고 임의 문자열/중첩 payload/nonfinite는 버린다.
이 값은 실제 시각 동기화·GC 단독 원인 증명이 아니다. bootstrap에서 heartbeat를 충분히 얻지 못한
같은 오류 경로에는 상세 readiness 값이 없을 수 있다. 과거 수치가 없는 실패는 추정치로 채우지 않는다.
실제 중단·별도 종료 점검은 [full5 근거](../../docs/evidence/phase7-single-pod/full5-numeric-stop-20261025/README.md)를 따른다.

VM 실제17개 runner 교체와 credential 없는 hello는
[C3-B 실행 계획](../../docs/PHASE7_NUMERIC_C3B_EXECUTION_PLAN.md)을 따른다.

C3-B 수락 범위의 실제17개 runner 교체·credential 없는 hello/EOF·worker0·private backup/정리는
[실제 적용 근거](../../docs/evidence/phase7-single-pod/numeric-c3b-fix-validation-20261015/README.md)에서 확인한다.
앞 C3-A 절의12개/미교체 상태는 준비 당시 근거다. 새 실행은 controller17개 SHA를 매번 재대조한다.

## Request event continuous follow — #110 (2026-10-15)

수락한 [수정 계획](../../docs/PHASE7_REQUEST_EVENT_STREAM_PLAN.md)에 따라 request 전용 source를 추가한다.
`SOURCES`는 신규 `phase7-request-source.py`를 포함한18개이며 manifest/hello는 실제 목록 전체 SHA를 검증한다.
기존17개 기록은 당시 설치 근거다. [242개 VM 회귀·실제18개 교체/hello·backup 근거](../../docs/evidence/phase7-single-pod/request-stream-validation-20261015/README.md)를 따른다.

첫 요청 전에 Pod UID/containerID/imageID/start/restart0 fence → follow 연결의 첫 byte 확인 →
동일 since-time snapshot → fence를 수행한다. snapshot은 겹치는 strict event의 일치를 확인하며
coverage는 연속 follow에서만 집계한다. 이후 snapshot의 노출 범위가 이동해도 이미 읽은 BEGIN/END는
유지한다. reconnect/Cloud Logging fallback으로 공백을 숨기지 않는다. 시작 전 범위는 UNKNOWN이다.
일반 로그 prefix/본문은 직렬화하지 않고 RAM에서 버린다. request producer sequence는 새로 가정하지 않는다.

| 예산 | 상한·실패 |
|---|---|
| finite API | kubectl3초·capture3초, Pod JSON256KiB/snapshot2MiB 초과 중단 |
| follow | request-timeout0, 연결 첫 byte4초/전체 초기화10초, 자동 재연결 없음 |
| raw/line/stderr | stdout4MiB/1초, line64KiB, stderr32KiB; 초과는 고정 코드 중단 |
| parsed queue | 32,768event; 초과/느린 consumer는 `request_event_reader_overflow` |
| pending/server nonce | 각각8,192개, BEGIN/attempt≤16/FAILURE/END 순서 검증 |
| client 재등록 탐지 | 완료 nonce131,072개·40초 보관; 초과는 명시적 실패 |
| coverage | 기존40초 유지; final 미완료도 FAIL. 서버 선도착은 bounded RAM에서 client를 기다림 |

follow/snapshot 중복은 두 스트림 사이에서 대조하고, 같은 follow의 중복 BEGIN/END·상충 event는 실패한다.
40초 내 client 등록이 없는 서버 nonce와 미대조 snapshot도 각각 실패한다. 다른 실제 enter 트래픽이
섞이면 run coverage로 가정하지 않고 중단한다. silent/EOF/partial tail/권한/identity 변경도 성공으로 처리하지 않는다.
constructor 실패·session finally에서 소유 follow를 종료하고 pipe/thread를 닫는다.

`observer_*` 실패 JSONL의 `diagnostic.request_source`는 UTC/component/phase·고정 code/class·허용
source file/function/line·exit/owned termination·stderr 고정 분류/byte수·첫/마지막 수신 epoch·queue peak·
가장 오래된 pending age·actual/limit과 설정 예산만 허용한다. 수신 epoch는 CRI 로그 timestamp나
server 발생 시각을 대신하지 않는다. argv/원문/JWT/응답 본문은 제외한다. 원래 C4 FAIL은 보존한다.
EOF는 구체적인 관측 실패이며 stderr 근거 없이 네트워크 단절의 원인을 확정하지 않는다.
EOF 이후 회복 poll은 동일 첫 실패를 유지하고 새 연결을 열지 않는다.

## JFR producer 최초 실패 보존 보완 (2026-10-15)

계약은 [수치 관측·실패 경계](PHASE7_NUMERIC_RETENTION.md#producer-실패-경계-보존)를 따른다.
최초 실패 heartbeat의 저장량 actual/limit·seq/JVM 시각·source 수신 UTC를 남긴다.
실패 직전 정상 pending prefix만 보존하고 첫 producer 원인은 후속 generic recovery/close 오류로 교체하지 않는다.

최종 evidence wrapper는 전체 FAIL과 request/trace/numeric의 독립 허용 집계를 함께 기록한다.
배포와 실제 VM runner 교체는 [JFR 보완 계획](../../docs/PHASE7_JFR_REPOSITORY_REMEDIATION_PLAN.md)의 별도 범위다.

물리 보관 probe `check-phase7-jfr-repository.py`와 `fixtures/Phase7JfrRepositoryProbe.java`는
기존 VM의 private 소유 작업 폴더에서만 실행한다. heap32MiB·SerialGC·young1MiB와 선택3 event/stack OFF의
격리된 합성 fixture이며 HTTP/GKE/DB/Redis 부하가 아니다. 60초를 넘는 idle 후 allocation burst로 chunk 경계를 만든다.
파일명/내용 대신 inode·size/mtime 합계, flush/전달 지연·CPU/heap 수치만 출력한다.
실험 종료/예산 초과/flush 지연/stream 오류에서 소유 stream을 닫고 finally로 임시 repository를 제거한다.
원시 JFR dump·chunk 내용 조회/복사/CI artifact 저장은 하지 않는다. live dev에서 이 probe를 실행하지 않는다.

## Pod 교체 전 trace 보존 후보 (2026-10-15)

[보존 계약·API/읽기 전용 CLI·receipt/실패 의미](PHASE7_TRACE_PRESERVATION.md)를 따른다.
현재 live runner의 EOF baseline/handshake/설치 source를 바꾸지 않는 별도 도구다.
0-offset 정제 prefix·byte/hash/nonce·counter/Collector lifecycle·fsync/reopen을 검증하고,
독립 manifest SHA receipt 없이 디스크의 PASS 파일만 재사용하지 않는다.
lazy counter 미노출은 UNKNOWN이며 raw 자료/파일 삭제·Pod 교체·자동 rollout을 하지 않는다.

2026-10-16 후속 후보는 [pinned conditional-series 계약](PHASE7_TRACE_PRESERVATION.md#pinned-conditional-series-후보-2026-10-16)을 따른다.
같은 image/config의 VM 성공·쓰기 실패·재시작을 대조하고, 검증한 provenance/건수 대조가 있는 failed 단독 미노출만
별도 조건부 판정으로 기록한다. raw counter는 null을 유지하며 원래 FAIL은 바꾸지 않는다. 실제 GKE 재실행/적용은 별도다.

## 배포 전 영수증 guard 후보 (2026-10-16)

[PreSync·fresh receipt/target·CI·profile3/rollback 후보](PHASE7_ROLLOUT_GUARD.md)를 구현했다.
기본 OFF이며 실제 guard 이미지 build/게시·AppProject/RBAC/Pod 적용·부하는 별도 gate다.
보존 snapshot PASS와 실제 rollout 강제/원자성 보장을 구분한다. #108은 Open으로 유지한다.
