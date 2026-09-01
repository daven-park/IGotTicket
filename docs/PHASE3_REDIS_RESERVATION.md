# Phase 3 Redis 좌석 선점

## 전환 근거

Phase 2 단일 좌석 경쟁에서 50 VU / 30초는 약 100.42 req/s, p95 606.54ms로 통과했지만, 100 VU / 30초는 약 5.02 req/s, p95 50.55s로 실패했다. backend 로그에는 `HikariPool-1 (total=10, active=10, idle=0, waiting=23~27)`이 남았다.

따라서 75 VU 경계 측정은 생략하고, 이미 확인된 50 VU 안정·100 VU 포화 비교를 Phase 3 전 기준선으로 사용한다.

## 설계

```text
POST /api/bookings
  → Redis SET NX EX (seat key, PENDING:userId:reservationId, 90s)
  → 실패: 409, DB 조회·PESSIMISTIC_WRITE 미진입
  → 성공: 사용자/좌석 DB 조회 및 DB row lock으로 최종 확정
  → DB commit 성공: Redis 값을 CONFIRMED:userId로 전환
  → DB 예외/rollback: PENDING key만 owner 조건으로 삭제
  → 예매 취소 commit 성공: CONFIRMED key 삭제
```

## 주요 코드 — DB-only 경로와 Redis 선점 경로

### Before: 모든 요청이 DB transaction과 row lock에 진입

```java
// BookingService (Redis 도입 전)
@Transactional
public BookingResponse createBooking(Authentication authentication, BookingCreateRequest request) {
    User user = findAuthenticatedUser(authentication);
    Seat seat = seatService.lockAvailableSeat(request.concertId(), request.seatId());
    Concert concert = seat.getConcert();

    validateBookable(concert, seat);
    seat.confirm();
    concert.decreaseAvailableSeats();

    Booking booking = Booking.builder()
            .user(user).concert(concert).seat(seat).totalPrice(seat.getPrice()).build();
    try {
        return BookingResponse.from(bookingRepository.save(booking));
    } catch (DataIntegrityViolationException e) {
        throw new BookingConflictException("이미 예약된 좌석입니다.");
    }
}
```

```java
// SeatRepository — PostgreSQL row-level lock
@Lock(LockModeType.PESSIMISTIC_WRITE)
@Query("select s from Seat s where s.id = :seatId")
Optional<Seat> findByIdForUpdate(@Param("seatId") Long seatId);

// SeatService
@Transactional
public Seat lockAvailableSeat(Long concertId, Long seatId) {
    Seat seat = seatRepository.findByIdForUpdate(seatId)
            .orElseThrow(() -> new EntityNotFoundException("좌석을 찾을 수 없습니다. id=" + seatId));
    if (!seat.getConcert().getId().equals(concertId)) {
        throw new IllegalArgumentException("선택한 좌석이 해당 콘서트에 속하지 않습니다.");
    }
    if (seat.getStatus() != SeatStatus.AVAILABLE) {
        throw new BookingConflictException("이미 예약된 좌석입니다. 현재 상태: " + seat.getStatus());
    }
    return seat;
}
```

### After: Redis에서 한 명만 선점하고, 그 요청만 DB transaction에 진입

```java
// SeatReservationService — Redis SET NX EX를 Lua로 원자 실행
private static final DefaultRedisScript<Long> ACQUIRE_SCRIPT = new DefaultRedisScript<>("""
        if redis.call('SET', KEYS[1], ARGV[1], 'NX', 'EX', ARGV[2]) then
          return 1
        end
        return 0
        """, Long.class);

public Reservation tryReserve(Long seatId, Long userId) {
    String pendingValue = pendingValue(userId);
    try {
        Long result = redisTemplate.execute(
                ACQUIRE_SCRIPT, List.of(key(seatId)), pendingValue,
                String.valueOf(Math.max(1, reservationTtl.toSeconds()))
        );
        if (Long.valueOf(1L).equals(result)) {
            count("acquired");
            return new Reservation(seatId, pendingValue, confirmedValue(userId));
        }
        count("rejected");
        return null;
    } catch (DataAccessException e) {
        count("unavailable");
        throw new ReservationUnavailableException("좌석 선점 시스템에 연결할 수 없습니다.", e);
    }
}
```

