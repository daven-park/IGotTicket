# Concert 서비스

## TypeScript 타입

```typescript
export interface Concert {
  id: number;
  title: string;
  artist: string;
  venue: string;
  concertDate: string;       // ISO 8601
  totalSeats: number;
  availableSeats: number;
  price: number;
  imageUrl?: string;
  status: 'AVAILABLE' | 'SOLD_OUT' | 'ENDED';
}

export type SeatGrade = 'VIP' | 'R' | 'S' | 'A';
export type SeatStatus = 'AVAILABLE' | 'RESERVED' | 'SOLD';

export interface Seat {
  id: number;
  concertId: number;
  section: string;   // 'A', 'B', 'C' ...
  row: string;       // '1', '2', ...
  number: number;
  grade: SeatGrade;
  price: number;
  status: SeatStatus;
}
```

---

## 구현 내역

| 기능 | 구현 방식 | 파일 위치 | 비고 |
|------|----------|----------|------|
| 콘서트 목록 조회 | `getConcerts()` API 호출, 검색어 debounce 300ms, 에러 시 재시도 버튼 노출 | `src/pages/ConcertList.tsx`, `src/api/concert.ts` | |
| 콘서트 상세 조회 | `getConcertById()` API 호출, 예매 완료 시 `postMessage`로 잔여석 즉시 반영 | `src/pages/ConcertDetail.tsx`, `src/api/concert.ts` | |
| 좌석 조회 | `getSeats()` API 호출 | `src/api/concert.ts` | BookingRoom에서 사용 |
| 가용성 확인 | `checkAvailability()` — Phase 4까지 항상 `available: true` 반환 | `src/api/concert.ts` | Phase 4 이후 실제 연동 |
| 콘서트 등록 | `createConcert()` POST, 어드민 전용 폼 (`/admin/concerts/new`), AdminRoute 보호 | `src/pages/ConcertForm.tsx`, `src/api/concert.ts` | ADMIN 로그인 시에만 노출 |
| 콘서트 수정 | `updateConcert()` PUT, 기존 데이터 pre-fill, 생성/수정 폼 겸용 | `src/pages/ConcertForm.tsx` (`/admin/concerts/:id/edit`) | ADMIN 로그인 시에만 노출 |
| 콘서트 삭제 | `deleteConcert()` DELETE, confirm 다이얼로그 후 삭제 | `src/pages/ConcertList.tsx`, `src/pages/ConcertDetail.tsx` | ADMIN 로그인 시에만 버튼 노출 |
