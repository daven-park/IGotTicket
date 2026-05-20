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
| - | - | - | - |
