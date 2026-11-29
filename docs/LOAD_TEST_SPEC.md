# Load Test Specification — 콘서트 티켓팅 시스템

## 현재 AWS 기준

이전에는 GCP에서 구현과 운영 검증을 수행했고 2026-11-17 사용자 확인에 따라 현재 작업 기준을 AWS로 전환했다.
실제 AWS EC2 상태, EKS 준비와 미실행 범위, 현재 자동화는 [클라우드 전환 기준](CLOUD_TRANSITION.md)을 따른다.
아래 GCP VM, GKE, Cloud SQL, Memorystore와 당시 운영 명령, 수치는 이전 설계와 검증 기록으로 보존한다.
이를 AWS 배포 완료나 현재 실행 지시로 해석하지 않는다.

격리 테스트 EC2의 대상 검사와 승인 후 5 VU 진입 기준은 [테스트 EC2 실행 절차](AWS_EC2_TEST_RUNBOOK.md#부하-사전-점검과-종료)를 따른다.

## 이전 설계와 실행 기록

> 현재 상태 (2026-10-03): [Phase 6 단일 backend GKE dev baseline](PHASE6_EXIT_CRITERIA.md) 완료.
> 실제 앱은 Cloud SQL/Memorystore와 연결되며 Argo CD의 develop 전환 기록은 [배포 브랜치 기준](DEPLOYMENT_BRANCHES.md)을 따른다.
> 아래 VM 흐름은 과거 배포 흐름, MSA/prod 구조는 목표 설계다. 이미지 태그 승격은 Helm values PR이 별도로 필요하다.
> 다음은 [Phase 7 단일 Pod 한계 측정 → 안전한 확장 비교](PHASE7_SINGLE_POD_CAPACITY.md).

> 목적: Phase별 문제와 해결 효과를 같은 시나리오로 재현하고 기록한다.
> 도구: HTTP/snapshot fallback은 k6, SSE 연결·이벤트 lifecycle은 Gatling Java DSL.

---

## 목표

- 트래픽 폭주 상황에서 발생하는 문제를 의도적으로 재현한다.
- 각 Phase의 개선 효과를 RPS, latency, error rate, booking correctness로 비교한다.
- 면접에서 "왜 락/Redis/대기열/관측성을 도입했는가"를 수치로 설명한다.

---

## 공통 측정 기준

| 항목 | 설명 |
|------|------|
| RPS | 초당 요청 수 |
| p50/p95/p99 latency | 응답 시간 |
| error rate | 4xx/5xx 비율 |
| booking success | 예매 성공 수 |
| duplicate booking | 같은 좌석 중복 예매 수 |
| negative inventory | 잔여 좌석 음수 발생 여부 |
| DB pool active/pending | DB 커넥션 풀 사용량 |
| Redis latency | Redis 도입 후 명령 지연 |
| queue wait time | 대기실 도입 후 예상/실제 대기 시간 |

---

## 시나리오

### Scenario A — 단일 좌석 동시 예매

| 항목 | 값 |
|------|----|
| 목적 | 중복 예매/재고 음수 재현 |
| 사용자 수 | 500 VU |
| 대상 | 같은 concertId + seatId |
| 기대 문제 | Phase 1에서 중복 예매 또는 충돌 |

### Scenario B — 콘서트 전체 좌석 예매

| 항목 | 값 |
|------|----|
| 목적 | DB connection pool 고갈 재현 |
| 사용자 수 | 1,000 VU |
| 대상 | 같은 concertId의 여러 좌석 |
| 기대 문제 | Phase 1~2에서 latency 급증 |

### Scenario C — 대기실 진입

| 항목 | 값 |
|------|----|
| 목적 | Queue admission control 검증 |
| 사용자 수 | 3,000 VU |
| 대상 | `/queue/enter`, `/queue/status`, `/bookings` |
| 기대 결과 | 429/WAITING 응답 증가, backend 5xx 억제 |

### Scenario D — Spike Test

| 항목 | 값 |
|------|----|
| 목적 | micro-burst 흡수 능력 확인 |
| 패턴 | 1분 내 0 → 3,000 VU → 0 |
| 기대 결과 | 대기열 증가 후 admit rate에 따라 안정적 감소 |

---

## Phase별 테스트 계획

| Phase | 테스트 | 기대되는 관찰 |
|-------|--------|---------------|
| Phase 1 | Scenario A/B | 재고 음수, 중복 예매, DB pool 고갈 |
| Phase 2 | Scenario A/B | 정합성 개선, lock wait과 p95 latency 증가 |
| Phase 3 | Scenario B | DB 부하 감소, Redis/애플리케이션 병목 등장 |
| Phase 4 | Scenario C/D | 5xx 감소, 대기열 증가, wait time 발생 |
| Phase 5 | 모든 시나리오 | Grafana로 병목과 개선 효과 비교 |
| Phase 6 | GKE 환경 재실행 | HPA/Cluster Autoscaler 동작 확인 |
| Phase 7 | autoscaling 비교 | queue + autoscaling 조합 효과 확인 |

---

## 결과 기록 템플릿

`docs/ROADMAP.md`의 "부하 테스트 결과 기록" 테이블에도 요약을 남긴다. Phase 4 Queue 실행의 상세 원인 분석과 재검증 이력은 `docs/PHASE4_LOAD_TEST_TROUBLESHOOTING.md`에 누적한다.

```md
## {Phase} - {Scenario}

| 항목 | 결과 |
|------|------|
| 날짜 | YYYY-MM-DD |
| 환경 | local / docker-compose / GKE dev |
| VU | 500 |
| duration | 5m |
| RPS | - |
| p95 latency | - |
| error rate | - |
| booking success | - |
| duplicate booking | - |
| negative inventory | - |
| 주요 병목 | - |
| 다음 조치 | - |
```

---

## k6 스크립트 위치

```
scripts/load/
├── phase1-smoke.js
├── phase1-single-seat-smoke.js
├── phase1-single-seat.js          # Scenario A: 500 VU 같은 좌석 동시 예매
├── phase1-concert-booking.js      # Scenario B: 1,000 VU 콘서트 좌석 분산 예매
├── phase2-seat-lock-smoke.js      # Phase 2: 좌석 락 smoke 검증
├── phase4-queue-enter.js          # Phase 4 L3: queue admission lifecycle
├── phase4-queue-admission-only.js # Phase 4 L3: pre-authenticated queue-only lifecycle
├── seed-phase4-queue-users.sh     # L3 전용 계정 사전 생성
└── prepare-phase4-queue-tokens.sh # Gatling/k6 feeder용 임시 JWT CSV 생성
```

SSE 부하 테스트 소스와 실행 절차는 `load/gatling/`에 둔다. 이 모듈은 backend Gradle
프로젝트와 분리되어 있으므로 Spring 단위/통합 테스트에 포함되지 않는다.

### SSE 부하 도구 선택

| 선택지 | 판단 | 결정 근거 |
|---|---|---|
| k6 | HTTP/snapshot fallback과 로그인 보호 부하에 유지 | 현재 스크립트·지표·VM 실행 절차가 갖춰져 있고, 단발 HTTP 요청의 p95/p99와 오류율 비교에 적합하다. 다만 이 Phase의 핵심인 장시간 SSE 연결과 특정 이벤트 수신 검증은 주 목적이 아니다. |
| Gatling Java DSL | **SSE lifecycle 부하 도구로 채택** | `Sse` 연결, 이벤트 check, `await(READY)`, close를 시나리오 단계로 모델링할 수 있다. 따라서 연결 직후 상태 이벤트와 이후 READY 전환을 구분해 검증하고, 이벤트 대기 시간·실패를 HTML report에서 확인할 수 있다. Java 21/Gradle 기반 백엔드와도 같은 생태계다. |
| 브라우저 E2E | 기능 회귀 검증에 유지 | 실제 EventSource·화면 전환 검증에는 필요하지만, 수백 개 지속 연결을 만드는 부하 생성기 역할에는 비용과 제어 측면에서 적합하지 않다. |
| Locust 등 별도 HTTP 도구 | 이번 범위에서는 미도입 | 새 런타임과 운영 절차를 추가하면서 얻는 이점이 Gatling의 SSE DSL 대비 작다. 필요 시 Python 기반 사용자 행동 모델링이 중요해지는 시점에 재검토한다. |

결론적으로 Phase 4는 **k6(L3a: HTTP/snapshot) + Gatling(L3b: SSE lifecycle) + 기존 E2E(브라우저 동작)**로 역할을 나눈다. 같은 부하 생성 VM에서 순차 실행하며, 두 도구를 동시에 실행해 결과를 섞지 않는다.

### Phase 2 착수용 실행 예시

Phase 2는 백엔드 락 구현 전/후에 동일 스크립트를 재사용해 정합성과 지연시간 trade-off를 비교한다.

```bash
# Scenario A — 단일 좌석 동시 예매
BASE_URL=http://localhost:8080 VUS=500 DURATION=1m CONCERT_ID=1 SEAT_ID=1 \
  k6 run scripts/load/phase1-single-seat.js

# Scenario B — 콘서트 전체 좌석 분산 예매
BASE_URL=http://localhost:8080 VUS=1000 DURATION=2m CONCERT_ID=1 SEAT_START_ID=1 SEAT_COUNT=12 \
  k6 run scripts/load/phase1-concert-booking.js
```


---

## 검증 전략 — k6 / Load / Observability

이 섹션은 부하 테스트가 단순 실행 로그가 아니라 Phase별 개선 효과를 검증하는 회귀 체크로 남도록 하는 최소 전략이다.

### 실행 레벨

| 레벨 | 목적 | 대상 스크립트 | 기본 명령 | 통과 기준 |
|------|------|---------------|-----------|-----------|
| L0 Smoke | 배포/readiness 확인 | `phase1-smoke.js` | `BASE_URL=<url> VUS=5 DURATION=30s k6 run scripts/load/phase1-smoke.js` | `http_req_failed<5%`, p95 `<2s` |
| L1 Single-seat correctness | 같은 좌석 중복 예매 회귀 확인 | `phase1-single-seat-smoke.js`, `phase1-single-seat.js` | `CONCERT_ID=1 SEAT_ID=1 k6 run ...` | 성공 예매 `<=1`, unexpected `0` 또는 분류된 pressure 응답만 허용 |
| L2 Concert-wide pressure | 좌석 분산 예매에서 DB pool/latency 병목 확인 | `phase1-concert-booking.js` | `SEAT_START_ID=1 SEAT_COUNT=12 k6 run ...` | p95/5xx/409/DB pool 지표가 결과표에 기록됨 |
| L3a Queue HTTP admission | 로그인 보호와 snapshot fallback 압력 제어 확인 | `phase4-queue-enter.js`, `phase4-queue-admission-only.js` | 아래 Phase 4 실행 절차 | backend 5xx 억제, queue wait/admit 지표 기록 |
| L3b Queue SSE lifecycle | 사전 인증된 사용자가 SSE 연결을 유지하고 READY 이벤트를 받는지 확인 | `load/gatling/QueueSseAdmissionSimulation` | `load/gatling/README.md` | enter/SSE READY/exit 각각 실패 0건, waiting·active 잔존 0 |
| L4 Spike | micro-burst 흡수와 회복 시간 확인 | `phase4-queue-spike.js` | L3 결과 기록 후 작성·실행 | backlog 증가 후 admit rate에 따라 감소, pod restart 없음 |

> Phase 4 L3a 100 VU end-to-end smoke는 통과했다. 내부망 500 VU 전체 admission 경로는 초기 HikariCP/Redis timeout을 재현했지만, login bulkhead 적용 후 의도된 429로 제어되어 `http_req_failed=0%`, HTTP p99 1.8s, backend Redis/Hikari 오류 0을 확인했다. 이 시나리오는 인증 overload 보호를 검증한 것이다. snapshot fallback은 k6로 유지하고, 실제 EventSource 경로의 지속 연결·READY 전달은 Gatling L3b로 별도 검증한다. 상세 이력은 `docs/PHASE4_LOAD_TEST_TROUBLESHOOTING.md`와 `load/gatling/README.md`를 참조한다.

### Phase 4 L3 실행 절차 — Dev VM 배포 후 수동 실행

이 절차는 실제 Dev VM에 배포된 develop 버전을 대상으로 한다. 스크립트 작성·문법 검증 단계에서는 실행하지 않으며, 테스트용 콘서트과 전용 계정을 사용한다.

1. Dev VM 배포 완료 후 `/actuator/health`가 `200`인지 확인한다.
2. 부하를 주려는 콘서트 ID를 정한다. 예매 API는 호출하지 않으므로 좌석 seed는 필요하지 않다.
3. k6 VU 수와 같은 수의 계정을 사전 생성한다. 계정 생성 자체는 대기열 측정에서 제외한다. 전용 테스트 비밀번호는 Git·문서·shell history에 쓰지 말고 현재 shell 환경에서만 설정한다.

```bash
read -r -s -p 'Load-test credential: ' LOAD_TEST_CREDENTIAL
export LOAD_TEST_CREDENTIAL
printf '\n'

BASE_URL=http://localhost:8080 \
RUN_ID=20260817-l3 \
USER_COUNT=100 \
bash scripts/load/seed-phase4-queue-users.sh
```

4. `phase4-queue-admission-only.js`를 사용할 경우 JWT CSV를 별도 준비한다. 이는 대기열 지표에서 BCrypt 로그인 준비 시간과 연결 hang을 제외하기 위한 절차다. CSV에는 bearer token이 있으므로 테스트가 끝나면 삭제한다.

```bash
BASE_URL=http://localhost:8080 \
RUN_ID=20260817-l3 \
USER_COUNT=100 \
OUTPUT_FILE=$HOME/tokens-20260817-l3.csv \
bash scripts/load/prepare-phase4-queue-tokens.sh
```

5. 100 VU smoke를 먼저 실행한다. `READY`가 된 사용자는 스크립트가 `POST /api/queue/exit`으로 slot을 즉시 반납하므로, 이후 대기자도 admission rate 검증에 참여한다.

```bash
BASE_URL=http://localhost:8080 \
CONCERT_ID=1 \
RUN_ID=20260817-l3 \
VUS=100 \
MAX_WAIT_SECONDS=180 \
k6 run scripts/load/phase4-queue-enter.js
```

로그인 보호까지 포함한 시나리오는 위의 `phase4-queue-enter.js`를 사용한다. 반대로 대기열 자체의 REST lifecycle만 측정할 때는 준비한 CSV를 아래처럼 입력한다.

```bash
BASE_URL=http://localhost:8080 \
CONCERT_ID=1 \
RUN_ID=20260817-l3 \
VUS=100 \
TOKEN_FILE=$HOME/tokens-20260817-l3.csv \
MAX_WAIT_SECONDS=180 \
k6 run scripts/load/phase4-queue-admission-only.js
```

6. smoke가 통과한 뒤 500 VU, 마지막으로 목표 3,000 VU로 올린다. 3,000 VU는 기본 admission rate 5명/초에서 마지막 사용자의 READY까지 약 10분이 걸리므로 `MAX_WAIT_SECONDS=720` 이상으로 설정한다.

```bash
BASE_URL=http://localhost:8080 \
CONCERT_ID=1 \
RUN_ID=20260817-l3-3000 \
VUS=3000 \
MAX_WAIT_SECONDS=720 \
k6 run scripts/load/phase4-queue-enter.js

unset LOAD_TEST_CREDENTIAL
```

7. 기본 App VM 경량 환경에서는 k6 summary와 아래 VM 스냅샷을 함께 기록한다. 별도 관측성 환경이 연결된 경우에는 `scripts/load/run-with-observability.sh`로 같은 명령을 감싸고, 같은 시간대의 429/5xx, queue wait/admit rate, DB·Redis 지표를 추가한다.

```bash
free -h
sudo docker stats --no-stream
sudo docker logs --since 10m ticketing-backend
```

`RUN_ID`마다 계정 namespace가 분리된다. 같은 `RUN_ID`로 seed를 재실행하면 이미 존재하는 계정의 `409`를 정상으로 처리하므로, 중단된 준비를 안전하게 이어갈 수 있다.

### 표준 실행 순서

1. 테스트 시작 전 `/actuator/health`에서 `status=UP`, DB/Redis readiness를 확인한다.
2. 같은 배포 버전과 같은 seed 데이터로 L0 → L1 → L2를 순서대로 실행한다.
3. 각 실행은 k6 summary와 관측성 스냅샷을 같은 타임윈도우로 남긴다.
4. Phase 개선 작업 전/후는 동일한 `BASE_URL`, `VUS`, `DURATION`, `CONCERT_ID`, `SEAT_*` 파라미터를 사용한다.
5. 실패한 테스트도 삭제하지 않고 "재현된 병목"으로 결과표에 기록한다.

### 필수 산출물

| 산출물 | 저장/기록 위치 | 내용 |
|--------|----------------|------|
| k6 console summary | PR 또는 작업 로그 | checks, thresholds, `http_req_duration`, `http_req_failed`, custom counter |
| 결과 요약 | 이 문서의 실행 결과 기록 + `docs/ROADMAP.md` 요약 | 날짜, 환경, VU, duration, RPS, p95, error rate, 성공/충돌/예상외 응답 |
| 관측성/VM 스냅샷 | 기본 환경: `free -h`, `docker stats`, backend logs. 관측성 연결 환경: Grafana/Prometheus 링크 또는 캡처 | `http.server.requests`, p95, 5xx/429, HikariCP active/pending, Redis latency |
| 정합성 확인 | DB/API 사후 확인 | booked count, duplicate booking, negative inventory 여부 |

### Regression Gate

Phase별 변경은 아래 조건을 만족해야 완료로 본다.

- L0 smoke 통과 후에만 L1/L2 수치를 비교한다.
- Single-seat 시나리오는 성공 예매가 1건을 초과하면 회귀로 처리한다.
- Concert-wide 시나리오는 5xx가 증가한 경우 HikariCP active/pending, DB CPU, 애플리케이션 로그를 함께 첨부한다.
- Queue 도입 후에는 5xx 감소와 429/WAITING 증가를 함께 확인해야 하며, 429만 증가하고 active session/admit rate가 기록되지 않으면 불완전한 검증으로 처리한다.
- p95 latency 개선/악화 판단은 k6 단독 수치가 아니라 같은 타임윈도우의 DB/Redis/queue 지표와 함께 해석한다.


## 실행 결과 기록

### Phase 1 Smoke — VM Baseline

| 항목 | 결과 |
|------|------|
| 날짜 | 2026-07-07 |
| 환경 | GCE VM baseline (`e2-micro`, Docker Compose) |
| 대상 | `/actuator/health`, `/api/concerts`, `/api/concerts/1/seats` |
| VU | 5 |
| duration | 30s |
| 총 요청 | 369 |
| RPS | 11.87 req/s |
| p95 latency | 199.62ms |
| error rate | 0% |
| 결과 | 배포 상태 정상, 짧은 공개 API smoke 통과 |

### Phase 1 Single Seat Smoke — VM Baseline

| 항목 | 결과 |
|------|------|
| 날짜 | 2026-07-07 |
| 환경 | GCE VM baseline (`e2-micro`, Docker Compose) |
| 대상 | `POST /api/bookings` (`concertId=1`, `seatId=1`) |
| VU | 10 |
| duration | 10s |
| 총 요청 | 91 |
| RPS | 8.17 req/s |
| p95 latency | 935.99ms |
| booking success | 1 |
| booking conflict | 89 |
| unexpected error | 0 |
| 테스트 후 상태 | `availableSeats=11`, seat `1=SOLD`, 예매 내역 1건 |
| 주요 관찰 | 같은 좌석 동시 예매는 1건만 성공하고 나머지는 409로 정리됨. 짧은 smoke에서는 중복 예매/음수 재고는 재현되지 않음 |
| 다음 조치 | 좌석 분산/동시성 증가 시나리오로 DB pool, latency, 재고 정합성 관찰 |


### Phase 2 Local Gate — Seat Lock Readiness

| 항목 | 결과 |
|------|------|
| 날짜 | 2026-07-13 |
| 환경 | local validation gate |
| 명령 | `scripts/test/phase1-phase2-gate.sh` |
| backend test | 11 tests, failures 0, errors 0 |
| k6 inspect | 5 scripts PASS |
| 검증 범위 | 콘서트 좌석 생성/조회 서비스, 좌석 잠금 서비스, 예매 생성/충돌 처리, Phase 1/2 k6 script syntax/threshold |
| 주요 조치 | 외부 PostgreSQL 의존 `@SpringBootTest`를 순수 loadability 테스트로 축소하고 도메인 단위 테스트로 분리 |
| 남은 작업 | GCP dev VM 배포 후 500/1000 VU Scenario A/B 실측 |

### Phase 5 Metric Contract — Dev VM Load Validation

| 항목 | 결과 |
|------|------|
| 날짜 | 2026-09-01 |
| application revision | merge `ba9596a`, backend image `develop-ba9596a` |
| 환경 | App VM `ticketing-vm-baseline-app` (`e2-micro`) + load VM `ticketing-k6-load` (`e2-standard-2`), 같은 VPC 내부 IP |
| 관측 방식 | App VM 경량 구성을 유지하고 Actuator Prometheus metric, `free -h`, `docker stats`, backend log, DB/Redis 사후 상태를 수집 |
| 배포 관찰 | image build/push와 container 배포는 성공했으나 backend cold start가 smoke 제한 150초를 초과해 workflow는 실패로 종료. 이후 동일 container의 health/readiness는 UP |
| L0 smoke | 5 VU, 30초, 420 requests, `http_req_failed=0%`, p95 22.24ms, 840/840 checks 성공 |
| L1 single seat | 10 VU, 10초, booking 1건/409 충돌 99건/예상외 0건, p95 342.67ms. 한 좌석 중복 예매 없음 |
| L2 concert wide | 1,000 VU, 2분, 20,330 requests, 150.51 req/s, booking 6건/409 충돌 20,322건/예상외·5xx 0건. p95 19.38초로 15초 기준 실패 |
| L2 resource/recovery | 부하 중 backend/DB CPU 포화 및 health 10초 timeout 재현. OOM/restart/error log는 0이고 부하 종료 후 첫 확인에서 health UP |
| L3 login 포함 | 100 VU 중 login bulkhead가 92건을 의도된 429로 제한. 통과한 8명은 enter/READY/exit 완료, HTTP 실패 0%, p95 780.07ms |
| L3 admission-only | 사전 JWT 100 VU 모두 enter/READY/exit, timeout·unexpected 0, queue API p95 1.44초, READY p95 21.03초 |
| metric contract | 최종 `booking_attempt_total=20428`, `booking_success_total=7`, `booking_conflict_total{reason="reservation_unavailable"}=20421`, `queue_enter_total=108`, `queue_admit_total=108`, `queue_exit_total=108` 확인 |
| queue cleanup | waiting/active/session/token/user Redis key 모두 0, queue gauge도 waiting/active 0으로 복귀 |
| 정합성 차단 이슈 | booking과 distinct sold seat는 콘서트 1에서 1/1, 콘서트 2에서 6/6으로 일치. 그러나 seed는 실제 seat row가 6개인데 `total_seats/available_seats=12`이고, 동시 예매 후 concert 2 `available_seats=10`으로 6건 중 2건만 감소해 concurrent lost update가 확인됨 |
| Phase 5 판정 | metric/queue contract는 동작하지만 L2 p95 기준 실패와 `available_seats` 집계 유실이 있어 완료 gate 보류. Grafana dashboard 캡처도 별도 관측 환경 또는 GKE에서 보강 필요 |
| 후속 보완 | concert SQL 원자 증감, 취소 booking 잠금, Flyway V3 seat 기반 집계 보정, 예매/취소 6-thread 통합 테스트를 구현했다. 이후 `develop-5e3c616`, `develop-0046bd3` 재검증 결과는 아래 표에 기록했다. |

L1/L2 스크립트는 전역 expected-status 목록에서 setup 단계의 정상 `200`을 제외해 `http_req_failed`를 잘못 올리고 있었다. 이후 `200`을 포함하도록 수정했으며, 위 L1 정합성 판정은 booking custom counter를 기준으로 기록한다. L2는 보정된 스크립트로 실행했다.

### Phase 5 inventory fix 재검증

| 항목 | 결과 |
|------|------|
| 날짜/revision | 2026-09-01, merge `5e3c616`, image `develop-5e3c616` |
| 초기화 | PostgreSQL volume reset 후 Flyway V1~V3 적용. Redis volume은 기존 상태가 남아 첫 L1이 803건 모두 409였고, `DBSIZE=8` 확인 후 `FLUSHDB`하여 유효 측정을 다시 시작 |
| V3 seed 검증 | 두 콘서트 모두 실제 seat row 6, `total_seats=6`, `available_seats=6`, `AVAILABLE`로 일치 |
| L0 | 5 VU, 30초, 435 requests, 실패 0%, p95 34.89ms, checks 870/870 |
| L1 clean rerun | 10 VU, 10초, booking 1, 409 conflict 873, unexpected 0, p95 30.3ms |
| L2 | 1,000 VU, 2분, 19,759 HTTP requests, 144.98 req/s, booking 6, 409 conflict 19,745, 503 5, filter 500 1, p95 19.9초 |
| 좌석 정합성 | concert 2 booking 6 = SOLD seat 6, `available_seats=0`, `SOLD_OUT`. 원자 증감 수정 효과 확인 |
| timeout 추적 | Redis seat acquire timeout 5건은 의도된 503. JWT revoke `HASKEY` timeout 1건은 controller advice 이전 filter에서 빠져 500·`uri=UNKNOWN`으로 기록 |
| 안정성/회복 | backend restart 0, OOM false. 종료 후 5 VU recovery smoke 150 requests, 실패 0%, p95 97.29ms |
| 판정 | 이 revision에서 inventory blocker는 해소했으나 e2-micro L2 p95 15초 기준은 실패했다. JWT filter 500과 clean reset Redis 누락은 후속 `develop-0046bd3` 재검증에서 보완 완료했다. |

후속 구현은 JWT revocation Redis 장애를 filter에서 fail-closed 503으로 직접 반환하고, 불확실한 seat acquire timeout을 요청별 owner 값으로 비교 삭제하며, `reset_dev_data`가 PostgreSQL·Redis volume을 함께 재생성하도록 구성한다. cleanup 명령도 실패하면 pending key의 90초 TTL이 최종 안전장치다.

### Phase 5 Redis timeout cleanup 재검증

| 항목 | 결과 |
|------|------|
| 날짜/revision | 2026-09-03, merge `0046bd3`, image `develop-0046bd3` |
| 초기화/배포 | `reset_dev_data=true` 배포 성공. PostgreSQL·Redis volume을 함께 재생성했고 Flyway V1~V3 적용 뒤 Redis `DBSIZE=0` 확인 |
| L0 | 5 VU, 30초, 435 requests, 실패 0%, p95 43.8ms, checks 870/870 |
| L1 clean rerun | 10 VU, 10초, booking 1, 409 conflict 780, unexpected 0, p95 51.3ms |
| L2 | 1,000 VU, 2분, 11,381 iterations / 11,383 HTTP requests, 80.25 req/s, booking 6, 409 conflict 11,353, 503 22, 500 0, p95 24.4초 |
| timeout 분류 | JWT revoke lookup 18건, queue availability 조회 2건, seat acquire 2건. 모두 오류 본문·원시 stack trace 없이 503으로 반환됐다. JWT filter 경로는 `Retry-After`를 포함한 fail-closed 응답이다. |
| Redis 보상 | seat acquire 불확실 상태 2건은 owner 비교 삭제를 시도해 `uncertain_absent=2`, `cleanup_failed=0`으로 종료. 종료 시 확정 reservation key 7개만 존재하고 `PENDING` key는 0개였다. |
| 정합성/회복 | concert 2는 booking 6 = SOLD seat 6 = available 0 = `SOLD_OUT`; backend restart 0, OOM false. 부하 뒤 L0 recovery 5 VU/10초 150 requests, 실패 0%, p95 145.83ms. |
| 판정 | 예외 처리·Redis cleanup·재고 정합성 gate 통과. e2-micro에서 Redis round-trip이 누적되는 1,000 VU 용량 기준은 p95 15초를 넘었으므로 GKE의 관리형 Redis·다중 Pod·HPA 환경에서 capacity gate를 재측정한다. |

---

## 합격 기준 초안

| 단계 | 기준 |
|------|------|
| Phase 1 | 문제가 재현되고 로그/지표로 설명 가능 |
| Phase 2 | 중복 예매가 사라지고 latency trade-off 설명 가능 |
| Phase 3 | DB 부하 감소와 Redis 도입 이유 설명 가능 |
| Phase 4 | backend 5xx를 억제하면서 대기열로 트래픽 제어 |
| Phase 5 | Grafana 대시보드로 Phase별 차이 확인 가능 |
| Phase 6~7 | GKE에서 HPA/Cluster Autoscaler와 admission control 관계 설명 가능 |
