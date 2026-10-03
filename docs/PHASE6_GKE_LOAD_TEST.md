# Phase 6 — GKE 기준 부하 테스트 기록

> 최초 실행: 2026-09-21 / 최근 갱신: 2026-10-03 (KST)
> 대상: 개발 GKE `virtual-room-dev` / 외부 Ingress `http://136.69.111.25`  
> 도구: k6 v2.0.0, 로컬 Mac에서 공개 Load Balancer를 경유해 실행

## 1. 목적과 범위

이번 기록은 **GKE에 배포된 현재 구조가 외부 요청을 정상 처리하는지 확인하는 baseline**이다.
백엔드 1 Pod, 프런트엔드 1 Pod, 노드 1대, Cloud SQL 개발 인스턴스와 Memorystore Basic으로 구성된
학습용 개발 환경이므로, 이 결과를 서비스의 최대 동시 처리 용량으로 해석하면 안 된다.

- 포함: Actuator health, 콘서트 목록·좌석 조회, 로그인, 대기열 입장·상태 조회·퇴장
- 제외: 예약 생성·결제·좌석 점유. 실제 재고를 바꾸는 요청이므로 별도 격리 데이터에서 수행한다.
- 관측 위치: 외부 클라이언트 → GKE Ingress → Service/NEG → Pod. 따라서 클라이언트 인터넷 지연도 포함된다.

## 2. 실행 전 상태

| 항목 | 상태 |
| --- | --- |
| Argo CD Application `virtual-room-dev` | `Synced`, `Healthy` |
| backend / frontend | 각각 1/1 Pod Running, restart 0 |
| backend 유휴 리소스 | CPU 10m, 메모리 360Mi |
| node 유휴 리소스 | CPU 6%, 메모리 40% |

명령어:

```bash
kubectl -n argocd get applications.argoproj.io virtual-room-dev
kubectl -n virtual-room-dev get deploy,pods
kubectl -n virtual-room-dev top pods
kubectl top nodes
```

## 3. 결과

### L0 — 공개 읽기 smoke

조건: 5 VU, 25초, `health → concerts → seats` 반복.

```bash
BASE_URL=http://136.69.111.25 VUS=5 DURATION=25s \
  k6 run scripts/load/phase1-smoke.js
```

| 지표 | 결과 | 기준 |
| --- | ---: | --- |
| HTTP 요청 | 360 (14.20 req/s) | 참고값 |
| HTTP 실패율 | 0.00% | < 5% |
| HTTP 응답 p95 | 23.95ms | < 2초 |
| 검증(check) | 720 / 720 성공 | 모두 성공 |
| backend (직후) | CPU 11m, 메모리 370Mi | Pod 재시작·오류 로그 없음 |
| node (직후) | CPU 9%, 메모리 40% | 안정 |

판정: **통과.** 다만 낮은 동시성의 연결·기능 baseline일 뿐, 백엔드 1 Pod의 상한을 의미하지 않는다.

### L3a — 대기열 생명주기 baseline

조건: 매 VU 전용 계정 1개, 5 VU, 로그인 → availability → queue enter → snapshot → READY → exit.
테스트 계정 비밀번호는 실행 순간 생성했고, 저장소·명령 결과·문서에 기록하지 않았다.

```bash
run_id=gke-YYYYMMDD-01
load_credential=$(openssl rand -base64 36 | tr -d '\n' | tr '+/' 'AZ')
export BASE_URL=http://136.69.111.25 RUN_ID="$run_id" USER_COUNT=5
export LOAD_TEST_CREDENTIAL="$load_credential"

# 이 파일은 현재 실행 비트가 없으므로 bash로 실행한다.
bash scripts/load/seed-phase4-queue-users.sh
VUS=5 MAX_WAIT_SECONDS=60 POLL_INTERVAL_SECONDS=2 \
  k6 run scripts/load/phase4-queue-enter.js
```

| 지표 | 결과 |
| --- | ---: |
| HTTP 요청 | 31 |
| HTTP 실패율 | 0.00% |
| 모든 check | 31 / 31 성공 |
| 대기열 입장 / READY / 퇴장 | 5 / 5 / 5 |
| READY까지 p95 | 1.29초 |
| availability 429 | 4회 (동시 요청에 대한 의도된 보호 제한) |
| 예기치 않은 대기열 결과 | 0 |

