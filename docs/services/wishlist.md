# Wishlist 서비스 (찜)

> 요구사항과 수락 기준: [콘텐츠 명세 WISH](../CONTENT_SPEC.md#wish--찜). API: [API 명세](../API_SPEC.md#콘텐츠-확장-api-계획--미구현)

## TypeScript 타입

```typescript
/** 카드·상세의 하트 버튼 상태. 서버 응답 전에 낙관적으로 바꾸고, 실패하면 되돌린다 (WISH-04) */
export interface WishlistToggle {
  concertId: number;
  wished: boolean;
}

// GET /api/wishlists/me 응답: PageResponse<Concert> (services/common.md, services/concert.md)
```

---

## 구현 내역

| 기능 | 구현 방식 | 파일 위치 | 비고 |
|------|----------|----------|------|
| (미구현) | | | |
