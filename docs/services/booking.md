# Booking 서비스

## DEMO-08, 취소 후 재예매 계약

취소된 예매 이력을 지우지 않고 같은 좌석에 새 예매를 허용한다. 동일 좌석의 CONFIRMED 예매만 최대 1개이며,
DB의 부분 유일 index로 서비스 외부 쓰기에도 강제한다. 취소 이력과 좌석의 관계는 ManyToOne이다.
V1의 전체 seat_id 유일 제약과 과거 Hibernate가 생성한 이름은 V4에서 실제 column key를 확인해 전환한다.
수락 검사는 `BookingApiIntegrationTest.cancelledSeatCanBeRebookedWithoutDeletingHistory`와
`BookingApiIntegrationTest.databaseRejectsTwoConfirmedBookingsForTheSameSeat`다.
현재 EC2에서 발견한 재예매 409는 수정과 배포 전까지 미해결이며 성공으로 기록하지 않는다.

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
| 자체 예매 목록 이동 | 상세 및 예매창에서 예매내역으로 이동하는 버튼은 [UIR-04](../UI_RESTRUCTURE_PLAN.md#p1-내비게이션-프론트-구현-완료)를 따른다 | `src/pages/ConcertDetail.tsx`, `src/pages/BookingRoom.tsx` | |
| 내 예매 내역 조회 | 사용자별 예매 목록 조회(`bookedAt DESC`) + `EntityGraph` 로 연관 엔티티 로드 | `backend/src/main/java/com/ticketing/backend/domain/booking/{controller,service,repository,dto}/**` | `GET /api/bookings/me` |
| 예매 취소 | 본인 소유 예매 취소 + 좌석 상태 복원 + 콘서트 잔여좌석 복구 | `backend/src/main/java/com/ticketing/backend/domain/booking/{controller,service,entity}/**` | `DELETE /api/bookings/{id}` → `204 No Content` |
| 예매 충돌 응답 표준화 | `BookingConflictException` + 글로벌 핸들러에서 `409 CONFLICT` 매핑 | `backend/src/main/java/com/ticketing/backend/global/exception/{BookingConflictException,GlobalExceptionHandler}.java` | 중복 예매/품절 충돌 처리 |
| Redis 선점 timeout 보상 | 요청별 `PENDING:{userId}:{reservationId}` owner로 Lua compare-delete, cleanup 실패 시 90초 TTL fallback | `backend/.../domain/booking/service/SeatReservationService.java` | timeout 응답은 DB fallback 없이 `503`; 다른 요청의 선점은 삭제하지 않음 |