판정: **통과.** 보호 제한(429)을 정상 결과로 처리하면서 각 세션이 종료되어 다음 실행에 대기열을 남기지 않았다.
시드 계정 `queue-load-gke-20260921-02-*@load.test` 5개는 개발 DB에 남아 있으므로, 다음 실행 전에
같은 `RUN_ID`를 재사용하지 않거나 테스트 데이터 정리 절차를 수행한다.

### L3b — 20 VU 로그인 ramp 및 대기열

실행일: 2026-09-22 (KST). 한 번에 로그인하면 인증 제한만 측정하게 되므로, 각 VU의 로그인 시작을 0.25초씩
간격으로 벌렸다. 이것은 20명 동시 로그인 spike가 아니라, **인증 보호를 유지한 20명 대기열 유입 ramp**다.

```bash
run_id=gke-20260922-02
load_credential=$(openssl rand -base64 36 | tr -d '\n' | tr '+/' 'AZ')
export BASE_URL=http://136.69.111.25 RUN_ID="$run_id" USER_COUNT=20
export LOAD_TEST_CREDENTIAL="$load_credential"

bash scripts/load/seed-phase4-queue-users.sh
VUS=20 LOGIN_STAGGER_SECONDS=0.25 MAX_WAIT_SECONDS=60 POLL_INTERVAL_SECONDS=2 \
  k6 run scripts/load/phase4-queue-enter.js
```

| 지표 | 결과 | 검증 기준 |
| --- | ---: | --- |
| HTTP 요청 | 121 (17.76 req/s) | 참고값 |
| HTTP 실패율 | 0.00% | < 1% |
| HTTP 응답 p95 | 770.35ms | < 2초 |
| 모든 check | 121 / 121 성공 | 모두 성공 |
| 로그인 429 | 0 | 0건 |
| 대기열 입장 / READY / 퇴장 | 20 / 20 / 20 | 입장 20건, 예기치 않은 결과 0건 |
| READY까지 p95 | 1.34초 | 참고값 |
| availability 429 | 12회 | 의도된 보호 제한, 별도 관측 |
| backend (직후 표본) | CPU 262m, 메모리 406Mi, restart 0 | 오류 로그 없음 |
| node (직후 표본) | CPU 21%, 메모리 41% | 참고값 |

판정: **통과.** `LOGIN_STAGGER_SECONDS`를 추가했고, 이제 테스트는 HTTP 실패율뿐 아니라 p95 2초,
20명 전원 입장, 로그인 429 0건을 임계치로 강제한다. 테스트 계정
`queue-load-gke-20260922-01-*@load.test` 및 `queue-load-gke-20260922-02-*@load.test` 각 20개는 개발 DB에
남아 있다. 반복 전에는 새 `RUN_ID`를 사용하고, 계정 정리 정책을 마련한 뒤 삭제한다.

직후 `kubectl top`은 짧은 구간의 표본이므로 peak CPU/메모리나 Cloud SQL·Redis 병목을 증명하지 않는다.
그 값은 다음 단계에서 Cloud Monitoring 시계열과 함께 기록한다.

### L4 — 인증 overload 보호와 회복

실행일: 2026-09-22 (KST). 대기열이나 예약을 만들지 않는 로그인 전용 spike로, backend의 인증 동시성
bulkhead가 과부하를 5xx가 아닌 429로 흡수하는지 확인했다. 이어서 같은 전용 계정으로 0.25초 login ramp를
실행해 정상 대기열 흐름으로 회복하는지 검증했다.

```bash
run_id=gke-20260922-auth-spike-01
load_credential=$(openssl rand -base64 36 | tr -d '\n' | tr '+/' 'AZ')
export BASE_URL=http://136.69.111.25 RUN_ID="$run_id" USER_COUNT=20
export LOAD_TEST_CREDENTIAL="$load_credential"

bash scripts/load/seed-phase4-queue-users.sh

# 장애 재현: 20개 login을 동시에 시작한다. 429는 성공적인 보호 동작이다.
VUS=20 k6 run scripts/load/phase6-login-spike.js

# 복구 검증: 같은 계정으로 정상적인 유입 속도로 대기열을 다시 실행한다.
VUS=20 LOGIN_STAGGER_SECONDS=0.25 MAX_WAIT_SECONDS=60 POLL_INTERVAL_SECONDS=2 \
  k6 run scripts/load/phase4-queue-enter.js
```

