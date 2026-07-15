# Inquiry 서비스

## TypeScript 타입

```typescript
export interface CreateInquiryRequest {
  title: string;
  content: string;
}

export interface Inquiry {
  id: number;
  title: string;
  content: string;
  status: 'PENDING' | 'ANSWERED';
  createdAt: string;
}
```

---

## 구현 내역

| 기능 | 구현 방식 | 파일 위치 | 비고 |
|------|----------|----------|------|
| 내 문의 목록 조회 | `getMyInquiries()` API 호출 후 로딩/오류/빈 상태를 명시적으로 렌더링 | `frontend/src/pages/Inquiry.tsx`, `frontend/src/api/inquiry.ts` | 더미 데이터 fallback 제거 |
| 문의 작성 | `createInquiry()` API 성공 시 목록에 즉시 반영, 실패 시 오류 메시지 유지 | `frontend/src/pages/Inquiry.tsx`, `frontend/src/api/inquiry.ts` | 더미 작성 fallback 제거 |