```java
// BookingService — @Transactional 없음. Redis 패배자는 DB를 호출하지 않는다.
public BookingResponse createBooking(Authentication authentication, BookingCreateRequest request) {
    AuthenticatedUser authenticatedUser = authenticatedUser(authentication);
    SeatReservationService.Reservation reservation = seatReservationService.tryReserve(
            request.seatId(), authenticatedUser.getId());
    if (reservation == null) {
        throw new BookingConflictException("이미 예약 진행 중이거나 판매된 좌석입니다.");
    }

    try {
        BookingResponse response = bookingPersistenceService.createBooking(authenticatedUser.getId(), request);
        seatReservationService.confirm(reservation); // DB commit 성공 뒤 CONFIRMED 전환
        return response;
    } catch (BookingConflictException e) {
        seatReservationService.confirm(reservation); // DB가 SOLD라면 Redis에도 cache
        throw e;
    } catch (RuntimeException e) {
        seatReservationService.releasePending(reservation); // rollback 보상
        throw e;
    }
}

// 별도 Spring bean: Redis 선점 성공 요청만 이 DB transaction을 연다.
@Transactional
public BookingResponse createBooking(Long userId, BookingCreateRequest request) {
    User user = userRepository.findById(userId)
            .orElseThrow(() -> new EntityNotFoundException("사용자를 찾을 수 없습니다. id=" + userId));
    Seat seat = seatService.lockAvailableSeat(request.concertId(), request.seatId());
    // validate → seat.confirm → concert.decreaseAvailableSeats → bookingRepository.save
}
```

핵심은 Redis 호출을 같은 `@Transactional` 메서드 안에 두지 않는 것이다. 그렇게 하면 transaction/DB connection이 Redis 선점보다 먼저 열려 패배 요청도 Hikari pool을 점유한다. `BookingPersistenceService`라는 별도 bean으로 분리해 Spring proxy가 **선점 성공자에게만** transaction을 만들도록 했다.

## Redis key 계약

| Key | 값 | TTL | 의미 |
|---|---|---:|---|
| `booking:seat-reservation:{seatId}` | `PENDING:{userId}:{reservationId}` | 90초 | DB 확정 중인 요청별 단일 선점자. timeout 보상 삭제가 다른 요청을 지우지 않도록 UUID owner 사용 |
| 같은 key | `CONFIRMED:{userId}` | 없음 | DB에 확정된 판매 좌석 cache |

- Lua script로 owner 조건 확인과 key 변경/삭제를 원자 처리한다.
- PostgreSQL이 최종 source of truth다. Redis 재시작 또는 confirmed key 유실 뒤 첫 요청만 DB에서 재검증하며, SOLD 상태가 확인되면 confirmed key를 다시 만든다.
- Redis 초기 선점 자체에 연결할 수 없으면 DB로 우회하지 않고 `503 Service Unavailable`을 반환한다. DB pool 포화를 피하기 위한 fail-closed 정책이다.
- 이 단계는 좌석 선점이며 가상 대기실·입장 token·SSE는 Phase 4 범위다.

## 관측 지표

Micrometer counter `booking.reservation`는 Prometheus에서 `booking_reservation_total`로 노출된다.

```promql
sum by (outcome) (rate(booking_reservation_total[$__rate_interval]))
```

| outcome | 의미 |
|---|---|
| `acquired` | Redis에서 선점 성공, DB 확정 경로로 진입 |
| `rejected` | 이미 PENDING/CONFIRMED여서 DB 미진입 |
| `confirmed` | DB commit 뒤 confirmed key 반영 |
| `released` | DB 처리 실패 또는 rollback 뒤 pending key 해제 |
| `unavailable` | Redis 선점 시 연결 실패, 503 반환 |
| `confirm_failed` / `release_failed` | DB 확정 뒤 Redis 동기화 실패. TTL/후속 DB 검증으로 보완 대상 |

## 완료 검증과 회귀 게이트

### 자동 회귀 게이트

```bash
scripts/test/phase3-redis-gate.sh
```

- backend unit test: Redis 거절/장애 시 DB transaction에 진입하지 않는지, DB 실패 시 pending key를 해제하는지, 예매 취소 시 confirmed key를 해제하는지 검증한다.
- exception handler test: Redis 장애를 `503 Service Unavailable`로 반환하는지 검증한다.
- k6 inspect: 단일 좌석 스크립트의 문법을 검사한다.

`phase1-single-seat.js`의 global expected status에 로그인 성공 `200`도 넣었다. 이전에는 setup 로그인 1건이 `http_req_failed=1`로 잘못 집계됐지만, 이제 예매 결과와 k6 failure metric이 일치한다.

### 실제 100 VU 검증 결과

새 `AVAILABLE` 좌석으로 재측정한 k6 console summary 발췌:

