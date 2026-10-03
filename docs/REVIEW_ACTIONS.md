# 코드 리뷰 수정 사항

> 2026-05-21 과거 리뷰 기록. 아래 체크박스는 당시 상태이며 현재 할 일 목록이 아니다.
> 2026-10-03 코드 대조 결과를 먼저 읽는다. 현재 기능 backlog는 [PENDING_FEATURES](PENDING_FEATURES.md).

## 2026-10-03 코드 재대조

- JwtAuthenticationFilter는 claims에서 AuthenticatedUser를 생성한다. 해당 매 요청 DB 조회 개선은 반영됐다.
- WebSecurityConfig에 CorsConfigurationSource가 있으며 허용 origin은 설정값에서 읽는다.
- RestAuthenticationEntryPoint/RestAccessDeniedHandler는 ObjectMapper를 사용한다.
- User.role 길이는 20으로 반영됐다. 실제 DB도 Flyway V1에서 VARCHAR(20)이다.
- 로그아웃은 access/refresh 토큰을 revoke하는 경로가 있다. 초기 제안인 refresh allowlist 저장과
  현재 revocation 방식을 동일시하지 않는다. 인증 정책 변경 시 별도 설계·테스트가 필요하다.
- 이 대조는 코드 확인이며 전체 인증 보안 감사나 이번 턴의 테스트 실행 결과가 아니다.

---

## 인증 / JWT (2026-05-21)

| 상태 | 심각도 | 파일 | 문제 |
|------|--------|------|------|
| ✅ | CRITICAL | `application.yml` | JWT secret 기본값 하드코딩 — `${JWT_SECRET:...}` → `${JWT_SECRET}` 으로 변경, 기본값 제거 |
| ⬜ | HIGH | `JwtAuthenticationFilter.java` | 매 요청마다 DB 조회 — JWT claims에서 직접 `AuthenticatedUser` 생성으로 변경 (Phase 3 이전 필수) |
| ✅ | HIGH | `JwtAuthenticationFilter.java` + `JwtUtil.java` | 동일 토큰 3회 파싱 — `Optional<Claims> parseIfValid(token)` 단일 메서드로 통합 |
| ✅ | HIGH | `WebSecurityConfig.java` | `/api/auth/logout` permitAll 누락 — 설계 의도 결정 후 주석 명시 |
| ✅ | HIGH | `WebSecurityConfig.java` | `@Bean` 중복 등록 — `@Component` 등록된 EntryPoint/DeniedHandler의 `@Bean` 메서드 2개 삭제 |
| ⬜ | MEDIUM | `WebSecurityConfig.java` | CORS 설정 누락 — `http://localhost:5173` 허용하는 `CorsConfigurationSource` 빈 추가 |
| ⬜ | MEDIUM | `JwtUtil.java` | Refresh Token 서버 저장 전략 없음 — Redis에 저장 + 로그아웃 시 삭제 구조 설계 필요 |
| ⬜ | MEDIUM | `RestAuthenticationEntryPoint.java` | JSON 하드코딩 응답 — `ObjectMapper` 주입 후 `ApiResponse` 공통 형식으로 직렬화 |
| ⬜ | MEDIUM | `RestAccessDeniedHandler.java` | JSON 하드코딩 응답 — `ObjectMapper` 주입 후 `ApiResponse` 공통 형식으로 직렬화 |
| ⬜ | MEDIUM | `User.java` | `UserRole` 컬럼 `length=10` — `length=20` 으로 변경 |
| ✅ | LOW | `application.yml` | `spring.security.user` 설정 존재 — JWT 방식과 무관하므로 해당 섹션 삭제 |
| ✅ | LOW | `JwtUtil.java` | secret 최소 길이 검증 없음 — 생성자에서 32바이트 미만 시 명확한 예외 메시지 추가 |
