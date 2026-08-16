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

> 상태: 🟡 구현·자동화 테스트 완료. Phase 4 완료 게이트로는 k6 admission/spike 실측 및 결과 기록이 남아 있다. 관리자 큐 API는 별도 범위 결정이 필요한 후속 기능이며, 다중 인스턴스 scheduler 원자화는 Phase 5 범위다.
