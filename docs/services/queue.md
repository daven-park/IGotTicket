# Queue 서비스 (Phase 4)

## TypeScript 타입

```typescript
export interface QueueEnterRequest {
  concertId: number;
}

export interface QueueEnterResponse {
  uuid: string;
  position: number;
  totalWaiting: number;
  estimatedWaitSeconds: number;
}

export interface QueueStatus {
  uuid: string;
  position: number;
  totalWaiting: number;
  estimatedWaitSeconds: number;
  status: 'WAITING' | 'READY' | 'EXPIRED';
}

export interface QueueToken {
  token: string;
  concertId: number;
  expiresAt: string;
}
```

---

## 다중 탭 대기열·예매 권한 정책

같은 계정이 같은 콘서트의 대기열을 여러 브라우저 탭에서 열어도 **Queue 세션은 하나만** 유지한다. 이는 순번 중복, active slot 낭비, token 재발급 경쟁을 막기 위한 정책이다.

| 기존 세션 상태 | 다른 탭의 진입 결과 | UI 동작 |
|---|---|---|
| `WAITING` | 새 UUID를 만들지 않고 기존 세션을 조회·재사용 | 같은 UUID의 순번과 예상 시간을 읽기 전용으로 표시 |
| `READY` | 새 UUID를 만들지 않고 기존 admission 상태를 반환 | owner 탭만 token 발급·좌석 선택·예매 가능, 다른 탭은 “다른 탭에서 예매 진행 중” 표시 |
| `EXPIRED` 또는 세션 없음 | 새 WAITING 세션 생성 | 새 대기열 진행 |

- 최초로 대기열을 연 탭이 owner다. owner는 탭별 `clientId`를 `sessionStorage`에 보관하고, 서버는 Queue session HASH에 `ownerClientId`를 저장한다.
- `localStorage`와 `BroadcastChannel`로 같은 브라우저의 다른 탭에 UUID·상태·owner 변경 이벤트를 공유한다. 이는 편의 기능이며, 권한 검증의 기준은 JWT 사용자와 서버의 Queue session이다.
- `READY → token → booking`은 owner 탭만 실행한다. 다른 탭이 동일 UUID로 token을 재발급해서 기존 token을 무효화하면 안 된다.
- 기존 순번 또는 READY 권한을 포기하고 다른 탭에서 다시 시작하는 기능은 별도 `replace` 동작으로 제공한다. 기존 waiting/active/token/session/index 정리와 새 WAITING 생성은 하나의 서버 연산으로 처리한다.
- owner 탭 종료 뒤에는 다른 탭이 자동으로 takeover하지 않는다. 사용자가 “이 창에서 이어서 진행”을 선택할 때만 `/api/queue/takeover`로 owner를 이전한다.

> `enter`는 신규 세션에 `201`, 기존 세션 재사용에 `200`을 반환한다. `token`은 `X-Queue-Client-Id`가 owner와 일치하지 않으면 `403`을 반환한다.

---

## 구현 내역

query JWT 인증 예외는 GET `/api/queue/status/{uuid}` SSE 경로 하나에만 적용한다.
JSON snapshot과 다른 하위 경로에는 적용하지 않는다. snapshot은 Bearer header로 인증하며
query JWT만 전달하면 `401`이다. 계약과 경로 목록은 [API 명세](../API_SPEC.md)를 따른다.

