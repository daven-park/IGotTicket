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

export interface LogoutRequest {
  refreshToken: string;
}
```

> `User` 타입은 `docs/services/user.md` 참조

---

## 구현 내역

> 기능 구현 시 아래 형식으로 추가

| 기능 | 구현 방식 | 파일 위치 | 비고 |
|------|----------|----------|------|
| 로그인/토큰 발급 | BCrypt 검증 뒤 access·refresh JWT 발급 | `backend/.../domain/auth/{controller,service}/**` | access 30분, refresh 7일 |
| 로그아웃 | 현재 access·refresh JWT의 SHA-256 식별자를 Redis에 남은 TTL만큼 폐기 | `backend/.../domain/auth/service/TokenRevocationService.java` | raw JWT를 Redis key로 저장하지 않으며, 두 토큰 모두 재사용 불가 |
| 폐기 토큰 차단 | JWT filter가 인증 전에 Redis revocation key를 확인 | `backend/.../global/filter/JwtAuthenticationFilter.java` | 폐기 access token은 보호 API에서 401, 폐기 refresh token은 refresh API에서 401 |
