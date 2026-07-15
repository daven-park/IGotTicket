# User 서비스

## TypeScript 타입

```typescript
export interface User {
  id: number;
  email: string;
  name: string;
  role: 'USER' | 'ADMIN';
  createdAt: string;
}

export interface UpdateUserRequest {
  name?: string;
  password?: string;
}
```

---

## 구현 내역

| 기능 | 구현 방식 | 파일 위치 | 비고 |
|------|----------|----------|------|
| 내 정보 수정 | `updateMe()` API 성공 응답으로 Zustand 인증 사용자 상태 갱신 | `frontend/src/pages/MyPage.tsx`, `frontend/src/api/user.ts`, `frontend/src/store/authStore.ts` | 더미 성공 fallback 제거 |
