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

## 구현 source의 최종 판정

구현 source `64d8ad95655720ab84718fb32ba3cfde2c85e1c8`에서 [PR CI](https://github.com/daven-park/virtual_room_test/actions/runs/44057465460),
[저장소 검사](https://github.com/daven-park/virtual_room_test/actions/runs/44057465326), GitGuardian까지8개 검사를 모두 통과했다.
backend의 PASS 테스트 기록263개, FAIL0, SKIP0을 메모리에서만 집계했으며 frontend는74/74 PASS다.

| 범위 | 줄 covered/total | 분기 covered/total | 판정 |
| --- | ---: | ---: | --- |
| backend 전체95개 source | 1508/1632 | 382/463 | 전체 baseline 비하락 PASS, 전체95%는 미달 |
| backend auth | 88/90 | 26/26 | 줄97.8%, 분기100% |
| backend user | 36/36 | 8/8 | 줄, 분기100% |
| frontend 전체30개 source | 402/3023 | 112/134 | 전체 baseline 비하락 PASS, 전체95%는 미달 |
| backend 변경 줄 | 8/8 | 변경 branch point0개 | 줄100%, 변경분기 applicable=false |
| frontend 변경 줄과 분기 | 31/31 | 25/25 | 둘 다100% |

독립 검증자는 테스트 작성이나 수정에 참여하지 않았다. 해당 source의 스펙, assertion, source95/30개 분모,
제외와 manifest/gate 설정을 읽고 원격 artifact를 별도로 직접 읽어 위 수치를 대조했다.
현재 지정 범위에서 차단급 지적0개로 PASS를 판정했으며, 독립적인 새 테스트 재실행을 수행한 것은 아니다.

이 판정은 R-1 지정 범위의 구현 검증이다. 전체 frontend95%, 모든 auth UI/API, 전체 R-2~R-5 또는 배포 완료를 뜻하지 않는다.
문서 근거를 추가한 뒤의 실제 PR head 검사와 병합 상태는 [PR #150](https://github.com/daven-park/virtual_room_test/pull/150)의 Checks와 state를 확인한다.

## 2026-11-18 최신 develop 통합

PR150을 develop `2e5d3f5` 기준으로 normal merge한다. 이전 `90cd41f` 판정은 당시 UX와 소스의 검증이며,
최신 가격, UX와 통합한 실행 결과를 대신하지 않는다. [통합 범위](develop-integration-20261118.json)에 보존 경계를 기록했다.

가입, 마이페이지는 최신 IGoTT icket 디자인과 렌더 구조를 보존하고 R-1의8~100자 공통 검증과 안내만 연결했다.
UX 회귀의 Signup/MyPage 기대값도 이 계약에 맞추고, Login의 기존 검증과 최신 가격 hook, API, 테스트는 보존했다.
이전 R-1 테스트의 색상 class 의존 assertion은 현재 화면의 오류 문구와 ADMIN 역할 표시 assertion으로 맞췄다.
테스트 삭제나 baseline, gate 하향은 하지 않았다. PROGRESS와 ROADMAP의 양쪽 기록도 보존했다.

이 단계의 원격 PR CI와 독립 검토는 진행 중이며, 통합만으로 PASS 또는 배포 완료를 기록하지 않는다.

### 통합 구현 검증 결과

통합 source `455c0ae5b464f4dd913515f35b4f211681942b86`의 [PR CI](https://github.com/daven-park/virtual_room_test/actions/runs/44269905218),
[저장소 검사](https://github.com/daven-park/virtual_room_test/actions/runs/44269905339), GitGuardian까지10개 검사가 모두 PASS다.
브라우저 UX 흐름도 포함한다. 이전 단락의 진행 중 표시는 이 결과를 기록하기 전 단계다.

| 통합 측정 범위 | 줄 covered/total | 분기 covered/total |
| --- | ---: | ---: |
| backend 전체, source95개 | 1508/1632 | 383/463 |
| backend auth | 88/90 | 26/26 |
| backend user | 36/36 | 8/8 |
| frontend 전체, source33개 | 2687/3655 | 573/604 |
| backend 변경 코드 | 8/8 | branch point0개, applicable=false |
| frontend 변경 코드 | 31/31 | 27/27 |

frontend155/155 PASS, skip0과 current/base 양쪽 floor 비교, 파일별/전체 counter 검산을 확인했다.
전체 모듈의 정책 목표 달성을 뜻하지 않으며, 실제 측정 범위와 backend 테스트 기록 수는 [정제 JSON](develop-integration-20261118.json)을 따른다.

독립 검증자는 소스를 수정하거나 테스트를 새로 실행하지 않고, 같은 source의 원격 artifact를 직접 읽어
수치와 assertion, source 분모, 새 UX와 가격 구현, 강화된 기준 보존을 대조했다. 차단급 지적은 없다.
문서 기록 후의 실제 최신 head 판정은 PR150 Checks를 기준으로 확인한다. PR150은 계속 미병합, 미배포다.
