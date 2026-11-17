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
| 폐기 토큰 차단 | JWT filter가 인증 전에 Redis revocation key를 확인 | `backend/.../global/filter/JwtAuthenticationFilter.java` | 폐기 access token은 보호 API에서 401. Redis timeout은 filter가 직접 fail-closed `503` + `Retry-After: 1` 반환 |
| 로그인 과부하 보호 | JVM local semaphore로 동시 BCrypt 로그인 수를 제한하고 초과 요청에 `429` + `Retry-After` 반환 | `backend/.../domain/auth/service/LoginConcurrencyLimiter.java` | 단일 VM 기준. 다중 인스턴스 전환 시 Redis 기반 전역 rate limit/bulkhead로 교체 필요 |

Phase7 진단의 JWT_REVOCATION 고정 코드와 nonce 연결은 [로그 계약](../../scripts/load/PHASE7_RUNNER.md#fixed-failure-v1-구현-2026-10-12)을 따른다. raw 예외 메시지·URI를 해당 timeout warning에 기록하지 않는다. 새 소스는 현재 dev에 미배포다.
