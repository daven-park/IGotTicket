> 2026-10-14 후속 현재 순서: 새image/runner VM5VU 뒤 관측/보관 후보 A→B의 구현·기존 VM 검증을 완료했다. [C 적용 준비 계획](PHASE7_NUMERIC_DEV_ROLLOUT_PLAN.md)의 C1 연결/JRE 검증→게시/values→idle/5VU→live 보관 gate→최신 profile 용량 재검증 순서다. 실제 dev numeric 적용·추가 고부하는 미실행이다.

2026-10-24 현재 실행 기준은 [수정 guard 게시/후보 검증](evidence/phase7-single-pod/guard-ci-publication-40088977896/README.md)과 [최신 진행 현황](PROGRESS.md)이다. 과거1000/1250 VU 성공과 최신 진단 profile의 capacity UNKNOWN을 구분한다. 현재 공통 선행 순서는 UID/fresh 실제 gate→profile3/runner→idle/5VU→trace 보관 gate→최신 profile 단계별 측정이다. 원래7-04/05의 분산 안전성/확장 비교는 미구현이며, 단일 Pod 측정 종료와 Phase7 전체 종료를 같다고 기록하지 않는다.

# Phase 7 — 단일 Pod 한계 측정 후 확장 비교

> 2026-10-12 후속: 정리 재시도 제한의 로컬 구현·기존 VM 검증을 완료했다. [정책·현재 검증 범위·다음 gate](PHASE7_REQUEST_DEV_ROLLOUT.md#2026-10-12-정리-재시도-제한-vm-검증-완료)를 따른다. 실제 새 부하/배포/확장은 미실행이고 아래 마지막 dev 진단의 FAIL·미확정 원인은 보존한다.

> 현재 상태: #98/#101 적용·idle/5 VU 도구 gate 후 승인된 새 request profile 1,250 VU 진단을 실행했다. 최초 JWT Redis timeout→503에서 중단했고 본 측정은 미진입이다. 정리 완료와 원래 부하·회복 FAIL, 별도 서비스 health 정상을 구분한다. [최신 원인 확정 범위·다음 구현 후보](PHASE7_REQUEST_DEV_ROLLOUT.md#2026-10-08-새-request-profile-1250-vu-진단-중단)를 따른다. 조건별 과거 결과는 [실행 기록](PHASE7_SINGLE_POD_CAPACITY_RESULTS.md), 조사 이력은 [트러블슈팅](PHASE7_TROUBLESHOOTING.md)에 보존하며 추가 부하·확장은 보류한다.

## 개념과 현재 기준

Phase 6은 단일 backend의 GKE/GitOps 개발 운영 경로를 검증했다. 사전 인증 100 VU 단기 burst에서
API p95 1.02초, READY 관측 p95 20.40초, 429/5xx=0을 기록했지만 최대 처리량은 측정하지 않았다.
VU는 부하 생성기의 가상 사용자 수다. 요청률·동시 READY 인원·초당 예매 성공 수와 같지 않다.
대기열 입장 속도 제한 때문에 대기가 증가하는 것과 API/DB가 포화되는 것을 구분한다.

단일 Pod 한계는 특정 이미지·자원·DB/Redis·시나리오·허용 지연 조건에서만 유효하다.
선행 baseline은 [Phase 6 부하 기록](PHASE6_GKE_LOAD_TEST.md), 조건별 실제 결과는
[Phase 7 실행 기록](PHASE7_SINGLE_POD_CAPACITY_RESULTS.md)을 따른다.

## 작업 순서와 경로

| 단계 | 작업 | 작업 경로·산출물 |
| --- | --- | --- |
| 7-00 | 이미지·Pod 자원·DB/Redis 사양·입장 정책·부하 발생 위치·비용 예산 고정, 실제 중단 기준 확정 | 이 문서, `deploy/envs/dev/`, `docs/PHASE6_GKE_MONITORING.md` |
| 7-01 | 사전 인증 queue 지속 부하 runner 작성, 5 VU 예비 검사 | `scripts/load/`; 기존 `phase4-queue-admission-only.js`, `run-phase6-gke-queue.py` 참조 |
| 7-02 | 100 → 200 → 300 → 500 → 750 → 1,000 → 1,250 → 1,500 VU 후보 단계에서 한 단계씩 실행·회복·판정 | `docs/evidence/phase7-single-pod/`에 비밀값 없는 요약, 별도 측정 보고서 |
| 7-03 | 병목 가설을 한 번에 하나씩 검증하고 직전 정상 단계 재측정 | backend/자원 설정 및 측정 보고서; 변경 전후 조건 명시 |
| 7-04 | scheduler leadership·SSE fan-out·로그인 제한의 분산 제어 및 2 Pod 기능·장애 검증 | `backend/`, `deploy/`, 회귀 테스트 |
| 7-05 | 동일 시나리오로 HPA, Queue+HPA, Queue+HPA+노드 확장 비교 | `deploy/`, `infra/envs/dev/`, 비교 보고서 |

각 단계는 개념 → 예시 코드 → 작업 순서·경로 → 검증 결과 형식으로 기록한다.
완료 보고 후 문법·구조·오타·테스트·민감정보를 검증하고 PROGRESS/ROADMAP을 갱신한다.

## 부하 시나리오와 실행 전 gate

### 실행 절차 확정 — runner 구현 전

1. [저장소 검사](REPOSITORY_CHECKS.md)를 통과한 revision에서 기존 이미지·Pod 1개·입장 정책을 고정한다.
2. 대상 GKE dev, run ID, 전용 계정, 자원 사양, 부하 발생 위치와 비용/최대 실행 시간을 run manifest에 기록한다.
3. 각 단계 warm-up 1분·측정 5분·회복 최대 5분, 후속 승인으로 최대1,500 VU로 제한한다. 신규 노드/DB 증설은 하지 않는다.
4. 예기치 않은 5xx/timeout >1% 또는 queue API p95 >2초가 60초 window에서 지속되면 중단한다.
   관측 실패·정합성 오류·OOM/재시작은 즉시 중단한다. p95는 단계 전체와 최근 window를 별도로 기록한다.
5. 5 VU 예비 검사 후 100/200/300/500/750/1,000/1,250/1,500 단계는 각각 별도 실행한다. 회복 검증 전 다음 단계로 넘어가지 않는다.
6. 5분 내 Ready·health·잔여 세션·오류가 회복하지 않으면 자동 재시도/증량 없이 원인을 조사한다.

위 기준의 rolling-window 감시·중단·finally cleanup은 새 runner에서 로컬/mock 검증했다. 실제 환경 gate는 아래 착수 기록을 따른다.
현재 burst runner로 대체 실행하지 않는다. 비용 금액 상한과 실제 계정 수는 실행 전 사용자와 확정하며
미정이면 부하를 시작하지 않는다. 이 문서 확정은 실행 승인이나 측정 완료가 아니다.

- 첫 실험은 사전 인증 queue REST lifecycle만 대상으로 하며 실제 예약·좌석을 변경하지 않는다.
- 기존 Phase 4/6 runner는 VU별 1회 실행하는 burst용이다. `VUS`만 늘려 지속 부하라고 부르지 않는다.
  반복 lifecycle·stage별 유지·중단 후 cleanup·토큰 유효기간을 검증한 별도 runner가 먼저 필요하다.
- 단계별 시간은 warm-up 1분, 유지 5분, 회복 최대 5분이다. 실행 전 비용·토큰 TTL·계정 수와
  실제 조건을 확인해 확정한다. 모든 단계를 자동 연속 실행하지 않는다.
- 중단 기준: 예기치 않은 5xx/timeout >1% 또는 queue API p95 >2초가
  1분 지속, Pod OOM/재시작, 정합성 오류, 복구 실패. 정합성 오류·OOM은 즉시 중단한다.
- 의도된 429·입장 대기는 별도 집계한다. 요청 실패율만으로 한계를 판단하지 않는다.
- CPU/throttling, 메모리, Hikari active/pending/timeouts, DB CPU/연결, Redis 지연,
  waiting/active, 요청률과 완료 lifecycle 수를 단계별 수집한다. 생성기 포화 여부도 확인한다.
- 각 단계 종료 후 health/readiness, 잔여 세션, 재시작, 지표 회복을 확인한다.
  실패 단계는 증량하지 않는다. 1,000 VU까지 통과해도 최대치가 아니라 검증한 하한이라고 기록한다.
- SSE 연결과 실제 예매는 별도 시나리오다. 예매는 전용 테스트 공연·좌석과 정합성·정리 기준을
  마련한 뒤 수행하며 queue 결과로 예매 처리량을 주장하지 않는다.

## 확장 진입 기준

단일 Pod의 마지막 정상 단계·최초 실패 단계(또는 예산 내 검증 상한), 병목 증거와 복구 결과를
먼저 남긴다. 이후 분산 제어와 2 Pod 안전성 gate를 통과해야 replica 증가/HPA를 허용한다.
DB tier·입장 속도·Pod 자원을 동시에 바꿔 확장 효과로 해석하지 않는다.

## 보안과 정리

[SECURITY.md](../SECURITY.md) 및 [테스트 데이터 정책](PHASE6_TEST_DATA_POLICY.md)을 적용한다.
JWT·환경변수·k6 setup_data·Terraform state/plan은 결과물에 포함하지 않는다.
계정·세션은 run ID로 구분하고 명단별 정리하며 DB/Redis 전체 초기화는 하지 않는다.

## 2026-10-03 착수 기록 — 로컬 준비

아래는 순차 진행 당시의 승인·미완료 상태를 보존한 과거 기록이다. 현재 상태는 상단과 실행 기록을 따른다.

### 7-00 고정 조건 점검

HEAD와 origin/develop은 `6505959da70e71334543019021bc44adeb545db2`에서 시작했다.
Argo develop 전환은 [이전 작업자의 검증 기록](DEPLOYMENT_BRANCHES.md)을 두 문서에 옮겼으며,
이번 워크트리에서 실제 클러스터를 재조회하지 않았다. phase6 전체 브랜치는 병합하지 않았다.

| 조건 | 로컬 근거 / 남은 확인 |
| --- | --- |
| 이미지·replica·자원 | [dev values](../deploy/envs/dev/virtual-room-values.yaml), [chart defaults](../deploy/helm/virtual-room/values.yaml) 확인. 실제 image digest/Pod 자원/UID는 실행 전에 고정 |
| DB/Redis | [당시 사양](PHASE6_MANAGED_DATA_AND_APP_DEPLOYMENT.md) 보존. 현재 사양 재확인 필요 |
| 입장 정책 | [application 설정](../backend/src/main/resources/application.yml) 확인. 배포 환경 override와 실제 값을 대조해야 함 |
| 발생기·계정 | 위치/사양·전용 run 계정 수·토큰 TTL 미확정. 계정 생성 없음 |
| 비용·권한 | 금액/통화 상한·실행 시간대·대상 origin·5 VU 승인 미확정. 실제 실행 차단 |
| 관측·중단·회복 | runner 계약과 mock 검증 완료. 실제 읽기 전용 adapter 연결·지표 신선도/회복 baseline 검증 필요 |

main production과 기존 이미지 태그를 유지했다. IaC apply, 증설, replica/HPA 변경,
DB/Redis 전체 초기화, 종료한 redis-fault 재생성은 하지 않았다. 새 이미지 승격은 별도 values PR이다.

### 7-01 구현·검증

개념은 VU별 계정 하나로 queue REST lifecycle을 반복하는 closed-loop 지속 부하다.
[runner 사용법·예시·adapter 계약·검증 기준](../scripts/load/PHASE7_RUNNER.md)을 따른다.
[run manifest 예제](../scripts/load/phase7-run-manifest.example.json)는 미확정 조건을 null로 남겨
실제 실행 gate를 통과하지 않도록 했다.

- 반복 lifecycle, warm-up/측정 분리, 최근 60초 오류율/p95 감시, 즉시 관측/Pod/정합성 중단 구현.
- finally exit/404 확인, 응답 유실 시 계정별 세션 해소, SIGINT/SIGTERM 정리, 종료 후 회복 gate 구현.
- JWT 파일은 repo 밖 권한 600·expiry/sub 검증. 원시 summary/setup 데이터 없이 allowlist 수치만 저장.
- runner 회귀 테스트 16개(5 VU mock 반복·중단·정리·회복)와 기존 문서 검사 테스트 4개 통과. 시간 단축 mock/합성 window 판정이며 실제 GKE 예비 검사는 아니다.

7-01의 로컬 구현은 준비됐지만 실제 adapter·고정 조건·비용/계정/실행 승인이 남았다.
7-00 완료 또는 7-02 착수/단일 Pod capacity 측정 완료로 판정하지 않는다. push·PR은 하지 않았다.

검사 결과: index 문서 링크 182개 실패 0, staged/history Gitleaks 탐지 0(history 197 commit,
기존 fingerprint 예외 적용), 격리 Terraform fmt/6개 validate·mock test 4개,
Helm chart 2개 lint/render 통과. 실제 tfvars/state/GCP backend 또는 apply는 사용하지 않았다.
GitHub CI/실제 클라우드·관측 adapter 검증은 미실행이다.

## 2026-10-03 후속 환경 준비 — 실제 읽기 전용 검증

사용자의 환경 설정·진행 요청에 따라 dev를 재조회했다. [사전 점검 JSON](evidence/phase7-single-pod/20261003-environment-preflight.json)은
부하 결과가 아닌 유휴 관측이며, 계정·예약·queue lifecycle은 만들지 않았다.

- Argo 두 Application develop `6505959` Synced/Healthy, backend/frontend Ready·restart=0, backend 1 replica·HPA 없음.
- public health/readiness·공연 API 200. backend 이미지 digest/Pod 자원·Cloud SQL/Redis 현재 사양과 이미지 내 queue 설정 확인.
- 내부 Prometheus·cAdvisor sample timestamp·Cloud SQL CPU/연결·Pod 내부 read-only Redis transport 연결 확인.
- 종료된 load VM은 시작하지 않았다. 현재 Mac 발생기용 repo 밖 권한 700 설정 폴더에 manifest/observer config(600)를 준비했다.
- loopback port-forward는 점검 종료 후 정리한다. 프로덕션·리소스·replica·이미지 태그·DB/Redis 데이터는 변경하지 않았다.

실행 gate는 여전히 닫혀 있다. 실제 Cloud SQL sample이 15초보다 오래되어 기존 모든 지표 15초 gate와
관리형 지표의 수집 주기가 충돌한다. [runner의 관측 분리 제안](../scripts/load/PHASE7_RUNNER.md)을 검토하고
비용 상한을 확정해야 한다. 엄격 gate를 임의로 완화하거나 오래된 sample에 현재 timestamp를 붙이지 않았다.
관측 adapter·환경 준비기 회귀 테스트를 포함해 총 27개 통과. 실제 계정·부하·capacity·회복 검증은 미실행이다.

### 사용자 목표 확인 — 단일 Pod 1,000 VU

사용자는 dev 단계에서 단일 Pod가 1,000 VU 지속 부하를 감당하는지 확인하고 그 수준으로 유지하는 것을
목표로 설명했다. 현재 실행 gate/runner 상한은 여전히 500 VU다. 500까지 통과·회복한 뒤 750/1,000 후보를
검토하되 생성기 포화·토큰/계정·실행 시간·비용 범위와 runner 상한을 먼저 갱신해야 한다.
1,000 VU는 queue REST 시나리오의 목표이며 1,000 동시 예매/RPS나 달성한 운영 capacity를 뜻하지 않는다.
무료티어/무료체험 크레딧 적용·잔액은 아직 검증하지 않았고 유료 증설·장기 운영 승인을 뜻하지 않는다.

### 후속 진행 결정과 관측 기준 적용

사용자는 1,000 VU 이전에 실패하더라도 Pod 확장의 근거로 남기는 방향으로 진행·기록을 요청했다.
현재 runner 단계는 5/100/200/300/500/750/1,000이며 이전 단계 통과·회복 증거를 요구한다.
backend가 병목인지 DB/Redis가 병목인지 구분하고, replica 증가는 기존 분산 제어·2 Pod 안전성 gate 이후다.

빠른 Pod/API/내부 지표는 실제 sample 15초 이내, Cloud SQL CPU/연결은 별도 실제 sample 240초 이내로
관측한다. 누락·초과는 즉시 중단하며 Cloud SQL 회복은 부하 종료 이후 sample을 요구한다.
예기치 않은 오류율·p95와 OOM/재시작/정합성의 중단 기준은 유지한다.

비용 확인: CLI에서 프로젝트 billing 활성화/open을 확인했으나 무료체험 잔액·적용 여부는 API 응답에
없어 미검증이다. 브라우저 조회는 접근성/화면 기록 권한 대기 상태다. 무료 적용을 가정해 실험 성공이나
비용 0으로 기록하지 않는다. 계정 생성·실제 부하·증설은 아직 실행하지 않았다.

### 실행 승인 갱신 — 비용 확인 gate 해제

사용자가 “금액 결제 관련해서는 신경쓰지 말고 1000vu를 목표로 진행”이라고 명시했다.
이 지시가 이전 비용 상한 확정 요구를 대체한다. manifest에는 임의 금액을 만들지 않고
`cost_policy=user-managed-no-agent-ceiling`과 사용자 승인 참조를 기록했다. 결제/무료 잔액 조회는
더 이상 실행 gate가 아니다. 자원·이미지·backend replica/HPA는 유지하며 변경/증설하지 않는다.

[세션 실행기](../scripts/load/run-phase7-session.py)는 전용 계정 pool을 단계별 필요한 수만큼
추가하고 같은 run 계정을 다음 단계에서 재인증한다. 계정은 최대 1,000개이며 가입/로그인은 측정과
분리한다. 각 단계는 반드시 운영자가 summary·회복을 검토하고 stdin에서 다음 VU를 선택해야 한다.
실패 gate에서는 자동 retry/증량을 하지 않는다. 원시 credential은 메모리, JWT CSV는 repo 밖
TemporaryDirectory/600 권한이며 종료 finally에서 삭제한다. 계정 보존 정책은 유지한다.

입장 정책 5명/초를 유지하므로 lifecycle 대기 상한은 `max(120초, ceil(VU/5)+60초)`다.
1,000 VU의 예상 대기를 인위적인 120초 runner 한계 때문에 API 포화로 오판하지 않도록 구분한다.
queue API p95/오류율의 60초 중단 기준과 waiting/READY TTL·실제 backend 정책은 변경하지 않았다.
runner/환경/관측/세션 회귀 테스트 30개 통과 후 5 VU 실제 예비 검사 준비를 시작했다.
측정·회복 결과는 완료 후 별도로 기록하며, 시작을 성공으로 기록하지 않는다.

## 실패·중단 기록 의무

모든 후속 실험은 [실패 진단 로그 계약](../scripts/load/PHASE7_RUNNER.md#실패중단-진단-로그-계약)을 따른다.
중단 사유뿐 아니라 실패 경로·안전 오류 분류·시각·직전 지표·정리/회복 근거와 미확정 사항을 기록한다.
진단 파일 저장 실패도 중단 대상이다. 과거 실패에 없었던 원본 로그는 새 기록으로 재구성하지 않는다.

## 7-03 조사 — 회복 판정 보정

[트러블슈팅 P7-03](PHASE7_TROUBLESHOOTING.md)에 정상 Hikari 유휴 연결이 기존 총연결수 회복기준에
걸리는 오탐 근거를 기록했다. 후속은 pool-aware-v2를 run manifest/source hash에 고정한다.
[runner 계약](../scripts/load/PHASE7_RUNNER.md)의 SQL/Hikari 조건을 적용하며 오류·지연·신선도·Pod·정리 gate는 유지한다.
최초실행 판정은 보존하고 새로운 회복기준의 성공은 새run으로 검증한다.


## 사용자 후속 승인 — 1,250 → 1,500 VU

2026-10-03, 사용자가1,500까지 단계적으로 실행하고 Pod/Redis 등 문제 구간에서 중단·기록하도록 요청했다.
이미 통과한1,000 VU summary/회복을 선행 근거로 새 run에서1,250 VU를 시작한다.
측정300초와 회복을 모두 통과한 뒤에만1,500 VU로 진행한다. 최대 실행660초/단계는 유지한다.
대상·backend1·이미지·750m/768Mi·DB/Redis 사양·5명/초 입장 정책·공개 ingress는 유지한다.
기존 load VM을 일시 재시작하고 종료 시 다시 중지한다. 비용 gate 해제 결정은 유지한다.
새 pool은 최대1,500개이며 토큰TTL720초 이상을 요구한다. 가입/로그인은 측정 밖에서 순차 수행한다.
runner 기본 세션 목표는1,000이며 이번에만 `--target-vus 1500`을 지정한다.
정상 대기/일시적인CPU throttling·pending 상승과 실제 실패를 구분해 모든 지표를 보존한다.
기존60초 오류율/p95·관측 실패·정합성·OOM/restart·정리/회복·발생기 포화 gate를 유지한다.
문제가 발생하면 증량/자동 재시도를 하지 않고 실패 컴포넌트·직전 지표·실제값/기준값·복구/한계를 기록한다.
발생기 기본FDsoft1024는1,250/1,500 VU 소켓 생성의 인위적 한계가 될 수 있어
프로세스 한도만 `max(existing_soft, 2*VU+64)`로 준비하고 전후 한도를 이벤트/manifest에 남긴다.
hard 한도나 VM 사양/시스템 영구 설정은 변경하지 않는다. hard 한도가 부족하면 준비 실패로 중단한다.
스레드 시작 자원 부족도 `generator_worker_start_failed`/EAGAIN과 단계 summary를 보존한다.
Pod/HPA·DB/Redis를 확대하거나 전체 reset하지 않는다. 결과는 별도 run 근거로 누적한다.

후속실행은1,250 VU 초기enter5초timeout에서멈췄으며회복/정리를통과했다. [결과](PHASE7_SINGLE_POD_CAPACITY_RESULTS.md)와 [P7-05](PHASE7_TROUBLESHOOTING.md) 근거를따른다. 다운임계치/정확한지연경로/증설효과는미확정이며1,500 재실행승인을추정하지않는다.


서버 내부 추적 후속 준비는 [Phase 7 서버 내부 추적](PHASE7_SERVER_TRACING.md)을 따른다.
agent/Collector·안전한 trace reader·Helm guard는 로컬 구현이며 실제 배포는 미실행이다.
Collector 지표 중단을 runner에 연결하고 dev Pod trace 안전 회수를 구현했다.
필수 span의 로컬 지연 주입·요청 coverage는 PASS다. 실제 적용과 5 VU 도구 gate는 미실행이며
그 검증 전 부하 증량하지 않는다.

## 2026-10-06 관측 준비 검증 완료·다음 적용 gate

사용자 수락의 준비 1~5단계를 완료했다. 새 앱 이미지 local build와 observer/원격/finally 연결은 VM에서 검증했으며 registry push/PR/dev rollout/실제 계정·GKE 부하는 미실행이다. current profile/정리·다음 순서·남은 원인 공백은 [준비 완료 기록](PHASE7_TROUBLESHOOTING.md#준비-15단계-vm-검증-완료--2026-10-06)을 따른다. 원래 실패 원인 확정 전 증량은 보류하며 replica/HPA는 다중 Pod 안전성 gate 이후다.

현재 registry 게시는 VM storage-ro scope로 차단됐으며 profile은 pending으로 유지한다. [게시 실패·구현 PR 기록](PHASE7_TROUBLESHOOTING.md#registry-게시-차단구현-pr-준비--2026-10-06)을 따른다. 게시 경로 확보와 digest 검증 전 새 진단 profile의 dev 적용을 진행하지 않는다.

2026-10-07 새 진단 이미지는 CI 게시/digest·내부 artifact 검증을 통과했고 request profile을 확정했다. [게시 완료 기록](PHASE7_TROUBLESHOOTING.md#ci-진단-이미지-게시digest-확정--2026-10-07)을 따른다. 실제 dev 적용·idle/5 VU gate와 과거 고부하 원인 확정은 아직 남았다.

2026-10-07 후속: #101 병합 뒤 실제 dev 새 진단 이미지·request ON과 내부 SHA를 확인하고 idle/VM runner 준비를 통과했다. [적용 후 근거·다음 5 VU 범위](PHASE7_REQUEST_DEV_ROLLOUT.md#2026-10-07-실제-dev-적용과-idle-준비-완료)를 따른다. 새 profile 부하·coverage·종료 후 회복은 미실행이다.

2026-10-07 새 request profile의 기존 VM 5 VU 도구 gate·부하·cleanup·회복을 통과했다. [실제 event/trace·수치·관측 한계·다음 계획](PHASE7_REQUEST_DEV_ROLLOUT.md#2026-10-07-새-request-profile-vm-5-vu-도구-gate-pass)을 따른다. 이 도구 gate는 과거 고부하 원인 확정이나 새 profile의 1,000/1,250 VU capacity 검증이 아니다.
