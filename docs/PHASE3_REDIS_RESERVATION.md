# Phase 3 Redis 좌석 선점

## 전환 근거

Phase 2 단일 좌석 경쟁에서 50 VU / 30초는 약 100.42 req/s, p95 606.54ms로 통과했지만, 100 VU / 30초는 약 5.02 req/s, p95 50.55s로 실패했다. backend 로그에는 `HikariPool-1 (total=10, active=10, idle=0, waiting=23~27)`이 남았다.

따라서 75 VU 경계 측정은 생략하고, 이미 확인된 50 VU 안정·100 VU 포화 비교를 Phase 3 전 기준선으로 사용한다.

## 설계

```text
POST /api/bookings
  → Redis SET NX EX (seat key, PENDING:userId, 90s)
  → 실패: 409, DB 조회·PESSIMISTIC_WRITE 미진입
  → 성공: 사용자/좌석 DB 조회 및 DB row lock으로 최종 확정
  → DB commit 성공: Redis 값을 CONFIRMED:userId로 전환
  → DB 예외/rollback: PENDING key만 owner 조건으로 삭제
  → 예매 취소 commit 성공: CONFIRMED key 삭제
```

## Redis key 계약

| Key | 값 | TTL | 의미 |
|---|---|---:|---|
| `booking:seat-reservation:{seatId}` | `PENDING:{userId}` | 90초 | DB 확정 중인 단일 선점자 |
| 같은 key | `CONFIRMED:{userId}` | 없음 | DB에 확정된 판매 좌석 cache |

- Lua script로 owner 조건 확인과 key 변경/삭제를 원자 처리한다.
- PostgreSQL이 최종 source of truth다. Redis 재시작 또는 confirmed key 유실 뒤 첫 요청만 DB에서 재검증하며, SOLD 상태가 확인되면 confirmed key를 다시 만든다.
- Redis 초기 선점 자체에 연결할 수 없으면 DB로 우회하지 않고 `503 Service Unavailable`을 반환한다. DB pool 포화를 피하기 위한 fail-closed 정책이다.
- 이 단계는 좌석 선점이며 가상 대기실·입장 token·SSE는 Phase 4 범위다.

## 관측 지표

Micrometer counter `booking.reservation.requests`는 Prometheus에서 `booking_reservation_requests_total`로 노출된다.

```promql
sum by (outcome) (rate(booking_reservation_requests_total[$__rate_interval]))
```

| outcome | 의미 |
|---|---|
| `acquired` | Redis에서 선점 성공, DB 확정 경로로 진입 |
| `rejected` | 이미 PENDING/CONFIRMED여서 DB 미진입 |
| `confirmed` | DB commit 뒤 confirmed key 반영 |
| `released` | DB 처리 실패 또는 rollback 뒤 pending key 해제 |
| `unavailable` | Redis 선점 시 연결 실패, 503 반환 |
| `confirm_failed` / `release_failed` | DB 확정 뒤 Redis 동기화 실패. TTL/후속 DB 검증으로 보완 대상 |

## 검증 계획

PR 배포 후 새 `AVAILABLE` 좌석에 대해 동일한 `phase1-single-seat.js`를 50·100·500 VU 조건으로 실행한다.

1. `booking_created <= 1` 및 DB booking/seat 상태로 중복 성공이 없는지 확인한다.
2. 100 VU에서 `rejected`가 증가하고 Hikari `pending`, PostgreSQL lock wait가 Phase 2보다 줄어드는지 비교한다.
3. Redis를 의도적으로 중단한 smoke에서 API가 503으로 빠르게 실패하고 Hikari pending이 증가하지 않는지 확인한다.
4. 예매 취소 뒤 같은 좌석을 다시 예매해 confirmed key가 commit 뒤 해제되는지 확인한다.

## 구현 보정 기록

첫 100 VU 실행에서 p95 26.77초, Hikari pending 최대 59가 관찰됐다. backend 로그에는 Redis `EVALSHA` command timeout도 있었지만, 더 근본적으로 `BookingService.createBooking()`의 Spring transaction이 Redis 선점보다 먼저 시작돼 경쟁 요청도 DB connection pool을 얻으려는 문제가 확인됐다.

이를 수정해 Redis 선점은 트랜잭션 밖의 `BookingService`에서 수행하고, 선점 성공 요청만 별도 `BookingPersistenceService`의 `@Transactional` 메서드로 DB에 진입하게 했다. 따라서 이 첫 결과는 Phase 2와의 성능 비교값으로 사용하지 않으며, 수정 배포 뒤 새 좌석으로 100 VU를 다시 측정한다.