| 단계 | 결과 | 판정 |
| --- | --- | --- |
| 동시 로그인 spike | 성공 8건, 보호 429 12건, 예상외 0건, HTTP 실패 0%, p95 1.49초 | 통과 — 과부하가 5xx로 전파되지 않음 |
| ramp 대기열 recovery | 로그인 429 0건, 입장/READY/퇴장 20/20/20, HTTP 실패 0%, p95 415.87ms | 통과 — 기능 회복 |
| recovery queue READY p95 | 1.30초 | 참고값 |
| recovery availability 429 | 13건 | 의도된 별도 보호 제한 |
| Kubernetes 직후 표본 | backend CPU 230m, 메모리 392Mi, restart 0; node CPU 21%, 메모리 41% | Pod 생존·회복 확인 |
| health/log | `/actuator/health` UP, backend ERROR/Exception/OOM 로그 없음 | 통과 |

`phase6-login-spike.js`는 login 200 또는 429만 정상 응답으로 취급하고, 429가 1건 이상·200이 1건 이상,
예상외 응답 0건을 임계치로 강제한다. 이 시나리오는 **인증 보호 정책의 검증**이지 20명 이상의 예약 처리 용량
측정이 아니다. 테스트 계정 `queue-load-gke-20260922-auth-spike-01-*@load.test` 20개는 개발 DB에 남아 있다.

Cloud SQL과 Memorystore의 Monitoring metric은 각각 최대 약 165초·240초 늦게 표시될 수 있다. 따라서
`docs/PHASE6_GKE_MONITORING.md`의 대시보드에서 테스트 시작·종료 시각을 기록한 뒤 같은 시간 창을 사후 비교한다.

### L5 — CPU 제한 rollout 장애와 GitOps 복구

실행일: 2026-09-22 (KST). backend request는 250m으로 유지한 채 CPU limit만 750m에서 250m으로 낮춰,
낮은 CPU 제한이 단일 backend replica의 rollout 가용성에 주는 영향을 확인했다. 이 실험에서는 새 Pod가 Ready가
되기 전에 부하를 추가하지 않았다. 실제 예약·좌석·DB 설정은 변경하지 않았다.

| 단계 | 관측 결과 | 판정 |
| --- | --- | --- |
| GitOps fault commit `72abcf8` | backend limit 250m, request 250m으로 새 Pod rollout | 의도한 조건 적용 |
| 새 Pod startup | Spring Boot 시작 후 3분 8초에도 Ready가 아님. 기존 750m Pod는 계속 Ready여서 외부 health는 UP | 250m은 이 앱의 단일 replica rollout에 부적합 |
| Cloud Monitoring CPU | fault Pod는 약 214.9초 동안 52.97 CPU-seconds를 사용해 평균 약 0.246 core를 소비 | 250m cap에 거의 계속 도달 |
| 안전 중단 | startup probe 예산 30회 × 10초 = 300초를 넘기기 전 부하 실행을 중단 | 장애 확대 방지 |
| GitOps recovery commit `57c1ebb` | 750m 원래 템플릿으로 복귀, Argo CD `Synced/Healthy`, backend limit 750m | 복구 통과 |
| recovery smoke | 5 VU·15초, 195 요청, 실패 0%, HTTP p95 352.26ms, check 390/390 성공 | 기능 회복 |
| recovery 상태 | backend restart 0, health UP, ERROR/Exception/OOM 로그 없음 | 안정 |

이 결과는 요청 부하만으로 CPU를 관찰하는 것보다 먼저 **배포 중 startup budget과 CPU limit의 관계**를 검증해야
한다는 근거다. single replica에서는 기존 Pod가 새 Pod가 Ready가 될 때까지 남아 있어 무중단 전환을 도왔지만,
새 Pod가 250m에서 startup probe 한계를 넘겼다면 rollout이 장시간 `Progressing` 상태에 머문다. 따라서 현재
baseline 750m을 유지하고, 더 낮은 limit으로의 변경은 startup 시간·readiness·rollback 기준을 함께 검증하는
격리 실험에서만 수행한다.

### L6 — Hikari pool 고갈 startup 장애와 GitOps 복구

실행일: 2026-09-24 (KST). Helm chart에 Hikari 환경변수를 선언해 기본값(최대 10, minimum idle 5,
connection timeout 30초)을 GitOps로 관리하게 한 뒤, fault 조건으로 최대 pool 1·minimum idle 1·timeout 250ms를
적용했다. 이 실험도 예약·좌석·DB 인스턴스 설정을 변경하지 않았다.

