# 코드 리뷰 수정 사항

> 리뷰 완료 시 해당 항목에 ✅ 표시 및 비고 추가.
> 에이전트는 이 파일을 먼저 읽고 미수정 항목을 파악할 것.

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
