# Booking 서비스

## TypeScript 타입

```typescript
export interface BookingRequest {
  concertId: number;
  seatId: number;
}

export interface Booking {
  id: number;
  concert: Concert;
  seat: Seat;
  userId: number;
  status: 'CONFIRMED' | 'CANCELLED';
  bookedAt: string;
  totalPrice: number;
}
```

> `Concert`, `Seat` 타입은 `docs/services/concert.md` 참조

---

## 구현 내역

| 기능 | 구현 방식 | 파일 위치 | 비고 |
|------|----------|----------|------|
| 예매 생성 | 인증 사용자 기반 예매 생성 + 좌석/콘서트 상태 검증 + `seat_id` UNIQUE 충돌 처리 | `backend/src/main/java/com/ticketing/backend/domain/booking/{controller,service,repository,entity,dto}/**` | `POST /api/bookings`; Phase 4부터 유효한 `X-Queue-Token` 필수 |
| 대기열 입장 검증 | JWT 뒤 Queue Token의 사용자·콘서트·READY 상태 검증, 성공 예매 뒤 token/session/active slot 소비 | `backend/src/main/java/com/ticketing/backend/global/filter/QueueAdmissionFilter.java`, `backend/.../domain/queue/service/QueueAdmissionService.java` | 토큰 없음·무효·타인 토큰·다른 콘서트 토큰은 `403` |
| 내 예매 내역 조회 | 사용자별 예매 목록 조회(`bookedAt DESC`) + `EntityGraph` 로 연관 엔티티 로드 | `backend/src/main/java/com/ticketing/backend/domain/booking/{controller,service,repository,dto}/**` | `GET /api/bookings/me` |
| 예매 취소 | 본인 소유 예매 취소 + 좌석 상태 복원 + 콘서트 잔여좌석 복구 | `backend/src/main/java/com/ticketing/backend/domain/booking/{controller,service,entity}/**` | `DELETE /api/bookings/{id}` → `204 No Content` |
| 예매 충돌 응답 표준화 | `BookingConflictException` + 글로벌 핸들러에서 `409 CONFLICT` 매핑 | `backend/src/main/java/com/ticketing/backend/global/exception/{BookingConflictException,GlobalExceptionHandler}.java` | 중복 예매/품절 충돌 처리 |
| Redis 선점 timeout 보상 | 요청별 `PENDING:{userId}:{reservationId}` owner로 Lua compare-delete, cleanup 실패 시 90초 TTL fallback | `backend/.../domain/booking/service/SeatReservationService.java` | timeout 응답은 DB fallback 없이 `503`; 다른 요청의 선점은 삭제하지 않음 |
