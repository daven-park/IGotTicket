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
| 콘서트 목록 조회 (검색 + 페이징) | Spring Data JPA `Pageable` + 제목/아티스트 `ContainingIgnoreCase` 검색 | `backend/src/main/java/com/ticketing/backend/domain/concert/{controller,service,repository}/**` | `GET /api/concerts` |
| 콘서트 상세 조회 | 서비스 계층 단건 조회 + `EntityNotFoundException` 처리 | `backend/src/main/java/com/ticketing/backend/domain/concert/{controller,service}/**` | `GET /api/concerts/{id}` |
| 콘서트 좌석 목록 조회 | 좌석 리포지토리 정렬 조회(`section,row,number`) | `backend/src/main/java/com/ticketing/backend/domain/concert/repository/SeatRepository.java` | `GET /api/concerts/{id}/seats` |
| 콘서트 생성/수정/삭제 (CRUD) | Request DTO 검증 + Service 트랜잭션 + Entity update 메서드 | `backend/src/main/java/com/ticketing/backend/domain/concert/{controller,service,dto,entity}/**` | `POST/PUT/DELETE /api/concerts` (ADMIN 권한) |