| 기능 | 구현 방식 | 파일 위치 | 비고 |
|------|----------|----------|------|
| Queue 설정 | `@ConfigurationProperties` + 검증 | `backend/.../domain/queue/config/QueueProperties.java` | 최대 동시 입장, 초당 입장 수, 토큰·세션 TTL, Scheduler 주기, SSE timeout(운영 30분) |
| Redis 키 | 콘서트별 ZSET/SET, 세션 HASH, 토큰·중복 입장 인덱스 | `backend/.../domain/queue/infrastructure/redis/QueueRedisKeys.java` | 실제 키 패턴은 `docs/API_SPEC.md`의 Redis 구조 참조 |
| 대기열 API | enter/status(SSE)/token/exit | `backend/.../domain/queue/{controller,service}/**` | 상태: `WAITING`, `READY`, `EXPIRED` |
| 입장 전환·만료 | Scheduler가 WAITING→READY 전환 및 WAITING/READY 만료 정리 | `backend/.../domain/queue/scheduler/QueueAdmissionScheduler.java` | Lua로 정원·초당 허용량·상태·만료 자료구조를 함께 갱신 |
| SSE 상태 전달 | UUID별 emitter 등록 및 상태 변경 전달 | `backend/.../domain/queue/sse/QueueSseEmitterRegistry.java` | terminal event 뒤 연결 종료는 EventSource/Gatling 클라이언트가 수행. EventSource용 query JWT는 status SSE 경로에서만 허용 |
| 예매 입장 제어 | JWT 뒤 token 단일 claim, 성공 예매 뒤 admission 소비 | `backend/.../global/filter/QueueAdmissionFilter.java`, `backend/.../domain/queue/service/QueueAdmissionService.java` | `POST /api/bookings`에만 적용. 같은 token의 동시 예매 검증은 Lua `SET NX EX` claim으로 하나만 통과 |
| 입장 가능 여부 | active 정원 또는 대기자 존재 시 `429` | `backend/.../domain/queue/service/QueueAvailabilityService.java` | `GET /api/concerts/{id}/availability` |
| 백엔드 자동화 테스트 | Testcontainers PostgreSQL 16 + Redis 7, MockMvc | `backend/src/test/java/com/ticketing/backend/domain/queue/**` | lifecycle, 만료, 소유권, availability/SSE HTTP 계약, 예매 Token 필터·소모 검증 완료 |
| 예매 대기열 E2E | Playwright Chromium + API 계약 모킹 | `frontend/e2e/booking-room-queue.spec.ts` | 같은 탭의 일반 입장과 `429 → enter → SSE READY → token → booking`을 검증. [프런트엔드 진입 계약](../FRONTEND_SPEC.md#같은-탭에서-예매와-대기열-진입) |
| 다중 탭 owner 제어 | `clientId`, `localStorage`, `BroadcastChannel`, replace/takeover | `backend/.../QueueService.java`, `frontend/src/{pages/QueueWait.tsx,utils/queueTab.ts}` | 기존 세션 재사용, READY 단일 token 발급, 이전 token 무효화 검증 |

> 상태: ✅ Phase 4 완료. Redis 내부 상태 변경은 Lua로 원자화했고, Dev VM에서 REST lifecycle 500 VU·L4 spike 500명·SSE 500 연결을 모두 검증했다. 실제 Tomcat SSE timeout ASYNC dispatch도 테스트 전용 100ms timeout으로 회귀 검증한다. 관리자 큐 API는 별도 후속 범위이며, 다중 인스턴스 SSE event fan-out은 Phase 6에서 HPA를 열기 전 구현·검증한다.

## 예매 클릭 순위 (UIR 계획)

IGoTTicket은 이 대기열 서비스를 게임 콘텐츠로 재사용한다. 예매 클릭의 티켓팅 시간(서버 수신 시각 − `ticketOpenAt`)을 기록하고 순위를 계산한다.
계산식과 수락 기준은 [화면 구조 개편 계획](../UI_RESTRUCTURE_PLAN.md#4-예매-클릭-순위-d-2-d-3)을 따른다.

```typescript
export interface ClickRecordRequest {
  concertId: number;
}

export interface ClickRecordResponse {
  concertId: number;
  ticketingMs: number;       // 오픈 후 첫 클릭까지 걸린 시간(ms). 화면은 초 단위 소수점 셋째 자리
}

export interface ClickRankResponse {
  concertId: number;
  ticketingMs: number;
  rank: number;              // 1부터
  total: number;             // realParticipants + virtualParticipants
  realParticipants: number;
  virtualParticipants: number;
  topPercent: number;        // ceil(rank / total * 100)
}
```

- 저장: `queue:{concertId}:click:{openEpochSec}` ZSET에 `ZADD NX`(member = userId, score = ms). 회차별 첫 클릭만 남고 TTL은 7일이다.
- 회차는 `ticketOpenAt` 값이다. 관리자가 오픈 시각을 바꾸면 새 회차가 된다(UIR-34).
- 기존 대기열 세션·시퀀스·입장 Lua는 바꾸지 않는다. 클릭 기록은 대기열 입장 여부와 독립이다.

## Redis 원자성 경계

다음처럼 **여러 Redis 자료구조를 함께 바꾸거나, 판단과 변경이 한 덩어리여야 하는 경로**는 Lua script로 실행한다.

| 경로 | 함께 보호하는 불변식 |
|---|---|
| `enter` / `replace` | user-concert index 하나당 유효 Queue session 하나, WAITING HASH·ZSET·만료 ZSET 동시 생성 |
| scheduler admission | WAITING member 존재, `maxConcurrent`, 초당 admission rate, WAITING→READY 자료구조 전환 |
| scheduler expiration | 현재 상태·만료 시각 확인, waiting/active/token/index 정리, 예매 claim 중인 READY 세션 보호 |
| token 발급·takeover | owner 검증, 이전 token 무효화, 새 token 또는 owner 갱신 |
| booking admission | token→session, 사용자·콘서트·READY 상태 검증과 단일 `SET NX EX` claim, 성공 뒤 token/active/session/index 정리 |
| status / availability 조회 | HASH·ZSET 또는 SET·ZSET을 한 Redis 실행 단위의 스냅샷으로 읽음 |

Lua는 Redis 내부 연산의 중간 상태 노출을 막는다. 반면 DB 예매 commit과 Redis admission 소비를 하나의 ACID transaction으로 만들 수는 없다. 예매 DB commit 뒤 Redis 장애에 대비한 idempotency/outbox 설계와, 여러 애플리케이션 인스턴스의 SSE 전달은 Phase 6 확장성 작업으로 관리한다.

Scheduler는 콘서트별로 bounded admission batch를 한 번 실행한다. 기본 `admit-rate-per-second=5`에서는 최대 다섯 UUID만 Redis Lua에서 전환하므로, `SCARD → ZRANGE → UUID별 script` 왕복을 줄이면서도 대기열 전체를 순회하지 않는다.

예매 claim(60초)이 존재하는 동안에는 같은 세션의 `exit`·`replace`·`takeover`를 `409`로 막는다. 예매 DB 실패 시에는 claim만 반환해 사용자가 같은 READY 권한으로 재시도할 수 있고, DB 성공 뒤 Redis 소비 실패 시에는 즉시 claim을 반환하지 않아 token의 다른 좌석 재사용을 우선 차단한다.


## 입장 재사용과 퇴장 경합 (Phase 7, #96)

`enter` Lua의 기존 세션 반환 이후 Java 조회 사이에 정상 `exit`/만료가 발생할 수 있다.
재사용 snapshot을 확보하지 못하면 index 확인 Lua부터 최대 3회 시도한다. Java에서 index나
세션을 임의 삭제하지 않으며, 다음 시도에서 다른 탭의 새 WAITING/READY 세션을 발견하면
owner와 token을 보존하여 재사용한다. 제한 소진은 `503` + `Retry-After: 1`이다.
손상 UUID·null/알 수 없는 Lua 결과·일관성 오류는 이 재시도로 숨기지 않는다.
신규 생성 직후 퇴장하는 등 모든 경합을 제거하는 전역 transaction은 아니며, 정상 lifecycle과
복구 절차는 계속 필요하다. 구현 근거·배포 여부는 [Phase 7 트러블슈팅](../PHASE7_TROUBLESHOOTING.md)을 따른다.
