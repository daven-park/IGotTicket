# Backend Specification — 콘서트 티켓팅 시스템

현재 배포와 원격 실행은 [AWS 전환 기준](CLOUD_TRANSITION.md)을 따른다.
아래 Phase의 GCP 결과는 이전 검증 이력이며 AWS에서 재측정한 값으로 바꾸지 않는다.

> 백엔드 개발 시 이 문서를 우선 참조할 것.
> 학습 작업의 직접 작성·구현·리뷰 범위는 사용자의 현재 요청에 따른다. [작업 규칙](../AGENTS.md).

---

## 기술 스택

백엔드 회귀 테스트의 범위, 실행 위치, 커버리지 목표와 실제 검증 상태는
[테스트와 커버리지](BACKEND_TEST_COVERAGE.md)를 기준으로 확인한다.

| 항목 | 기술 |
|------|------|
| Language | Java 21 (LTS) |
| Framework | Spring Boot 4.0.6 |
| Database | PostgreSQL 16 |
| Cache / Queue | Redis 7.x |
| ORM | Spring Data JPA (Hibernate) |
| 인증 | Spring Security + JWT |
| 빌드 도구 | Gradle |
| 부하 테스트 | k6 또는 Locust |
| 모니터링 | Prometheus + Grafana (Phase 5) |

---

## 패키지 구조

```
src/main/java/com/ticketing/backend/
├── domain/
│   ├── auth/
│   │   ├── controller/
│   │   ├── service/
│   │   ├── dto/
│   │   └── entity/
│   ├── user/
│   ├── concert/
│   ├── booking/
│   ├── queue/          ← Phase 4 핵심
│   ├── inquiry/
│   └── admin/
├── global/
│   ├── config/         ← SecurityConfig, RedisConfig, JpaConfig
│   ├── exception/      ← GlobalExceptionHandler
│   ├── filter/         ← JwtAuthenticationFilter, QueueFilter
│   └── util/
└── TicketingApplication.java
```

---

## Phase별 구현 목표

### Phase 1 — 단순 구현 (보호 없음)
- 목표: 아무 보호 없는 티켓 예매 API 구현
- 구현 범위:
  - 회원가입 / 로그인 (JWT)
  - 콘서트 CRUD (더미 데이터)
  - 좌석 조회
  - 예매 API (동시성 보호 없음)
- 의도적 문제: 재고 음수, 중복 예매, DB 커넥션 풀 고갈
- 부하: k6 500 동시 요청

### Phase 2 — DB 동시성 해결
- 목표: 비관적 락 or 낙관적 락 적용
- `@Lock(LockModeType.PESSIMISTIC_WRITE)` or `@Version`
- 의도적 문제: 락 대기 타임아웃, 응답속도 급락

#### Phase 2 착수 가이드
- 우선 후보: 좌석 단위 비관적 락
  - `SeatRepository`에 `@Lock(PESSIMISTIC_WRITE)` 기반 `findByIdForUpdate(Long id)` 추가
  - `BookingService.createBooking()`에서 일반 `findById` 대신 잠금 조회 사용
  - 같은 좌석 중복 예매는 1건만 성공하고 나머지는 `409 Conflict`로 수렴하는지 확인
- 콘서트 잔여 좌석 정합성 보호
  - 1,000 VU 좌석 분산 테스트에서 서로 다른 seat row의 예매 6건은 성공했지만 `Concert.availableSeats` 감소가 일부 유실되는 것을 확인
  - concert 전체 비관적 락으로 예매를 직렬화하지 않고 `UPDATE ... SET available_seats = available_seats ± 1` 원자 연산으로 예매/취소 집계를 갱신
  - 예매 취소는 booking row를 비관적 잠금해 같은 예매의 중복 취소를 직렬화하고, 서로 다른 예매의 동시 취소는 concert 원자 증가로 합산
  - Flyway V3에서 실제 seat row/status를 기준으로 기존 `total_seats`, `available_seats`, `SOLD_OUT` 상태를 보정하고 범위 CHECK constraint를 추가
- 비교 실험
  - 구현 전/후 `scripts/load/phase1-single-seat.js`와 `scripts/load/phase1-concert-booking.js`를 같은 파라미터로 실행
  - 결과는 `docs/LOAD_TEST_SPEC.md` 실행 결과 기록과 `docs/ROADMAP.md` 요약 테이블에 남김