| 단계 | 관측 결과 | 판정 |
| --- | --- | --- |
| baseline commit `3f5af12` | Hikari 10/5/30000ms 환경변수로 backend Pod Ready, Argo CD Healthy | GitOps 제어 기반 통과 |
| fault commit `64b0aa2` | pool 1/minimum idle 1/250ms 환경변수 적용 | 의도한 조건 적용 |
| startup 실패 | Flyway가 DB connection을 얻지 못해 `HikariPool-1 - Connection is not available`로 context 초기화 취소, 새 Pod exit 1·restart 1 | pool 1은 현재 startup 경로에 부적합 |
| timeout 불일치 | 환경변수는 250ms였지만 오류 메시지는 30001ms를 표시 | 설정 바인딩을 실제 runtime으로 검증해야 함 |
| 안전 중단 | Ready가 되지 않아 읽기 부하를 실행하지 않음. 기존 default pool Pod는 Ready라 외부 health 유지 | 장애 확대 방지 |
| recovery commit `31174e8` | 기본 Hikari 10/5/30000ms 복귀, Argo CD `Synced/Healthy` | 복구 통과 |
| recovery smoke | 5 VU·15초, 153 요청, 실패 0%, HTTP p95 889.94ms, check 306/306 성공 | 기능 회복 |
| recovery 상태 | backend CPU 40m, 메모리 321Mi, restart 0; node CPU 11%, 메모리 42% | 안정 |

이 실험은 DB가 느려서 pool이 고갈된 경우가 아니라, startup 중 Flyway·JPA 초기화가 동시에 connection을 요구해
pool 1에서 시작 자체가 실패한 경우다. 따라서 다음 pool-pressure 실험 전에는 다음을 선행한다.

1. 실제 runtime에서 `maximumPoolSize`, `minimumIdle`, `connectionTimeout`이 기대값으로 바인딩되는지
   Actuator metric 또는 통합 테스트로 확인한다.
2. startup migration용 connection과 런타임 요청 pool을 분리하거나, startup이 끝난 뒤에만 pool을 축소하는
   격리 절차를 설계한다.
3. 실패 Pod가 Ready가 되기 전에 Git revert하고, `Synced/Healthy`·health·smoke로 복구를 확인한다.

## 4. 발견 및 조치

### L8 — 사전 인증 100 VU GKE 대기열 baseline

실행: **2026-10-03 12:41:32.896~12:41:54.645 KST**. run ID `gke-20261003-preauth-01`.
로컬 Mac ARM64의 k6 v2.0.0 → 공개 GCE Ingress `http://136.69.111.25` → backend 1 Pod →
Cloud SQL PostgreSQL 16 `db-f1-micro` ZONAL / Memorystore Redis 7.2 BASIC 1GiB.
GKE는 `asia-northeast3-a`, `e2-standard-2` 노드 1개. backend image `phase6-gke-efae53c`,
CPU request/limit=250m/750m, memory=512Mi/768Mi. Hikari=10/5, queue 기본 설정은
max-concurrent=50, admit-rate=5/초. 설정값을 이번 부하에 맞춰 완화하지 않았다.

전용 계정 100개를 생성하고 **k6 실행 전에** 순차 로그인해 JWT CSV를 준비했다. 5 VU 예비 gate 통과 후
10초 간격을 두고 100 VU가 각 1회 lifecycle을 실행했다. login/signup 요청은 본 측정에 포함되지 않는다.
임시 JWT 파일은 repo 밖 mode 600으로 저장하고 실행 종료 시 제거했다.
사용한 부하 스크립트 revision은 `04acad6`, probe dev 승격 commit은 `8117061`이다.

```bash
python3 scripts/load/run-phase6-gke-queue.py \
  --base-url http://136.69.111.25 \
  --run-id gke-YYYYMMDD-preauth-NN \
  --output-dir docs/evidence/phase6-gke-queue/gke-YYYYMMDD-preauth-NN
```

run ID와 출력 디렉터리는 실행마다 새 값으로 지정한다. runner는 기존 출력 디렉터리를 덮어쓰지 않는다.

