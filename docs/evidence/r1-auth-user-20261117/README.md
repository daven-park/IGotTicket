# R-1 auth, user 리팩토링 검증

[스펙 계획](../../R1_AUTH_USER_PLAN.md)과 [auth](../../services/auth.md), [user](../../services/user.md)의 수락 기준을 먼저 작성했다.
T-0 PR #142는 독립 재검토와 CI8개 PASS를 확인한 뒤 develop에 병합했다. R-1은 별도 브랜치와 PR이다.
이번 변경은 아직 미병합, 미배포이며 AWS 앱 서버나 새 유료 자원을 사용하지 않았다.

## 테스트 선작성 red

source `17d556692f78bfc406726fad314d2c19a6e62fc1`, [Ubuntu 원격 실행](https://github.com/daven-park/virtual_room_test/actions/runs/44056918572).

- frontend 실행46개 중38개 PASS,8개 FAIL, skip0. Signup/MyPage의7자,101자 거부와8~100자 안내가 기존 구현과 충돌했다. 새 pure helper 모듈은 아직 없어 관련 suite import도 실패했다.
- backend는 새 fixed-clock constructor가 없어 `compileTestJava`에서 실패했다. 이를 테스트 성공으로 기록하지 않았다.
- 원시 테스트 출력과 compiler stderr는 저장하거나 채팅에 복사하지 않고, [허용 수치와 분류](summary.json)만 보존했다.
- 이 실행을 위해 추가한 manual 전용 characterization job은 red 확인 후 제거했다. 정상 검증은 기존 PR CI의 전체 실행과 gate를 따른다.

## 구현 범위

- Signup과 MyPage의 비밀번호 검증을 공통 pure helper로 분리하고 backend의8~100자 계약과 일치시켰다. profile의 비밀번호 생략은 유지한다. 관련 문제는 [#147](https://github.com/daven-park/virtual_room_test/issues/147)이다.
- 인증 hook의 서버 메시지와 Retry-After 변환을 pure helper로 분리했다. API 호출, loading/error, 재시도 대기와 화면 이동의 관측 동작을 특성 테스트로 고정했다.
- token revoke의 UTC clock을 주입 가능한 내부 constructor로 분리했다. Spring이 사용하는 public constructor는 기존과 같은 시스템 UTC clock을 사용한다. TTL zero/past/positive 경계를 sleep 없이 검증한다.
- DB schema, API endpoint, JWT 만료 설정, Redis key, 로그인 concurrency 제한과 backend replica는 변경하지 않는다.

## 검증 판정

최종 green, 전체 baseline 비하락, 변경 줄/분기95%와 build는 해당 PR의 실제 CI와 source SHA로 확인한다.
구현만으로 R-1이나 전체 리팩토링 완료를 기록하지 않는다. 테스트 작성에 참여하지 않은 검증자의
assertion, production 분모와 실행 source 교차 확인이 필요하다. T-0d와 R-2~R-5는 별도 미완료 범위다.
