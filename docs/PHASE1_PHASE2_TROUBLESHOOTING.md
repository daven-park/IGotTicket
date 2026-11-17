# Phase 1/2 Concert & Seat Troubleshooting Report

## 목적

콘서트/좌석/예매 MVP가 GCP dev VM에 배포 가능한 수준인지 확인하고, Phase 1의 기본 API 동작과 Phase 2의 좌석 단위 동시성 보호가 회귀하지 않도록 검증 게이트를 만든다.

## 범위

| 영역 | 포함 | 비고 |
|------|------|------|
| 콘서트 목록/상세/좌석 조회 | 포함 | Phase 1 공개 API smoke 대상 |
| 예매 생성 | 포함 | Phase 1/2 핵심 경로 |
| 좌석 중복 예매 방지 | 포함 | Phase 2 `PESSIMISTIC_WRITE` 검증 |
| 대규모 500/1000 VU 실측 | 부분 완료 | 500 VU 단일 좌석 정합성/포화 현상 기록, 1000 VU 좌석 분산은 대기 |
| Redis 대기열 | 제외 | Phase 4 범위 |

## 구현/검증 변경

| 항목 | 내용 | 파일 |
|------|------|------|
| 외부 DB 없는 테스트 게이트 | `@SpringBootTest` context load를 순수 main method loadability 테스트로 변경해 로컬 PostgreSQL 미기동에 영향받지 않게 함 | `backend/src/test/java/com/ticketing/backend/BackendApplicationTests.java` |
| 예매 서비스 단위 테스트 | 잠금된 좌석 확정, unique 충돌 409 매핑, SOLD_OUT 콘서트 예매 거부 검증 | `backend/src/test/java/com/ticketing/backend/domain/booking/service/BookingServiceTest.java` |
| Phase 2 k6 smoke | 좌석 락 적용 후 같은 좌석 경쟁에서 `201/409`만 허용하고 성공 수 `<=1` 검증 | `scripts/load/phase2-seat-lock-smoke.js` |
| 로컬 게이트 스크립트 | backend test + k6 inspect를 한 번에 실행 | `scripts/test/phase1-phase2-gate.sh` |

## 현재 검증 결과

### Local validation gate

실행 명령:

```bash
scripts/test/phase1-phase2-gate.sh
```

결과:

| 항목 | 결과 |
|------|------|
| backend unit/service tests | PASS |
| 총 테스트 수 | 11 |
| 실패/에러 | 0 / 0 |
| k6 script inspect | PASS |
| 검증 스크립트 | `phase1-smoke.js`, `phase1-single-seat-smoke.js`, `phase1-single-seat.js`, `phase1-concert-booking.js`, `phase2-seat-lock-smoke.js` |

테스트 세부:

| Test class | tests | failures | errors | time |
|------------|------:|---------:|-------:|-----:|
| `BackendApplicationTests` | 1 | 0 | 0 | 0.071s |
| `BookingServiceTest` | 3 | 0 | 0 | 2.823s |
| `ConcertServiceTest` | 3 | 0 | 0 | 0.293s |
| `SeatServiceTest` | 4 | 0 | 0 | 0.047s |

### Existing VM smoke numbers

기존 VM baseline에서 기록된 수치:

| Scenario | 환경 | VU / duration | 주요 수치 | 결과 |
|----------|------|---------------|-----------|------|
| Phase 1 Smoke | GCE `e2-micro`, Docker Compose | 5 VU / 30s | 369 requests, 11.87 req/s, p95 199.62ms, error 0% | 공개 API 정상 |
| Phase 1 Single Seat Smoke | GCE `e2-micro`, Docker Compose | 10 VU / 10s | 201 1건, 409 89건, unexpected 0, p95 935.99ms | 같은 좌석 중복 성공 없음 |

> 위 VM smoke는 대규모 부하가 아니라 MVP 배포/정합성 확인용 smoke 수치다. 500/1000 VU 정식 수치는 GitHub Actions image 배포 후 같은 스크립트로 재측정한다.

## 트러블슈팅 기록

### 1. 전체 테스트가 PostgreSQL 미기동 때문에 실패