| 지표 | 5 VU 예비 | 100 VU 본 실행 |
| --- | ---: | ---: |
| enter / READY / exit / 삭제 확인 | 5 / 5 / 5 / 5 | 100 / 100 / 100 / 100 |
| HTTP 요청 수 | 26 | 501 |
| HTTP 실패율 | 0% | 0% |
| queue HTTP 429 / 5xx | 0 / 0 | 0 / 0 |
| 전체 HTTP p95 | 68.97ms | 918.79ms |
| queue API p95 | 69.37ms | **1021.06ms** |
| READY 관측까지 p95 | 2.13초 | **20.40초** |
| 예상외 응답 / timeout | 0 / 0 | 0 / 0 |
| check | 26/26 | 501/501 |

판정: **통과**. queue API p95 < 2초, HTTP 실패율 < 1%, 전원 READY·exit·삭제 확인,
unexpected/timeout=0의 모든 threshold를 통과했다. 100 VU 본 실행은 약 21.75초의 짧은 burst다.

해석과 한계:

- 501 요청에는 setup health 1건과 퇴장 후 404 확인 100건이 포함된다. queue API trend는
  enter/snapshot/exit의 400건만 포함하므로 전체 HTTP p95와 값이 다르다.
- entry의 재시도 가능한 503도 `queue_http_5xx`로 별도 집계한다. 이번 실행은 503을 포함한 5xx와 429가 모두 0이다.
- snapshot polling은 초기 예상 대기+1초를 기다리고 필요 시 2초 간격으로 확인한다. READY 시간에는
  polling 관측 지연이 포함되며 서버가 실제 READY로 전환한 정확한 시각이나 순수 Redis 지연이 아니다.
- max-concurrent=50, admit-rate=5/초의 admission 정책 아래 100명이 순차 READY가 됐다.
  **100명 동시 예매 처리량, 최대 capacity, 장시간 100명 동시 체류, SSE 검증을 의미하지 않는다.**
- 로컬 외부 부하 생성기의 인터넷 지연도 포함한다. 기존 내부망/VM 수치와 동일 조건 비교가 아니다.
- 실행 중 표본에서 backend CPU=346m, memory=379Mi, Hikari pending=0, waiting=15/active=7을 관측했다.
  직후 waiting/active는 공연 1/2 모두 0, pending=0, restart=0. 짧은 표본이므로 peak 자원·병목 증거는 아니다.
- 직후 최근 6분 로그에서 ERROR/Redis timeout/OOM/Hikari connection unavailable 패턴은 0줄.
  이 검사는 해당 패턴의 최근 로그 범위에 한정한다.

인증 데이터를 제거한 수치 요약: [5 VU](evidence/phase6-gke-queue/gke-20261003-preauth-01/5-vu.json),
[100 VU](evidence/phase6-gke-queue/gke-20261003-preauth-01/100-vu.json),
[실행 시각·조건](evidence/phase6-gke-queue/gke-20261003-preauth-01/run.json).
데이터 정리: [계정·세션 보존 정책](PHASE6_TEST_DATA_POLICY.md). 100개 계정은 보존 중이며 세션은 정리됐다.

커밋 전 검사에서 k6 summary의 `setup_data.tokens`를 발견해 Git 반영 전에 제거했다.
수치 자체는 변경하지 않았다. 실행기 보강 `afd29fe`는 원시 summary를 임시 경로에만 저장하고
`metrics`, `root_group`만 추출한다. 후속 결과에도 [최상위 보안 체크리스트](../SECURITY.md)를 적용한다.

### L7 — 격리 Redis 연결 장애와 GitOps 복구

2026-09-25 KST, 동일 GKE의 별도 namespace와 disposable PostgreSQL/Redis로 검증했다.
Redis ingress 차단 시 health/snapshot은 약 3.2초 뒤 503과 Retry-After=1을 반환했고,
Git revert 후 health/snapshot 200, exit 204, 종료된 session 404를 확인했다.
기존 dev 앱은 UP을 유지했다. 단일 요청 fault/recovery 검증이며 부하 성능 수치가 아니다.
설정 경로·재현 절차·수치·probe 개선 항목은 [상세 기록](PHASE6_REDIS_FAULT.md)을 참조한다.

### 기존 발견 사항

1. 첫 대기열 실행은 시드 스크립트를 직접 실행하면서 `permission denied`가 발생했다. 계정이 준비되지 않아
   로그인 401/429가 뒤따랐으므로 **무효 결과**로 분류했다. 이후 `bash scripts/load/seed-phase4-queue-users.sh`로
   명시 실행한 유효 run만 위 표에 기록했다.
