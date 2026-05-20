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
| - | - | - | - |
