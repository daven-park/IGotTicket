# R-1 auth, user 리팩토링 계획

2026-11-17 소스 조사와 후속 스펙 계획이다. 구현, 테스트 실행 완료 또는 배포 완료 기록이 아니다.
T-0 [도구 계약](TEST_TOOLING_SPEC.md)과 PR #142의 gate 검증, 병합 후 별도 R-1 PR에서 진행한다.
AWS 배포 담당은 검증된 별도 소스를 사용하며 이 계획을 앱에 적용하지 않는다.

## 현재 소스에서 확인한 동작

- backend `AuthService`는 로그인 BCrypt 검증을 service transaction 밖에서 실행한다. refresh는 현재 사용자 정보를 읽고, logout은 같은 사용자의 access/refresh만 폐기한다.
- `UserService`는 인증 principal을 검증하고 이름 수정, 선택적인 비밀번호 변경을 transaction 안에서 처리한다. API와 DB schema를 이번 구조 정리 때문에 바꾸지 않는다.
- frontend `useAuth`에는 API 호출, loading/error,429 재시도 대기와 화면 이동이 함께 있다. Signup과 MyPage는 별도 입력 검증을 가지고 있다.
- 기존 AWS 독립 측정에서 auth는 줄97.6%, 분기88.5%, user는 둘 다100%였다. auth의 미검증 분기는 revoke 시 TTL 경계와 controller의 null authorization 방어 경로를 포함한다.
- Signup과 MyPage의 안내, 검증은 비밀번호6자 이상이지만 backend DTO는8~100자를 요구한다. [#147](https://github.com/daven-park/virtual_room_test/issues/147)에 원래 불일치와 재현 조건을 기록했다. 현재 앱에 요청해 확인한 결과는 아니다.

## 다음 PR의 요구사항과 검증 계획

| ID | 수락 기준 | 먼저 작성할 테스트 위치 |
| --- | --- | --- |
| R1-AUTH-01 | 로그인 성공은 전달된 redirect로 이동하고 저장된 사용자의 role에서 admin 여부를 계산한다. 실패 시 서버 메시지 또는 기존 기본 메시지를 표시하며 loading을 해제한다. | `frontend/src/hooks/useAuth.test.tsx`, 기존 `store/authStore.test.ts` |
| R1-AUTH-02 |429의 Retry-After 기간에는 같은 login을 재전송하지 않고, countdown 종료 후 다시 시도할 수 있다. unmount 시 timer를 해제한다. | `frontend/src/hooks/useAuth.test.tsx` |
| R1-AUTH-03 | logout API 실패 여부와 관계없이 로컬 인증 상태를 비우고 login으로 이동한다. refresh token이 없으면 logout API를 호출하지 않는다. | `frontend/src/hooks/useAuth.test.tsx` |
| R1-AUTH-04 | signup 비밀번호는8~100자를 요구한다.7자와101자는 서버 호출 전 거부하며8자,100자는 나머지 필드가 유효할 때 제출한다. UI 안내도 같은 기준이다. | `frontend/src/pages/Signup.test.tsx`, 분리할 validation helper 테스트 |
| R1-USER-01 | profile의 비밀번호 생략은 허용한다. 변경하는 경우 signup과 같은8~100자와 확인 일치를 요구하며, 실패 시 API와 auth state를 변경하지 않는다. | `frontend/src/pages/MyPage.test.tsx`, validation helper 테스트 |
| R1-USER-02 | profile 성공은 서버가 반환한 사용자로 store를 갱신하고 비밀번호 입력을 비운다. 실패 시 기존 사용자와 토큰을 보존한다. | `frontend/src/pages/MyPage.test.tsx` |
| R1-AUTH-05 | revoke의 잔여 TTL이 양수일 때만 Redis에 digest key를 저장한다. zero와 past TTL은 쓰지 않으며 잘못된 token과 Redis 오류의 기존 실패 계약을 유지한다. | `backend/src/test/java/com/ticketing/backend/domain/auth/service/TokenRevocationServiceTest.java` |
| R1-AUTH-06 | 기존 signup/login/refresh/logout의 사용자 식별과 token kind 검증, 로그인 transaction 경계와 동시 로그인 제한을 유지한다. | 기존 `AuthServiceTest`, `LoginConcurrencyLimiterTest`, auth 통합 테스트 |

## 구현 순서와 완료 판정

1. T-0를 병합한 최신 develop에서 별도 worktree를 만든다. backend와 frontend 현재 회귀를 원격 실행해 시작 상태를 고정한다.
2. auth/user 서비스 스펙에 위 ID와 테스트를 확정하고 먼저 커밋한다. #147의7자/101자 거부 테스트를 먼저 실행해 red를 기록한다.
3. 중복 입력 검증과 에러 변환을 순수 helper로 분리한다. hook과 화면은 API 호출, 상태와 이동을 조합하며 외부 계약을 유지한다. 제품 흐름에 측정 도구 설명을 넣지 않는다.
4. TTL 경계를 결정적으로 재현할 최소 clock 주입 방식을 검토한 뒤 스펙을 확정한다. JVM clock 대기나 느린 sleep으로 분기 수치를 맞추지 않는다.
5. 줄, 분기 baseline 비하락과 변경 코드95% gate, 관련 도메인 회귀와 frontend build를 실제 Ubuntu 원격 runner에서 확인한다. 전체 backend/frontend95% 달성은 별도 측정 결과로만 판정한다.
6. 테스트 작성에 참여하지 않은 검증자가 assertion, production 분모와 실행 SHA를 검토한다. API/DB, 로그인 limiter나 다중 인스턴스 동작 변경이 필요해지면 별도 범위로 분리한다.

R-2~R-5와 T-0d의 연습 엔진 이전은 이 문서로 완료 처리하지 않는다. #147은 R-1에서 해결을 검증하기 전까지 열린 상태로 둔다.

## Implementation candidate

PR #150 implements the specified auth/user slice. [Red-first execution and final implementation validation](evidence/r1-auth-user-20261117/README.md) are recorded separately from this original source-review plan. The candidate remains unmerged and undeployed.