2. 공개 Ingress는 원래 `/api`와 `/`만 백엔드/프런트엔드로 나누고 있어, `/actuator/health`가 프런트엔드 SPA
   fallback HTML(HTTP 200)을 반환했다. GitOps 커밋 `d4b1b5c`에서 `/actuator/health`만 Exact 경로로
   백엔드에 추가했다. `/actuator/prometheus` 등은 외부에 노출하지 않는다.
   또한 Helm 배포 환경변수 `MANAGEMENT_ENDPOINT_HEALTH_SHOW_DETAILS=never`를 적용해 공개 health 응답은
   상세 DB·Redis·디스크 정보 없이 `{"status":"UP"}`만 반환하도록 했다.
3. Argo CD가 `Synced/Healthy`가 된 후에도 GKE Load Balancer URL map 전파에 시간이 필요했다. URL map update
   이벤트와 실제 `curl /actuator/health`의 JSON `status: UP`을 모두 확인한 다음 L0를 재실행했다.
4. 로컬 공인 IP가 변경되면 private GKE control plane의 `master_authorized_networks_config`에서 `kubectl`이
   timeout 된다. 이때 현재 IP와 등록 CIDR을 비교하고, `infra/envs/dev/terraform.tfvars`의 `admin_cidrs`만
   수정한 뒤 `terraform plan`에서 **cluster in-place update 1건**인지 확인하고 apply 한다. 다른 GKE·DB·Redis
   리소스의 재생성 계획이 보이면 apply하지 않는다.
5. Spring Boot의 사용하지 않는 기본 `UserDetailsService` 자동 설정이 startup 때 생성 비밀번호를 workload log에
   출력하는 것을 발견했다. `d73917c`에서 해당 자동 설정만 제외하고, image rollout `e5fd59b` 후 로그에 생성
   비밀번호 문구가 없으며 공개 API·signup/login/queue smoke가 통과함을 확인했다. JWT filter와 login limiter
   단위 테스트도 통과했다.

## 5. Argo CD로 배포 상태 확인하기

Argo CD server는 현재 `ClusterIP`이므로 로컬 포트 포워딩으로 UI에 접속한다.

```bash
kubectl -n argocd port-forward svc/argocd-server 8081:443
```

브라우저에서 `https://localhost:8081`을 열고, 자체 서명 인증서 경고를 로컬 개발 접속으로만 승인한다.
계정은 `admin`이며, 최초 비밀번호가 아직 유효할 때만 별도 터미널에서 다음 명령으로 확인한다.

```bash
argocd admin initial-password -n argocd
```

UI에서 `virtual-room-dev` Application을 선택해 다음을 확인한다.

- `Sync Status: Synced`, `Health: Healthy`
- **App Details → Source**: repository `git@github.com:daven-park/virtual_room_test.git`, branch `phase6-gke`
- **Tree**: Ingress → Service/NEG → Deployment → Pod 연결과 각 리소스 상태
- **History and Rollback**: Git commit 단위의 배포 이력

CLI 또는 kubectl로도 비밀값을 출력하지 않고 상태를 볼 수 있다.

```bash
kubectl -n argocd get applications.argoproj.io virtual-room-dev
kubectl -n argocd get applications.argoproj.io virtual-room-dev \
  -o jsonpath='{.status.sync.revision}{"  "}{.status.sync.status}{"  "}{.status.health.status}{"\n"}'
kubectl -n virtual-room-dev get ingress,pods
```

이 앱은 `phase6-gke`의 Git 변경을 자동 동기화하며 `selfHeal: true`, `prune: false`다. 따라서 배포 변경은 UI에서
직접 고치기보다 Helm values/chart를 Git에 커밋·푸시하고, UI는 상태·차이·이력을 확인하는 용도로 사용한다.

## 6. 다음 실습 순서

1. **Redis 지연 실험**: 격리된 대기열에서 Redis 의존성 지연 또는 연결 실패를 한 가지씩 재현하고,
   Cloud Monitoring 시계열·증상 → 원인 → GitOps 복구 → 재측정 순서로 기록한다.
2. **확장 정책**: 현재는 대기열 스케줄러·SSE·로그인 제한이 Pod 로컬 상태여서 backend replica를 1로 고정한다.
   상태를 Redis/공유 저장소로 분리한 뒤 HPA와 다중 replica 검증을 진행한다.