### Phase 3 — Redis 좌석 선점 + DB 최종 확정
- 목표: Redis `SET NX EX`와 Lua script로 좌석별 선점을 원자 처리해, 경쟁에서 진 요청을 DB lock까지 보내지 않는다.
- 구현: `booking:seat-reservation:{seatId}`의 요청별 `PENDING:{userId}:{reservationId}` TTL 90초 → DB commit 뒤 `CONFIRMED:{userId}` 전환 → DB rollback 시 owner 조건 pending key 해제
- 장애 정책: Redis 선점 연결 실패는 DB fallback 대신 503으로 fail-closed 처리한다. acquire timeout은 서버 반영 여부가 불확실하므로 같은 request owner일 때만 compare-delete하고, cleanup도 실패하면 TTL이 최종 제거한다.
- 상세 계약/검증: `docs/PHASE3_REDIS_RESERVATION.md`

### Phase 4 — 가상 대기실 (핵심)
- 목표: 콘서트별 Redis Queue + READY 입장 Token + Scheduler 구조로 예매 진입 트래픽을 제어한다.
- QueueAvailabilityService: active 정원이 찼거나 WAITING 세션이 있으면 `GET /api/concerts/{id}/availability`에서 `429`를 반환한다.
- QueueAdmissionFilter: JWT 인증 뒤 `POST /api/bookings`의 `X-Queue-Token`을 검증하고, 검증된 admission만 Controller에 전달한다.
- Scheduler: WAITING 세션을 READY로 전환하고 WAITING/READY 만료 세션을 정리한다.
- SSE: 상태·순번 변경을 전달하며 READY/EXPIRED는 terminal event 뒤 연결을 종료한다.
- 검증 상태: Testcontainers PostgreSQL 16/Redis 7 통합 테스트와 frontend E2E를 완료했다. 내부망 500 VU REST lifecycle·L4 spike·SSE 500 연결은 모두 enter/READY/exit 500/500/500, HTTP 실패 0으로 검증했다. 상세: `docs/PHASE4_LOAD_TEST_TROUBLESHOOTING.md`.

### Phase 5 — 관측성·정합성 검증 완료
- Prometheus endpoint, booking/queue metric contract, Grafana dashboard·alert 초안과 Dev VM 부하 결과를 고정했다.
- JWT revocation·queue availability·seat acquire Redis timeout은 503으로 수렴시키고, 불확실한 pending owner는 compare-delete + TTL로 정리했다.
- `develop-0046bd3` L2에서 booking/SOLD/available=6/6/0, HTTP 500=0, Redis `PENDING`=0을 검증했다. GKE Phase 6은 100 VU queue baseline까지 검증했으며 최대 capacity는 Phase 7 측정 대상이다.
- 다중 Pod의 Redis Pub/Sub SSE fan-out, 전역 login limiter, scheduler leadership은 Phase 7 확장의 선행 조건이다.

---

## Redis 구조 (Phase 4)

| Key 패턴 | Type | 용도 |
|----------|------|------|
| `queue:{concertId}:waiting` | Sorted Set | 콘서트별 대기 세션 UUID (score = 증가 순번) |
| `queue:{concertId}:active` | Set | READY 상태 세션 UUID |
| `queue:session:{uuid}` | Hash | 사용자·콘서트·상태·생성/READY 시각·현재 admission token |
| `queue:token:{token}` | String (TTL) | 입장 토큰 → 세션 UUID 매핑 |
| `queue:{concertId}:user:{userId}:session` | String | 사용자별 콘서트 현재 세션 UUID 인덱스 |
| `queue:{concertId}:sequence` | String | ZSET score용 증가 순번 |

---

## 동시성 처리 방식 (Phase별)

| Phase | 방식 | 특징 |
|-------|------|------|
| 1 | 없음 | 재고 음수 발생 |
| 2 | 비관적/낙관적 락 | 정합성 확보, 성능 저하 |
| 3 | Redis DECR | DB 부하 분산, 서버 과부하 |
| 4 | 가상 대기열 | 트래픽 자체를 제어 |

---

## 구현 내역

> 기능 구현 및 리뷰 완료 시 아래 테이블에 추가

