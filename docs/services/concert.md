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
| 콘서트 목록 조회 | `getConcerts()` API 호출, 검색어 debounce 300ms, 에러 시 재시도 버튼 노출 | `src/pages/ConcertList.tsx`, `src/api/concert.ts` | `GET /api/concerts` |
| 콘서트 상세 조회 | `getConcertById()` API 호출, 예매 완료 시 `postMessage`로 잔여석 즉시 반영 | `src/pages/ConcertDetail.tsx`, `src/api/concert.ts` | `GET /api/concerts/{id}` |
| 좌석 조회 | `getSeats()` API 호출 | `src/api/concert.ts` | `GET /api/concerts/{id}/seats`, BookingRoom에서 사용 |
| 가용성 확인 | `checkAvailability()` — Phase 4까지 항상 `available: true` 반환 | `src/api/concert.ts` | Phase 4 이후 실제 연동 |
| 콘서트 등록 | `createConcert()` POST, 어드민 전용 폼 (`/admin/concerts/new`), AdminRoute 보호 | `src/pages/ConcertForm.tsx`, `src/api/concert.ts` | ADMIN 로그인 시에만 노출 |
| 콘서트 수정 | `updateConcert()` PUT, 기존 데이터 pre-fill, 생성/수정 폼 겸용 | `src/pages/ConcertForm.tsx` (`/admin/concerts/:id/edit`) | ADMIN 로그인 시에만 노출 |
| 콘서트 삭제 | `deleteConcert()` DELETE, confirm 다이얼로그 후 삭제 | `src/pages/ConcertList.tsx`, `src/pages/ConcertDetail.tsx` | ADMIN 로그인 시에만 버튼 노출 |
| 콘서트 목록 조회 (검색 + 페이징) | Spring Data JPA `Pageable` + 제목/아티스트 `ContainingIgnoreCase` 검색 | `backend/.../concert/{controller,service,repository}/**` | `GET /api/concerts` |
| 콘서트 상세 조회 (백엔드) | 서비스 계층 단건 조회 + `EntityNotFoundException` 처리 | `backend/.../concert/{controller,service}/**` | `GET /api/concerts/{id}` |
| 콘서트 좌석 목록 조회 (백엔드) | 좌석 리포지토리 정렬 조회(`section,row,number`) | `backend/.../concert/repository/SeatRepository.java` | `GET /api/concerts/{id}/seats` |
| 콘서트 생성/수정/삭제 (백엔드) | Request DTO 검증 + Service 트랜잭션 + Entity update 메서드 | `backend/.../concert/{controller,service,dto,entity}/**` | `POST/PUT/DELETE /api/concerts` (ADMIN 권한) |
| 콘서트 날짜 유효성 검증 (백엔드) | `concertDate`에 `@FutureOrPresent` 적용 | `backend/.../concert/dto/{ConcertCreateRequest,ConcertUpdateRequest}.java` | 과거 날짜 등록 차단 |
| 삭제/연관관계 정리 (백엔드) | `Concert`-`Seat` 연관관계 `cascade = ALL`, `orphanRemoval = true` 적용 + DELETE `204` 응답 | `backend/.../concert/{entity/Concert.java,service/ConcertService.java,controller/ConcertController.java}` | 수동 좌석 삭제 로직 제거 |
| 감사 필드 일관화 (백엔드) | Spring Data Auditing(`@CreatedDate/@LastModifiedDate`) 적용 | `backend/.../concert/entity/{Concert,Seat}.java` | `@EntityListeners(AuditingEntityListener.class)` 포함 |
