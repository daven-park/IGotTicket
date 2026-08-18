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

| 기능 | 구현 방식 | 파일 위치 | 비고 |
|------|----------|----------|------|
| Queue 설정 | `@ConfigurationProperties` + 검증 | `backend/.../domain/queue/config/QueueProperties.java` | 최대 동시 입장, 초당 입장 수, 토큰·세션 TTL, Scheduler 주기 |
| Redis 키 | 콘서트별 ZSET/SET, 세션 HASH, 토큰·중복 입장 인덱스 | `backend/.../domain/queue/infrastructure/redis/QueueRedisKeys.java` | 실제 키 패턴은 `docs/API_SPEC.md`의 Redis 구조 참조 |
| 대기열 API | enter/status(SSE)/token/exit | `backend/.../domain/queue/{controller,service}/**` | 상태: `WAITING`, `READY`, `EXPIRED` |
| 입장 전환·만료 | Scheduler가 WAITING→READY 전환 및 WAITING/READY 만료 정리 | `backend/.../domain/queue/scheduler/QueueAdmissionScheduler.java` | 단일 인스턴스 기준; 원자화는 Phase 5 |
| SSE 상태 전달 | UUID별 emitter 등록, 상태 변경 전달 및 terminal 상태 종료 | `backend/.../domain/queue/sse/QueueSseEmitterRegistry.java` | EventSource용 query JWT는 status SSE 경로에서만 허용 |
| 예매 입장 제어 | JWT 뒤 Queue Token 검증, 성공 예매 뒤 admission 소비 | `backend/.../global/filter/QueueAdmissionFilter.java`, `backend/.../domain/queue/service/QueueAdmissionService.java` | `POST /api/bookings`에만 적용 |
| 입장 가능 여부 | active 정원 또는 대기자 존재 시 `429` | `backend/.../domain/queue/service/QueueAvailabilityService.java` | `GET /api/concerts/{id}/availability` |
| 백엔드 자동화 테스트 | Testcontainers PostgreSQL 16 + Redis 7, MockMvc | `backend/src/test/java/com/ticketing/backend/domain/queue/**` | lifecycle, 만료, 소유권, availability/SSE HTTP 계약, 예매 Token 필터·소모 검증 완료 |
| 예매 대기열 E2E | Playwright Chromium + API 계약 모킹 | `frontend/e2e/booking-room-queue.spec.ts` | 일반 입장과 `429 → enter → SSE READY → token → booking` 브라우저 흐름 검증 |
| 다중 탭 owner 제어 | `clientId`, `localStorage`, `BroadcastChannel`, replace/takeover | `backend/.../QueueService.java`, `frontend/src/{pages/BookingRoom.tsx,utils/queueTab.ts}` | 기존 세션 재사용, READY 단일 token 발급, 이전 token 무효화 검증 |

> 상태: 🟡 구현·자동화 테스트 완료. L3 100 VU end-to-end smoke는 통과했고, 내부망 500 VU 전체 admission 경로에서는 HikariCP connection pool 포화를 재현했다. 순수 queue admission 재검증과 L4 spike가 남아 있으며, 실행 근거와 후속 조치는 `docs/PHASE4_LOAD_TEST_TROUBLESHOOTING.md`를 참조한다. 관리자 큐 API는 별도 범위 결정이 필요한 후속 기능이며, 다중 인스턴스 scheduler 원자화는 Phase 5 범위다.
