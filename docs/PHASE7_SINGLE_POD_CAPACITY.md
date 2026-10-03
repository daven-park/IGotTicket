# Phase 7 — 단일 Pod 한계 측정 후 확장 비교

> 2026-10-03 사용자 결정 반영. 상태: 계획 확정, 추가 부하 실행 전.

## 개념과 현재 기준

Phase 6은 단일 backend의 GKE/GitOps 개발 운영 경로를 검증했다. 사전 인증 100 VU 단기 burst에서
API p95 1.02초, READY 관측 p95 20.40초, 429/5xx=0을 기록했지만 최대 처리량은 측정하지 않았다.
VU는 부하 생성기의 가상 사용자 수다. 요청률·동시 READY 인원·초당 예매 성공 수와 같지 않다.
대기열 입장 속도 제한 때문에 대기가 증가하는 것과 API/DB가 포화되는 것을 구분한다.

단일 Pod 한계는 특정 이미지·자원·DB/Redis·시나리오·허용 지연 조건에서만 유효하다.
현재 결과는 [Phase 6 부하 기록](PHASE6_GKE_LOAD_TEST.md)을 기준으로 삼는다.

## 작업 순서와 경로

| 단계 | 작업 | 작업 경로·산출물 |
| --- | --- | --- |
| 7-00 | 이미지·Pod 자원·DB/Redis 사양·입장 정책·부하 발생 위치·비용 예산 고정, 실제 중단 기준 확정 | 이 문서, `deploy/envs/dev/`, `docs/PHASE6_GKE_MONITORING.md` |
| 7-01 | 사전 인증 queue 지속 부하 runner 작성, 5 VU 예비 검사 | `scripts/load/`; 기존 `phase4-queue-admission-only.js`, `run-phase6-gke-queue.py` 참조 |
| 7-02 | 100 → 200 → 300 → 500 VU 후보 단계에서 한 단계씩 실행·회복·판정 | `docs/evidence/phase7-single-pod/`에 비밀값 없는 요약, 별도 측정 보고서 |
| 7-03 | 병목 가설을 한 번에 하나씩 검증하고 직전 정상 단계 재측정 | backend/자원 설정 및 측정 보고서; 변경 전후 조건 명시 |
| 7-04 | scheduler leadership·SSE fan-out·로그인 제한의 분산 제어 및 2 Pod 기능·장애 검증 | `backend/`, `deploy/`, 회귀 테스트 |
| 7-05 | 동일 시나리오로 HPA, Queue+HPA, Queue+HPA+노드 확장 비교 | `deploy/`, `infra/envs/dev/`, 비교 보고서 |

각 단계는 개념 → 예시 코드 → 작업 순서·경로 → 검증 결과 형식으로 기록한다.
완료 보고 후 문법·구조·오타·테스트·민감정보를 검증하고 PROGRESS/ROADMAP을 갱신한다.

## 부하 시나리오와 실행 전 gate

### 실행 절차 확정 — runner 구현 전

1. [저장소 검사](REPOSITORY_CHECKS.md)를 통과한 revision에서 기존 이미지·Pod 1개·입장 정책을 고정한다.
2. 대상 GKE dev, run ID, 전용 계정, 자원 사양, 부하 발생 위치와 비용/최대 실행 시간을 run manifest에 기록한다.
3. 각 단계 warm-up 1분·측정 5분·회복 최대 5분, 최대 500 VU로 제한한다. 신규 노드/DB 증설은 하지 않는다.
4. 예기치 않은 5xx/timeout >1% 또는 queue API p95 >2초가 60초 window에서 지속되면 중단한다.
   관측 실패·정합성 오류·OOM/재시작은 즉시 중단한다. p95는 단계 전체와 최근 window를 별도로 기록한다.
5. 5 VU 예비 검사 후 100/200/300/500 단계는 각각 별도 실행한다. 회복 검증 전 다음 단계로 넘어가지 않는다.
6. 5분 내 Ready·health·잔여 세션·오류가 회복하지 않으면 자동 재시도/증량 없이 원인을 조사한다.

위 기준을 적용할 rolling-window 감시·중단·finally cleanup은 새 runner에서 구현 후 검증해야 한다.
현재 burst runner로 대체 실행하지 않는다. 비용 금액 상한과 실제 계정 수는 실행 전 사용자와 확정하며
미정이면 부하를 시작하지 않는다. 이 문서 확정은 실행 승인이나 측정 완료가 아니다.

- 첫 실험은 사전 인증 queue REST lifecycle만 대상으로 하며 실제 예약·좌석을 변경하지 않는다.
- 현재 runner는 VU별 1회 실행하는 burst용이다. `VUS`만 늘려 지속 부하라고 부르지 않는다.
  반복 lifecycle·stage별 유지·중단 후 cleanup·토큰 유효기간을 검증한 별도 runner가 먼저 필요하다.
- 단계별 시간은 warm-up 1분, 유지 5분, 회복 최대 5분이다. 실행 전 비용·토큰 TTL·계정 수와
  실제 조건을 확인해 확정한다. 모든 단계를 자동 연속 실행하지 않는다.
- 중단 기준: 예기치 않은 5xx/timeout >1% 또는 queue API p95 >2초가
  1분 지속, Pod OOM/재시작, 정합성 오류, 복구 실패. 정합성 오류·OOM은 즉시 중단한다.
- 의도된 429·입장 대기는 별도 집계한다. 요청 실패율만으로 한계를 판단하지 않는다.
- CPU/throttling, 메모리, Hikari active/pending/timeouts, DB CPU/연결, Redis 지연,
  waiting/active, 요청률과 완료 lifecycle 수를 단계별 수집한다. 생성기 포화 여부도 확인한다.
- 각 단계 종료 후 health/readiness, 잔여 세션, 재시작, 지표 회복을 확인한다.
  실패 단계는 증량하지 않는다. 500 VU까지 통과해도 최대치가 아니라 검증한 하한이라고 기록한다.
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