| 항목 | 내용 |
|------|------|
| 증상 | `./gradlew test` 실행 시 `BackendApplicationTests.contextLoads()`가 `Connection refused`로 실패 |
| 원인 | `@SpringBootTest`가 전체 ApplicationContext를 띄우면서 `application.yml`의 PostgreSQL datasource에 실제 연결을 시도 |
| 판단 | 이 테스트는 콘서트/좌석 비즈니스 검증보다 외부 인프라 상태에 더 민감해 PR/로컬 게이트를 불안정하게 만듦 |
| 조치 | `BackendApplicationTests`를 main method loadability 테스트로 축소하고, 도메인 서비스 단위 테스트로 핵심 로직을 검증 |
| 결과 | 외부 DB 없이 `./gradlew test` PASS |

### 2. 좌석 중복 예매 방지 기준 정리

| 항목 | 내용 |
|------|------|
| 핵심 정합성 기준 | 같은 좌석은 동시에 2건 이상 성공하면 안 된다 |
| 적용 방식 | `SeatRepository.findByIdForUpdate()` + `PESSIMISTIC_WRITE` + `SeatService.lockAvailableSeat()` |
| 예매 흐름 | 좌석 row lock → concert/seat 검증 → `Seat.confirm()` → booking 저장 |
| 보조 안전장치 | `bookings.seat_id` unique constraint 충돌은 `BookingConflictException`으로 변환 |
| 검증 | `SeatServiceTest`, `BookingServiceTest`, `phase2-seat-lock-smoke.js` |

### 3. Concert 전체 lock은 보류

| 항목 | 내용 |
|------|------|
| 검토 사항 | `Concert.availableSeats` 감소를 위해 concert row까지 lock할지 여부 |
| 결정 | Phase 2 MVP에서는 좌석 중복 방지를 우선하고 concert 전체 lock은 보류 |
| 이유 | 서로 다른 좌석 예매까지 하나의 concert row lock으로 직렬화하면 처리량 저하가 커짐 |
| 현재 기준 | 예매 성공 여부의 source of truth는 `Seat.status`; `availableSeats`는 조회/표시용 비정규화 값으로 취급 가능 |
| 다음 조치 | GCP dev VM에서 Scenario B 실행 후 lost update가 실제 관찰되면 atomic update 또는 조회 시 count 전략으로 개선 |

### 4. 500 VU 단일 좌석 부하에서 단일 VM과 관측성 스택이 함께 포화

| 항목 | 내용 |
|------|------|
| 날짜 | 2026-07-27 |
| 환경 | GCE dev VM `e2-micro`, Docker Compose (backend, PostgreSQL, Redis, Prometheus, Grafana, Loki, Promtail, cAdvisor 동거) |
| 실행 | `phase1-single-seat.js`, concert `1`, seat `3`, 500 VU, 1분 |
| k6 결과 | 524 requests, 약 6.47 req/s, p95 59.94s, `http_req_failed` 94.65% |
| 예매 결과 | 성공 1건, 409 conflict 27건, timeout 기반 unexpected 495건 |
| 사후 정합성 | seat `3=SOLD`, booking id `2` 1건, seat `2`의 기존 예매와 합쳐 concert `availableSeats=10`; 중복 예매/음수 재고 없음 |
| 판정 | 좌석 락 정합성은 확인됐지만, timeout이 다수이므로 L1 full-load 가용성 기준은 미통과 |

#### 증상

- 500개의 동시 예매 요청이 대부분 기본 60초 request timeout으로 종료됐다.
- 첫 번째 500 VU 시도에서는 10초부터 k6 → Prometheus remote-write flush가 5초를 넘겼고, 이후 timeout, connection reset, 로컬 SSH/IAP 터널의 `localhost:9090 connection refused`가 순서대로 발생했다.
- 같은 부하를 다시 실행한 두 번째 시도에서는 k6 remote-write 오류가 출력되지 않았으나, backend 예매 요청의 timeout은 여전히 대량 발생했다.
- Grafana 조회 지연도 함께 관찰됐다. 같은 VM에 수집·저장·시각화 컴포넌트를 두면 관측성 스택도 애플리케이션과 CPU, 메모리, 디스크 I/O를 경쟁한다.

