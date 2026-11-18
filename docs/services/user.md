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

## R-1 profile acceptance contract

| ID | Acceptance criteria | Test location |
| --- | --- | --- |
| R1-USER-01 | Omitting a new password remains valid. A supplied password must satisfy the shared8..100 length contract and confirmation equality. Validation failures call neither the profile API nor auth updates. Existing name validation is preserved. | `frontend/src/pages/MyPage.test.tsx`, `frontend/src/features/auth/validation.test.ts` |
| R1-USER-02 | A successful response replaces only the saved user through the existing store action and clears password fields. A failed request preserves auth tokens/user, releases loading and displays the existing error. Missing tokens prevent submission. | `frontend/src/pages/MyPage.test.tsx` |

Backend `UpdateMyProfileRequest` already enforces8..100 for supplied passwords. The R-1 frontend fix aligns
existing client validation with this contract and keeps password omission for name-only updates.
No API/DB schema or backend user authorization behavior is changed.
