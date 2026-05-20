# Auth 서비스

## TypeScript 타입

```typescript
export interface LoginRequest {
  email: string;
  password: string;
}

export interface LoginResponse {
  accessToken: string;
  refreshToken: string;
  user: User;
}

export interface SignupRequest {
  email: string;
  password: string;
  name: string;
}
```

> `User` 타입은 `docs/services/user.md` 참조

---

## 구현 내역

> 기능 구현 시 아래 형식으로 추가

| 기능 | 구현 방식 | 파일 위치 | 비고 |
|------|----------|----------|------|
| - | - | - | - |