#### 원인 판단

`PESSIMISTIC_WRITE` 좌석 락이 깨진 것이 아니라 단일 `e2-micro` VM의 처리 용량을 초과한 현상으로 판단한다. 처리 완료된 요청은 1건의 `201 Created`와 27건의 `409 Conflict`로 분류됐으며, 사후 API 확인에서도 같은 좌석의 booking은 1건뿐이었다. 반면 다수 요청은 락/DB/애플리케이션 처리 대기 중 client timeout에 도달했다.

Prometheus와 Grafana도 같은 VM에 있으므로, remote-write 또는 Grafana가 응답하지 않는 구간은 "메트릭이 없음"이 아니라 관측 파이프라인도 포화됐을 가능성을 뜻한다. `localhost:9090 connection refused`는 Prometheus 자체 중단뿐 아니라 로컬 SSH/IAP 터널 단절로도 발생할 수 있으므로, 두 원인을 구분하려면 컨테이너 start time과 외부 health check를 함께 확인해야 한다.

#### 확인 방법

```promql
container_start_time_seconds{
  name=~".*ticketing-(backend|postgres|redis|prometheus|grafana).*"
}
```

```promql
changes(container_start_time_seconds{name=~".*ticketing-(backend|postgres|redis).*"}[$__range])
```

- 모든 start time이 같은 시각에 변경됐으면 VM/Compose 재기동을 의심한다.
- backend만 변경됐으면 애플리케이션 컨테이너 재시작이다.
- start time 변화 없이 외부 health와 k6가 timeout이면 실행 중 컨테이너의 자원 포화/요청 적체로 분류한다.

#### 후속 조치

1. 새 `AVAILABLE` 좌석으로 50 → 100 → 200 VU를 실행해 timeout 없이 `201` 1건과 `409` 다수로 끝나는 안정 구간을 기록한다.
2. 500 VU 결과는 "정합성 유지, 단일 VM 가용성 실패" baseline으로 보존한다. timeout을 409로 분류해 통과 처리하지 않는다.
3. VM 밖의 uptime probe 또는 Cloud Monitoring을 추가해, 애플리케이션과 observability 컨테이너가 함께 포화돼도 응답 불가 시간과 회복 시간을 남긴다.
4. Phase 5/GKE 이전에는 Prometheus/Grafana/Loki를 대상 애플리케이션과 별도 장애 도메인으로 분리하는 방안을 비교한다.

### 5. 50 VU는 통과했지만 100 VU에서 HikariCP connection pool 포화

| 항목 | 50 VU 안정 구간 | 100 VU 포화 구간 |
|------|------:|------:|
| 실행 | 같은 좌석, 30초 | 같은 좌석, 30초 |
| 처리량 | 3,072 requests, 100.42 req/s | 274 requests, 5.02 req/s |
| 응답 시간 | avg 389.76ms, p95 606.54ms | avg 14.24s, p95 50.55s |
| 예매 정합성 | created 1, conflict 3,070 | created 1, conflict 242 |
| 서버 압박 응답 | 없음 (`unexpected=0`) | 30건 (`booking_unexpected`) |
| threshold | PASS (`p95 < 10s`) | FAIL (`p95 < 10s`) |

#### 로그 증거

100 VU 실행 뒤 dev VM의 `ticketing-backend` 컨테이너 로그를 직접 조회해 다음 오류를 확인했다. 시간은 Docker 로그의 UTC 기준이며, KST로는 2026-08-03 14:01:59이다.

```text
2026-08-03T05:01:59.061916490Z
Caused by: java.sql.SQLTransientConnectionException:
HikariPool-1 - Connection is not available, request timed out after 30077ms
(total=10, active=10, idle=0, waiting=27)

2026-08-03T05:01:59.178736508Z
Caused by: java.sql.SQLTransientConnectionException:
HikariPool-1 - Connection is not available, request timed out after 30278ms
(total=10, active=10, idle=0, waiting=23)
```