```text
booking_created
✓ 'count<=1' count=1

http_req_duration
✓ 'p(95)<10000' p(95)=308.89ms

booking_conflict...............: 11936  387.075756/s
booking_created................: 1      0.032429/s
http_req_duration..............: avg=150.35ms med=107.88ms max=3.99s p(90)=248.7ms p(95)=308.89ms
http_req_failed................: 0.00%  1 out of 11938
http_reqs......................: 11938  387.140614/s
iterations.....................: 11937  387.108185/s
```

테스트 직후 Prometheus 증거:

| PromQL | 관측값 | 해석 |
|---|---:|---|
| `sum by (outcome) (increase(booking_reservation_total[5m]))` | acquired 약 1, rejected 약 12,347, confirmed 약 1, unavailable 0 | 한 요청만 DB 확정 경로로 들어가고 경쟁 요청은 Redis에서 차단 |
| `max_over_time(hikaricp_connections_pending[5m])` | 0 | DB connection 대기 없음 |
| `max_over_time(hikaricp_connections_active[5m])` | 1 | 선점 성공 요청만 DB 사용 |
| `max_over_time(pg_stat_activity_count{wait_event_type="Lock"}[5m])` | 시계열 없음 | 관측된 PostgreSQL lock wait 0 |

> 위 k6 출력의 `http_req_failed=1`은 수정 전 스크립트 실행 결과다. setup 로그인 200을 expected status에 추가한 뒤에는 같은 오탐이 발생하지 않는다. `booking_unexpected=0`이며 예매 API는 201 한 건과 409만 반환했다.

### Before / After 비교

| 항목 | Phase 2: DB 비관적 락만 | Phase 3: Redis 선점 후 DB 최종 확정 | 변화 |
|---|---:|---:|---:|
| 조건 | 100 VU / 30초 | 100 VU / 30초, 새 AVAILABLE 좌석 | 동일 시나리오 |
| 성공 예매 | 1 | 1 | 중복 판매 없음 |
| p95 응답시간 | 50.55초 | 308.89ms | 약 **99.4% 감소** |
| 처리량 | 5.02 req/s | 387.14 req/s | 약 **77배 증가** |
| Hikari pending | 23~27 대기 후 timeout | 0 | DB connection 대기 제거 |
| PostgreSQL lock wait | 경쟁 요청이 lock 대기 | 0 | 패배 요청의 DB lock 진입 제거 |

### Redis 장애 수동 검증 절차

이 검증은 dev VM에서만 수행한다. Redis를 중단하는 동안에는 예매 API가 fail-closed `503`을 반환해야 하며, DB로 우회하면 안 된다.

```bash
# VM SSH 세션에서: Redis만 잠시 중단
docker stop ticketing-redis

# 로컬 터미널에서: 인증 token 발급 뒤 예매 요청
curl -i -X POST "$BASE_URL/api/bookings" \
  -H 'Content-Type: application/json' \
  -H "Authorization: Bearer $TOKEN" \
  -d '{"concertId":1,"seatId":<AVAILABLE_SEAT_ID>}'

# 기대: HTTP/1.1 503, 좌석 선점 시스템 일시 장애 메시지
# Prometheus: unavailable 증가, Hikari pending과 PostgreSQL lock wait는 증가하지 않음

# VM SSH 세션에서: Redis 복구
docker start ticketing-redis
```

Redis 장애 시 stack trace를 요청마다 남기지 않고 한 줄 warn으로 기록해, 장애 중 로그 I/O가 backend를 추가로 압박하지 않도록 했다.

### 남은 운영 범위

Phase 3의 단일 좌석 선점 목표는 완료했다. Redis persistence/HA, 독립 Redis 인프라, 대규모 요청의 admission control은 범위 밖이며 각각 Phase 6 인프라 전환과 Phase 4 Virtual Room에서 다룬다.

## 구현 보정 기록

첫 100 VU 실행에서 p95 26.77초, Hikari pending 최대 59가 관찰됐다. backend 로그에는 Redis `EVALSHA` command timeout도 있었지만, 더 근본적으로 `BookingService.createBooking()`의 Spring transaction이 Redis 선점보다 먼저 시작돼 경쟁 요청도 DB connection pool을 얻으려는 문제가 확인됐다.

이를 수정해 Redis 선점은 트랜잭션 밖의 `BookingService`에서 수행하고, 선점 성공 요청만 별도 `BookingPersistenceService`의 `@Transactional` 메서드로 DB에 진입하게 했다. 따라서 이 첫 결과는 Phase 2와의 성능 비교값으로 사용하지 않으며, 수정 배포 뒤 새 좌석으로 100 VU를 다시 측정한다.
