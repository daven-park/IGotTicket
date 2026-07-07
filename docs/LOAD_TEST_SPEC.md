# Load Test Specification — 콘서트 티켓팅 시스템

> 목적: Phase별 문제와 해결 효과를 같은 시나리오로 재현하고 기록한다.
> 도구: k6 우선, 필요 시 Locust 보조.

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

`docs/ROADMAP.md`의 "부하 테스트 결과 기록" 테이블에도 요약을 남긴다.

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
├── phase1-single-seat.js
├── phase1-concert-booking.js
├── phase4-queue-enter.js
└── spike-queue.js
```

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