로그에는 인증 정보, 요청 본문, DB 접속 문자열을 포함하지 않고 exception의 원인 행만 발췌했다. `maximum-pool-size=10`인 connection pool이 모두 사용 중이었고, 추가 23~27개 요청이 connection을 기다리다 약 30초 후 실패했다. 이 시점의 k6 p95 50.55초와도 일치한다.

재확인 명령(Dev VM 내부 권한이 있는 환경에서 실행):

```bash
sudo docker logs --timestamps --tail 500 ticketing-backend 2>&1 \
  | grep 'HikariPool-1 - Connection is not available'
```

#### 원인과 해석

현재 예매 경로는 각 요청이 사용자 조회와 `SeatRepository.findByIdForUpdate()`를 수행한다. 같은 좌석을 향한 요청은 `PESSIMISTIC_WRITE` row lock을 기다리는 동안 DB connection을 점유할 수 있다. 따라서 흐름은 다음과 같다.

```text
동시 예매 요청 → DB connection 획득 → 좌석 row lock 대기/확인
→ pool 10개 모두 active → 후속 요청은 pool 대기 → connection timeout → 지연·5xx
```

PostgreSQL CPU가 낮게 보인 것은 DB가 유휴라는 뜻이 아니다. 이 경우 병목은 CPU 연산보다 row lock 및 connection 대기이므로, DB CPU 대신 Hikari active/idle/waiting과 PostgreSQL lock wait를 함께 봐야 한다. 50 VU에서 backend CPU가 약 114%까지 오른 것도 단일 VM의 backend 처리 부담이 이미 큰 상태였음을 보여 준다.

#### 판단 및 다음 조치

- `maximum-pool-size`만 늘리지 않는다. 동일한 e2-micro VM에서는 더 많은 lock 대기 요청이 DB에 유입되어 상황을 악화시킬 수 있다.
- 현 시점의 재현 가능한 안정 기준은 **50 VU / 30초**다. 100 VU는 가용성 기준을 통과하지 못한 capacity knee로 기록한다.
- 정확한 경계가 필요하면 75 VU를 30초로 한 번만 측정한다. 100 → 200 VU 확대는 현재 구조의 문제를 반복 확인할 뿐이므로, Redis 기반 선점/TTL/보상 설계를 적용한 뒤 전후 비교 목적으로 진행한다.
- Phase 3에서는 Redis에서 좌석 선점을 원자적으로 판정하고, 선점 실패 요청을 DB lock까지 보내지 않는 구조를 구현한다. DB 저장 실패 시 Redis rollback, TTL 만료 및 정합성 보정, 관련 메트릭을 함께 둔다.

## 현재 합격 기준

| Gate | 기준 | 상태 |
|------|------|------|
| Phase 1 API smoke | health/concert/seats k6 script가 inspect 가능하고 기존 VM smoke 0% error | PASS |
| Phase 1 booking smoke | 같은 좌석 smoke에서 201 1건, 409 나머지, unexpected 0 | PASS(기존 VM 수치) |
| Phase 2 unit gate | seat lock, booking conflict, concert/seat validation 단위 테스트 통과 | PASS |
| Phase 2 k6 readiness | 좌석 락 smoke script threshold 정의 및 inspect 통과 | PASS |
| Phase 2 full load | 단일 좌석 경쟁 시 정합성 및 가용성 재측정 | PARTIAL — 50 VU 안정, 100/500 VU에서 정합성은 유지했지만 가용성 실패 |

## 다음 액션

1. GitHub Actions로 develop image build/push + dev VM 배포를 실제 실행한다.
2. dev VM에서 `scripts/load/phase1-smoke.js`로 배포 smoke를 재확인한다.
3. 필요 시 새 좌석으로 75 VU를 30초 실행해 안정 구간의 경계를 보완한다.
4. Hikari pool 및 PostgreSQL lock wait를 수집할 메트릭을 추가한다.
5. Redis 선점/TTL/rollback 설계와 구현 후 동일한 50·100·500 VU 조건으로 전후 수치를 비교한다.
6. `phase1-concert-booking.js`로 콘서트 전체 좌석 분산 예매의 p95/5xx/lock wait trade-off를 기록한다.