| Phase | 기능 | 구현 방식 | 파일 위치 | 비고 |
|-------|------|----------|----------|------|
| 1 | JWT 인증 API | Spring Security Stateless + `JwtAuthenticationFilter` + `jjwt` | `backend/src/main/java/com/ticketing/backend/domain/auth/**`, `backend/src/main/java/com/ticketing/backend/global/{config,filter,util,security,response,exception}/**` | `signup/login/refresh/logout`, `/api/users/me` 포함 |
| 1 | 콘서트 CRUD + 좌석 조회 API | Spring Data JPA + `Pageable` 검색 + Service 트랜잭션 + DTO 검증(`@FutureOrPresent`) + 엔티티 감사 필드(`@CreatedDate/@LastModifiedDate`) + `seatPlans` 기반 좌석 자동 생성 | `backend/src/main/java/com/ticketing/backend/domain/concert/**` | `GET /api/concerts`, `GET /api/concerts/{id}`, `GET /api/concerts/{id}/seats`, `POST/PUT/DELETE /api/concerts`, 삭제 응답 `204`, `totalSeats/availableSeats`는 백엔드 계산, `SOLD_OUT`은 서버 자동 관리 |
| 1 | 예매 API (`POST/GET/DELETE`) | 인증 사용자 기반 Service 트랜잭션 + 좌석 잠금 + concert 잔여 좌석 SQL 원자 증감 + 충돌 예외(`409`) + 취소 booking 잠금 | `backend/src/main/java/com/ticketing/backend/domain/booking/**`, `backend/src/main/java/com/ticketing/backend/domain/concert/repository/ConcertRepository.java` | `POST /api/bookings`, `GET /api/bookings/me`, `DELETE /api/bookings/{id}`, 서로 다른 좌석의 동시 예매/취소에도 집계 유실 방지 |
| 1 | DB schema·초기 시드 migration | Flyway `V1` 초기 스키마 + `V2` 개발 seed + `V3` seat 기반 집계 보정/constraint, Hibernate `ddl-auto=validate` | `backend/src/main/resources/db/migration/` | V2 수동 seed 및 과거 동시 갱신의 concert 집계를 실제 seat 상태로 복구 |
| 2 | 예매 좌석 비관적 락 | `SeatRepository.findByIdForUpdate()` + `SeatService.lockAvailableSeat()` + `BookingService.createBooking()`에서 잠금 조회 사용 | `backend/src/main/java/com/ticketing/backend/domain/concert/{repository/SeatRepository.java,service/SeatService.java}`, `backend/src/main/java/com/ticketing/backend/domain/booking/service/BookingService.java` | 같은 좌석 동시 예매는 DB row lock으로 직렬화, `AVAILABLE -> SOLD` 직접 확정, HOLD는 Phase 4 선점 플로우에서 사용 예정 |
| 2 | Phase 1/2 검증 게이트 | JUnit service tests + k6 inspect script | `backend/src/test/java/com/ticketing/backend/domain/{concert,booking}/**`, `scripts/test/phase1-phase2-gate.sh`, `scripts/load/phase2-seat-lock-smoke.js` | 외부 DB 없이 11개 테스트 통과, k6 5개 스크립트 inspect 통과 |
| 4 | Virtual Room backend | 콘서트별 Redis Queue, Scheduler/SSE, single READY token, Booking QueueAdmissionFilter, availability 429 | `backend/src/main/java/com/ticketing/backend/domain/queue/**`, `backend/src/main/java/com/ticketing/backend/global/filter/QueueAdmissionFilter.java` | 단일 인스턴스 기준 구현 완료; Lua 원자화·분산 락은 Phase 5 |
| 4 | Queue 통합 테스트 | Testcontainers PostgreSQL 16 + Redis 7, MockMvc JWT/filter 검증 | `backend/src/test/java/com/ticketing/backend/{support,domain/queue}/**` | 세션 lifecycle/만료/소유권, Token 단일 소비, 예매 차단·성공 경로 검증 완료 |
| - | 외부 공연 수집 (AGG, 브랜치) | 멜론 JSON·YES24 Jsoup 수집기 + 출처별 pacer, `(source, externalId)` upsert, 출처별 cron + ShedLock JDBC, `GET /api/external-concerts` | `backend/src/main/java/com/ticketing/backend/domain/aggregator/**`, `V7__create_external_concerts_and_shedlock.sql` | [명세](CONCERT_AGGREGATOR_SPEC.md). 기본 비활성, 원격 red/green·커버리지 미실행. ShedLock은 다중 Pod gate 통과가 아님 |
