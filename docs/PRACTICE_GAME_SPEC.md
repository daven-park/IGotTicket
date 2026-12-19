# 티켓팅 연습 게임 — 서비스 명세 (SDD 기준)

> 2026-11-22 작성. 이 문서가 **티켓팅 연습 게임**의 단일 기준이다.
> 함수·화면·백엔드 계약은 [practice 서비스](services/practice.md), 진행 순서·코드 스타일(클린 코드·가독성)은 [TDD 가이드](PRACTICE_GAME_GUIDE.md),
> 지켜야 할 규칙은 [테스트 정책](TEST_POLICY.md)을 따른다.
> 이 문서의 상태 열은 계획이며, 구현 완료는 테스트 실행 근거로만 바꾼다.

## 백엔드 전 구간 통합 수락 기준 (2026-11-24)

기존 동작을 고정하는 PRAC-BE-03 테스트는 `PracticeIntegrationTest`에 작성한다.
`IntegrationTestSupport`의 SpringBootTest, PostgreSQL 16/Redis 7 Testcontainers,
실제 JWT와 MockMvc 보안 필터를 사용하며 서비스·리포지토리를 대체하지 않는다.

| 요구사항 | 입력과 기대 결과 | 테스트 메서드 |
| --- | --- | --- |
| PRAC-BE-03 | 인증 제출 201, 개별 기록과 최고 기록이 DB에 저장 | `submit_authenticatedUser_persistsResultAndBest` |
| PRAC-BE-03 | 높은 라운드·동률 빠른 시간은 최고 기록 갱신, 낮은 라운드·동률 느린 시간·동일 기록은 유지 | `submit_betterAndWorseRecords_updatesOnlyBetterBest` |
| PRAC-BE-03 | 비로그인 랭킹 200, 라운드 DESC/시간 ASC, 사용자 nickname 포함 | `ranking_anonymousUser_returnsOrderedNicknames` |
| PRAC-BE-03 | 인증 내 기록은 본인 최고 기록만 반환 | `myRecords_authenticatedUser_returnsOnlyOwnBest` |
| PRAC-BE-03 | 비로그인 제출·내 기록 401, DB 변경 없음 | `protectedEndpoints_anonymousUser_returnsUnauthorized` |
| PRAC-BE-03 | 라운드 0/10001, 시간 0/86400001은 400, DB 변경 없음 | `submit_outOfRange_returnsBadRequestWithoutWrites` |
| PRAC-BE-03 | 60초 내 10회 허용, 11회째 429/Retry-After 60, 다른 사용자는 허용 | `submit_rateLimitExceeded_returnsTooManyRequestsWithoutWrites` |
| PRAC-BE-03 | venue null 챌린지 제출 201, 챌린지 공개 랭킹과 내 기록 반영 | `challenge_nullVenue_persistsAndAppearsInRanking` |

### 프론트↔실백엔드 라이브 E2E (PRAC-BE-03 live, 2026-11-24)

MockMvc 백엔드 통합과 별개로, 브라우저에서 실제 프론트가 실제 백엔드(`/api/concerts`, `/api/practice/*`)를
호출하는 전 구간을 `frontend/e2e/practice-live.spec.ts`로 고정한다. `page.route` mock을 쓰지 않으며,
실백엔드+DB+프론트 스택이 떠 있어야 한다. 기본 `playwright test`(백엔드 없는 CI 포함)에서는
`PRACTICE_LIVE` 환경변수 가드로 전부 skip되어 mock E2E·CI에 영향을 주지 않는다.

| 요구사항 | 입력과 기대 결과 | 테스트 |
| --- | --- | --- |
| PRAC-BE-03 live | 익명 플레이가 실제 `GET /api/concerts`·`/{id}/seats` read로 1라운드 클리어, 서버 기록 POST 없음 | `익명 플레이가 실제 콘서트/좌석 read로 1라운드를 클리어한다` |
| PRAC-BE-03 live | 실 계정 signup/login → 로컬 최고 기록을 실제 `POST /api/practice/results` 인증 업로드 → 실제 랭킹 표와 `records/me`에 반영 | `로그인 등록이 실제 POST로 올라가 실제 랭킹 표에 보인다` |

실행: 스택 기동 후 `cd frontend && PRACTICE_LIVE=1 npx playwright test practice-live`.
백엔드 주소가 기본(`http://localhost:8080`)과 다르면 `PRACTICE_BACKEND_URL`로 지정한다.

## 서비스 분리 원칙 (2026-11-22 사용자 확정)

티켓팅 연습 게임은 **기존 예매 서비스와 분리된 독립 서비스**다. 하나의 공유 서비스에 기능을 더하는 것이 아니라,
**예매 서비스 ↔ 게임 서비스** 두 개를 분리해 진행한다.

- **쓰기·로직·기록은 분리한다.** 예매의 **예매/대기열 쓰기 로직(booking / queue)과 테이블을 쓰지 않으며**, 게임 기록·랭킹·플레이 로직은 게임 전용 백엔드·테이블로 둔다.
- **읽기는 완화(2026-11-23 사용자 결정).** 연습 현실감을 위해 **예매의 실제 공연·포스터·좌석 구조(`concert`/`seat`/venue)를 read-only로 읽어** 연습 콘텐츠로 쓴다. 좌석표가 충분하면 실제 구조를 사용하고 부족하면 [대체 규칙](#좌석-렌더링과-성능)을 적용한다.
- 두 서비스가 **공유하는 것은 인증(로그인·JWT)과 예매 읽기 데이터뿐**이다. 플레이어 식별은 기존 예매 계정 로그인을 공유한다([플레이어 식별](#로그인-정책과-기록-저장)).

## 아키텍처

| 계층 | 구성 | 분리 수준 |
| --- | --- | --- |
| 프론트엔드 | 기존 앱 안의 독립 모듈. `/practice` 라우트, 상단 네비에 "티켓팅 연습" 항목 추가 | 앱 셸·네비는 공유, 게임 화면/상태는 독립 |
| 백엔드 | **게임 전용 백엔드**(`/api/practice/**`). 게임 기록·랭킹 전용 테이블 | 쓰기·기록은 분리 |
| 콘텐츠 데이터 | 공연·포스터·좌석 구조는 **예매의 read-only 데이터**를 읽어 사용 | 읽기 결합(쓰기·예매/대기열 로직은 분리) |
| 인증 | 기존 예매 인증(JWT) 공유. **로그인은 선택**(랭킹 등록에만 필요) | 공유 |
| 기록·랭킹 | 로컬(localStorage) 상시 저장 + 로그인 시 **서버 업로드**해 랭킹 집계 | 서버 측은 게임 전용 테이블에만 저장 |

보안문자·열린 좌석(포도알) 무작위 선정은 프론트 엔진에서 결정적으로 계산하되(브라우저), **공연장 좌석 구조·포스터는 예매의 실제 데이터를 읽어** 그린다. **라운드 종료 결과(도달 라운드·소요 시간)를 서버에 제출**해 기록·랭킹에 반영한다.

## 로그인 정책과 기록 저장

**로그인은 선택이다.** 플레이는 로그인 없이 가능하고, **랭킹 등록에만 로그인이 필요**하다. 인증은 기존 예매 계정(JWT)을 공유한다.

- 첫 화면(READY)에 버튼 2개: **`익명으로 시작`**(로그인 없이 연습) / **`랭킹 등록하기`**(로그인 유도 후 연습).
- **익명 플레이:** `익명으로 시작`은 로그인 없이 **익명 식별(표시명 `익명`)**로 바로 플레이한다. 익명 기록은 **로컬에만** 남고 서버 랭킹에는 올라가지 않는다. 익명으로 쌓은 로컬 기록도 이후 로그인해 `랭킹 등록`하면 서버에 업로드해 랭킹에 반영할 수 있다.
- **기록은 항상 localStorage에 저장**한다(안전장치). 게임 종료(GAME_OVER)에 "이 기록을 랭킹에 등록할까요?" 프롬프트로 로그인을 유도한다.
- 로그인하면 로컬 기록을 **서버에 업로드**(`POST /api/practice/results`)해 랭킹에 반영한다. 등록하지 않으면 로컬 기록만 남고 바로 다시 할 수 있다.
- 랭킹 조회(`GET /ranking`)는 공개다. 결과 제출·내 기록 조회는 로그인 필요.

---

## 게임 모드

시작 화면에서 모드를 고른다. 기본은 **연습 모드**다. 기록·랭킹은 모드별로 구분한다.

| 모드 | 공연장 | 설명 |
| --- | --- | --- |
| 🎯 연습 모드 | 고른 공연장 1곳 고정 | 특정 공연장을 골라 반복 연습한다. 공연장은 유지하고 좌석 수와 제한 시간을 난이도 표에 맞춘다. 실제 좌석표가 부족해지는 라운드부터 기본 구역 배치로 전환할 수 있다 |
| 🔥 챌린지 모드 | 자동 변경(작은 → 큰) | 라운드/난이도가 오를수록 **좌석이 더 많은 공연장으로 자동 전환**한다(예: 올림픽홀 → KSPO DOME → 고척스카이돔). 공연장 선택은 없다 |

**종료(GAME_OVER)는 모달창**으로 띄워 배경을 흐리고 결과·최고 기록·랭킹·"랭킹 등록" 유도에 집중시킨다.

**챌린지 전환 규칙 (2026-11-22 확정):** `N`라운드마다 다음(더 큰) 공연장으로 전환한다(기본 `N=2`, 상수로 조정 가능). 순서는 작은 → 큰: **올림픽홀 → KSPO DOME → 고척스카이돔**, 마지막 공연장에서는 그대로 반복한다. 챌린지 모드의 좌석 수는 **현재 공연장 용량 기준**이며 [난이도 표](#난이도-표)의 연습 좌석 공식을 대체한다(제한 시간 공식은 유지).

**공연장 규모 (실제에 가깝게):** 올림픽홀 ~3,000 / KSPO DOME ~15,000 / 고척스카이돔 ~17,000(근사). 값은 `engine.ts`의 `VENUES` 상수로 관리한다. 큰 공연장은 전체를 한 번에 DOM으로 그리지 않고 **구역(SECTION_SELECT) 단위로 상세 렌더**한다([좌석 렌더링과 성능](#좌석-렌더링과-성능)).

챌린지에서 가장 작은 공연장 용량 미만인 좌석 응답은 기본 공연장 용량으로 대체한다. 그 이상이면 실제 좌석 수를 사용한다.
챌린지 로컬 기록 키는 공연장 없이 `challenge:<siteId>`이며 연습의 `<siteId>:<venueId>`와 구분한다.

## 게임 플레이 규칙

플레이 판정 로직(보안문자·좌석 무작위·판정)은 프론트 엔진에서 처리하며, 예매 확정/대기열 쓰기 API는 호출하지 않는다. 공연·좌석 구조·포스터는 예매의 read-only 데이터로 읽는다.

### 라운드 흐름

시작 화면에서 **예매 흐름(사이트)**과 **공연장**을 고른다. 라운드 안의 단계 순서는 고른 흐름을 따른다.

```
READY(흐름·공연장 선택) ─시작─▶ [흐름의 단계들을 순서대로] ─마지막 단계 완료─▶ ROUND_CLEAR ─다음─▶ 첫 단계(다음 라운드)
                                   │ 어느 단계에서든 제한 시간 초과
                                   └──────────────────────────────▶ GAME_OVER(결과·최고 기록·랭킹)
```

| 단계 | 화면 | 완료 조건 |
| --- | --- | --- |
| `DATE_SELECT` | 회차 목록 중 안내된 회차 고르기 | 안내된 회차를 고른다. 다른 회차면 "회차를 다시 확인해 주세요"를 보이고 단계에 머문다 |
| `CAPTCHA` | 6자리 보안문자 입력 | PRAC-02 |
| `POSTER_PUZZLE` | 콘서트 포스터 조각을 아래 슬라이더로 밀어 맞추기 | 조각을 빈 칸(gap)에 맞추면 통과(PRAC-18). 실제 예매의 슬라이드 퍼즐 캡차를 응용. 타이머는 멈추지 않는다 |
| `SECTION_SELECT` | 구역 목록과 구역별 잔여석 | 잔여석이 있는 구역을 고른다. 잔여석 0 구역은 누를 수 없다. 이후 좌석 맵은 그 구역만 그린다 |
| `SEAT_SELECT` | 좌석 맵 | 예매 가능 좌석 1석을 고르고 확인 버튼을 누른다 |

흐름 preset (2026-11-23 실제 사이트 조사 반영·확정. 모든 흐름은 `CAPTCHA` 다음에 `POSTER_PUZZLE`을 포함한다):

| id | 이름 | 단계 순서 | verified |
| --- | --- | --- | --- |
| `basic` | 기본 연습 | CAPTCHA → POSTER_PUZZLE → SEAT_SELECT | 기본값 |
| `nol` | NOL티켓 | DATE_SELECT → CAPTCHA → POSTER_PUZZLE → SECTION_SELECT → SEAT_SELECT | true |
| `interpark` | 인터파크 티켓 | DATE_SELECT → CAPTCHA → POSTER_PUZZLE → SECTION_SELECT → SEAT_SELECT | true |
| `melon` | 멜론티켓 | DATE_SELECT → CAPTCHA → POSTER_PUZZLE → SEAT_SELECT | true |
| `yes24` | YES24 티켓 | DATE_SELECT → CAPTCHA → POSTER_PUZZLE → SECTION_SELECT → SEAT_SELECT | true |

조사 근거: NOL(=인터파크 리브랜딩)·인터파크·YES24는 날짜/회차 선택 후 좌석 진입 시 보안문자를 입력하고 구역 → 좌석(포도알)을 고른다. 멜론은 좌석도로 바로 간다(구역 단계 없음). NOL·인터파크는 같은 플랫폼이라 흐름이 동일하다. 실제 사이트 화면 재현은 범위 밖이고 **단계 순서만** 반영한다. (`POSTER_PUZZLE`은 게임 요소로 전 흐름에 추가.)

흐름 규칙: `CAPTCHA`·`POSTER_PUZZLE`·`SEAT_SELECT`는 정확히 한 번씩 있어야 한다. `POSTER_PUZZLE`은 `CAPTCHA` 바로 다음에 온다. `SECTION_SELECT`가 있으면 `SEAT_SELECT`보다 앞에 온다.
같은 단계는 반복하지 않는다. 마지막 단계의 확인 버튼 이름은 `예매하기`이고, 그 앞 단계의 버튼은 `다음`이다.
단, CAPTCHA의 버튼은 위치와 관계없이 `입력 완료`다.

제한 시간은 첫 단계가 표시된 순간부터 마지막 단계를 완료할 때까지 잰다. 보안문자 입력 속도도 실력에 포함한다.
ROUND_CLEAR에서는 시간이 흐르지 않는다.

### 난이도 표

| 라운드 | 전체 좌석 | 제한 시간 |
| --- | --- | --- |
| 1 | 3,000 | 20초 |
| 2 | 4,000 | 18초 |
| 3 | 5,000 | 16초 |
| 4 | 6,000 | 14초 |
| 5 | 6,000 | 12초 |
| 6 | 6,000 | 10초 |
| 7 이상 | 6,000 | 8초 |

공식: `totalSeats = min(최소 공연장 용량 + 1000 × (round − 1), 6000)`, `timeLimitMs = max(20000 − 2000 × (round − 1), 8000)`.
값은 `engine.ts`의 상수로만 관리한다.

이 표는 **연습 모드 기준**이다(고른 공연장 고정, 좌석 수는 위 표 기준). **챌린지 모드**는 좌석 수를 **현재 공연장 용량**이 정하고 `N`라운드마다 더 큰 공연장으로 전환한다([게임 모드](#게임-모드)). 제한 시간 공식은 두 모드 공통이다.

---

## 좌석 렌더링과 성능

**PRAC-06 사용자 결정 (2026-12-17)** 연습 모드는 가장 작은 공연장인 올림픽홀의 3,000석부터 시작한다. 구역 선택 여부와 관계없이 매 라운드 1,000석씩 늘려 최대 6,000석을 사용한다. 기존 제한 시간과 챌린지 공연장 전환 순서를 유지한다.

- 실제 좌석표가 목표보다 작거나 없으면 선택 공연장의 구역 비율로 게임 좌석을 구성하고 포스터는 유지한다. 더 크면 정렬된 전체 좌석에서 목표 수만큼 고르게 표본을 뽑아 원래 구역, 열, 번호, 등급을 유지한다. 실제 판매 상태는 반영하지 않는다.
- 매 라운드 전체 게임 좌석에서 중복 없이 무작위로 1~4석을 연다. 구역 단계가 있으면 고른 구역만 그린다. 구역이 없는 연습은 최대 6,000석까지 전부 표시한다. 더 큰 챌린지의 전체 보기에서는 표본 외의 열린 좌석도 반드시 표시한다.
- `engine.test.ts`의 `난이도 표와 같다`, `usePracticeGame.test.ts`의 `PRAC-06 small concert maps never shrink rounds or previews`, `콘텐츠_실제좌석과포스터_흐름별범위및챌린지전환`, `PracticePanels.test.tsx`의 `기본좌석_표본과구역필터_전역인덱스로선택`, `practice-game.spec.ts`의 `PRAC-06 six-seat concert uses the full practice map`으로 검증한다.
- 열린 예매 가능 좌석(포도알) 1~4석만 `button`으로 노출하고 나머지는 비활성·`aria-hidden`이다(PRAC-04, PRAC-10).
- 성능 기준은 [비기능 요구사항](#요구사항과-수락-기준)을 따른다. 필요 시 Canvas/가상화는 후속 선택지로 남긴다.

## 비주얼 테마 (게임 모듈)

**공통 네비바(헤더)는 기존 IGoTT 테마를 그대로 유지한다**(화이트·Pretendard·레드 액센트·테마 토글). 구현 시 **기존 `Layout` 컴포넌트를 재사용하고 수정하지 않으며**, 게임은 Layout 내부 본문만 커스텀 테마로 그린다. `/practice`에 들어오면 **본문(바디)만** 레트로 픽셀 아케이드 테마로 바뀐다. 즉 테마 전환 경계는 헤더 아래 콘텐츠 영역이다. 본문의 선택창 등 주요 UI는 **가운데 정렬**한다.

본문 참고 감성은 *I Wanna Be The Boshy*류 마조코어 아케이드 — 검은 배경, 픽셀 폰트(둥근모 등), 두꺼운 픽셀 테두리·드롭섀도우, 블러드 레드 액센트, 스캔라인(본문 한정), `DEATHS` 카운터, 💀 `GAME OVER`.

UX 원칙: **설명용 회색 텍스트를 두지 않고, 사용자가 고르는 항목은 모두 버튼으로** 선택한다(모드·흐름·공연장·시작·랭킹 등록). 시안: [UX 목업](mockups/practice-game-ux.html).

## 예매 read 연동 (read-only)

게임은 연습 콘텐츠(공연장 좌석 구조·포스터)를 예매의 **기존 read API로 읽는다**. 읽기는 **프론트엔드 게임 모듈이 기존 예매 API 클라이언트(`getConcerts`, `getSeats`)를 재사용**하고, 게임 전용 백엔드(`/api/practice/**`)는 기록·랭킹만 담당한다(서버-서버 결합 없음). 쓰기(예매 확정·대기열)는 호출하지 않는다.

**"현재 진행중" 정의 (2026-11-23 확정):** `status !== 'ENDED'`인 콘서트(= `AVAILABLE` 또는 `SOLD_OUT`, 공연일이 지나지 않음) — 즉 **아직 끝나지 않은 공연**. status enum은 [concert 타입](services/concert.md)의 `AVAILABLE | SOLD_OUT | ENDED`. ("판매중만"으로 좁히려면 `AVAILABLE`만 쓰도록 조정 가능.)

| 용도 | 예매 read API | 처리 |
| --- | --- | --- |
| 포스터 풀 (PRAC-18) | `GET /api/concerts` | 응답에서 **진행중 && `imageUrl` 존재**인 콘서트의 포스터를 모아 라운드마다 랜덤 1개. 없으면 기본 이미지 |
| 공연장 좌석 구조 | `GET /api/concerts/{id}/seats` | 대표 콘서트의 `Seat[]`(`section`/`row`/`number`/`grade`)로 좌석 맵을 재현. 열린 좌석(포도알)은 게임이 무작위 지정 |
| 공연장↔콘서트 매핑 | `GET /api/concerts` | 게임 공연장(KSPO DOME·고척스카이돔·올림픽홀)과 `venue` 문자열이 일치하는 **진행중** 콘서트 중 하나를 대표로 선택 |

**예외·의존성**
- `GET /api/concerts`는 현재 검색·페이징만 지원하고 상태 필터가 없다. "진행중" 필터는 프론트에서 `status`로 거른다. 콘서트 수가 늘면 전용 읽기(`?status=` 또는 `GET /api/concerts/active`) 추가를 검토한다(예매 API의 **읽기 전용** 확장).
- 게임 공연장과 일치하는 **진행중** 콘서트가 없으면, 같은 공연장의 **최근 종료된(ENDED) 콘서트를 종료일 최근순**으로 대표로 써서 좌석 구조를 읽는다(여전히 실데이터). 그마저 없으면 게임 기본 좌석 구조(`VENUES` 상수)로 대체한다.
- 포스터·좌석 구조는 **읽기 전용**이며, 실시간 잔여석(`Seat.status`)은 연습 판정에 쓰지 않는다(열린 좌석은 게임이 정한다).

## 백엔드 계약 (게임 전용)

경로는 `/api/practice/**`로 예매 API와 분리한다. **결과 제출·내 기록 조회는 로그인(JWT) 필요, 랭킹 조회는 공개**다.
상세 타입·DTO는 [practice 서비스](services/practice.md#백엔드-계약-게임-전용)를 따른다.

| 메서드·경로 | 용도 | 인증 |
| --- | --- | --- |
| `POST /api/practice/results` | 라운드 종료 결과 업로드(mode·siteId·venueId·reachedRound·totalMs) | 필요 |
| `GET /api/practice/records/me` | 내 최고 기록(모드·흐름·공연장별) | 필요 |
| `GET /api/practice/ranking?mode=&siteId=&venueId=&period=` | 랭킹 상위 N(`generatedAt` 포함) | 공개 |

### DB 스키마 (게임 전용 — 예매 스키마와 분리)

게임 **기록 테이블**은 별도 migration으로 추가하고(예매 Flyway와 분리) 예매 스키마를 **FK로 참조하지 않는다**(`user_id`·`venue_id`는 값 참조, 교차 FK 없음). 공연장 좌석 구조·포스터 같은 **콘텐츠는 예매의 read-only 데이터/API로 별도로 읽는다**(기록 테이블과 무관). 공통 규약(`BIGINT GENERATED BY DEFAULT AS IDENTITY`, `TIMESTAMP(6)`)을 따른다.

**`practice_result`** — 개별 제출 기록(이력·랭킹 집계원)

| 컬럼 | 타입 | 제약 |
| --- | --- | --- |
| id | BIGINT | PK IDENTITY |
| user_id | BIGINT | NOT NULL (인증 subject, FK 없음) |
| mode | VARCHAR(20) | NOT NULL, CHECK (`practice`/`challenge`) |
| site_id | VARCHAR(20) | NOT NULL (흐름 preset) |
| venue_id | VARCHAR(30) | NULL 허용 (연습=공연장, 챌린지=NULL) |
| reached_round | INT | NOT NULL, CHECK ≥ 0 |
| total_ms | BIGINT | NOT NULL, CHECK ≥ 0 |
| created_at | TIMESTAMP(6) | NOT NULL |

인덱스: 랭킹용 `(mode, site_id, venue_id, reached_round DESC, total_ms ASC)`, 내 기록용 `(user_id)`.

**`practice_best`** — 사용자·모드·흐름·공연장별 최고 기록(업서트, 빠른 조회)

| 컬럼 | 타입 | 제약 |
| --- | --- | --- |
| id | BIGINT | PK IDENTITY |
| user_id | BIGINT | NOT NULL |
| mode | VARCHAR(20) | NOT NULL, CHECK (`practice`/`challenge`) |
| site_id | VARCHAR(20) | NOT NULL |
| venue_id | VARCHAR(30) | NULL 허용 |
| reached_round | INT | NOT NULL |
| total_ms | BIGINT | NOT NULL |
| updated_at | TIMESTAMP(6) | NOT NULL |

UNIQUE `(user_id, mode, site_id, venue_id)` — 업서트 키. 더 좋은 기록(round↑, 같으면 total_ms↓)일 때만 갱신한다.

랭킹은 `(mode, site_id, venue_id)`별 `reached_round DESC, total_ms ASC` 상위 N이다. 챌린지는 `venue_id`가 NULL이라 `(mode='challenge', site_id)` 기준으로 집계한다.

최고 기록 랭킹 조회 인덱스는 V6 migration의 `(mode,site_id,venue_id,reached_round DESC,total_ms ASC,user_id ASC)`다.

B-3/B-4 조회 계약: 내 기록은 `ApiResponse`의 `data`에 `<mode>:<siteId>:<venueId|all>` 키와
`{round,totalMs}` 값을 가진 객체를 반환한다. 로그인 사용자 id로만 조회하며 기록이 없으면 빈 객체다.
랭킹은 `mode`·`siteId`가 필수이고 연습은 유효한 `venueId`가 필요하다(챌린지는 venueId 생략).
`period=ALL|DAILY|WEEKLY|WEEK_KST`(기본 ALL), `limit=1..50`(기본 10)을 지원한다.
ALL은 전체 최고 기록을 조회한다. DAILY와 WEEKLY는 각각 UTC 당일 00시와 이번 주 월요일 00시 이후 갱신된 `practice_best`를 조회한다.
WEEK_KST는 한국 시간 이번 주 월요일 00시부터 조회 시각까지 제출한 `practice_result`에서 사용자별 최고 기록을 다시 집계한다.
응답은 `{mode,siteId,venueId,period,generatedAt,items,me}`이며 items의 각 항목은 `{rank,nickname,reachedRound,totalMs}`다.
인증 사용자의 `me`는 같은 조건에서 목록 제한을 적용하기 전의 본인 순위 항목이다. 비로그인 또는 해당 기록이 없으면 null이다.
완전 동점은 사용자 id 오름차순으로 안정화하고 rank는 목록의 1부터 시작하는 순번이다.
표시명은 사용자 테이블을 id로 일괄 읽으며, 사용자 데이터가 없는 기록은 `탈퇴한 사용자`로 표시한다.
잘못된 조회 파라미터는 400이며 랭킹은 공개, 내 기록은 인증 필요다.

> **서버 검증·치팅 방지 (2026-11-23 확정): 기본 검증.** 제출 값 범위 검사(`reachedRound`·`totalMs` 양수와 상·하한, `mode`/`siteId`/`venueId` 허용값)와 **사용자별 제출 rate limit**을 적용한다. 범위를 벗어나면 400으로 거부한다. seed 재현 검증 같은 엄격한 위조 차단은 후속 범위로 둔다.

B-1/B-2의 구체 계약: 제출은 `reachedRound` 1~10,000, `totalMs` 1~86,400,000(24시간)만 허용한다.
`mode`는 `practice|challenge`, `siteId`는 preset 5개, 연습 `venueId`는 공연장 3개 중 하나이며 챌린지는 null이어야 한다.
사용자별 최근 60초에 수락된 제출 10개까지 허용하며 초과는 429와 `Retry-After: 60`으로 응답한다.
유효 제출은 개별 결과를 보존하고 최고 기록만 비교·갱신하며, 오류·제한 초과 제출은 저장하지 않는다.
PostgreSQL 16의 `UNIQUE NULLS NOT DISTINCT`로 챌린지 null 키도 하나만 유지한다.
사용자별 DB 트랜잭션 잠금으로 제출 제한 검사와 최고 기록 upsert를 직렬화하며 예매 테이블은 잠그거나 참조하지 않는다.

---

## 요구사항과 수락 기준

기존 프론트 전용 명세에서 **PRAC-01(로그인)·PRAC-08(저장 위치)**을 변경하고, 서버 기록·랭킹(PRAC-15, PRAC-16)과 백엔드 요구사항(PRAC-BE-\*)을 신설했다. 나머지 플레이 요구사항(PRAC-02~07, 09~14)은 유지한다.

| ID | 요구사항 | 수락 기준 | 테스트 |
| --- | --- | --- | --- |
| PRAC-01 | `/practice`에서 모드·흐름·공연장을 고르고 **`익명으로 시작`(로그인 없이)** 또는 **`랭킹 등록하기`(로그인)**로 시작한다 | 게임 모드(연습/챌린지) 버튼(기본 연습 모드)과 흐름 5개 버튼이 보인다. 연습 모드면 공연장 3곳(KSPO DOME, 고척스카이돔, 올림픽홀) 버튼이, 챌린지 모드면 공연장 자동 변경 안내가 보인다. 선택은 모두 버튼(`aria-pressed`)이다. 흐름 기본값은 `기본 연습`. 두 시작 버튼이 보이고 둘 다 1라운드 첫 단계로 간다. `익명으로 시작`은 로그인 없이 익명(표시명 `익명`)으로 플레이하고 기록은 로컬에만 남는다. `랭킹 등록하기`는 비로그인 시 로그인 후 게임으로 복귀 | game: `PRAC-01` |
| PRAC-02 | 매 라운드 6자리 알파벳 보안문자를 통과해야 라운드를 끝낼 수 있다 | 문자는 `^[A-Z]{6}$`. 입력은 앞뒤 공백 무시·대소문자 무시. 오답이면 안내 문구·새 문자·입력 비움. 타이머는 멈추지 않는다 | engine: `PRAC-02`, game: `PRAC-02` |
| PRAC-03 | 좌석 맵은 공연장 구역 비율대로 전체 좌석을 배치한다 | 구역별 좌석 수 합 = 전체 좌석. 각 구역은 비율 기준 ±1석 이내 | engine: `PRAC-03` |
| PRAC-04 | 라운드마다 예매 가능 좌석 1~4석이 무작위 위치에 열린다 | 개수 ∈ [1,4], 위치 중복 없이 [0, totalSeats). 나머지는 판매 완료·누를 수 없음 | engine: `PRAC-04`, game: `PRAC-04` |
| PRAC-05 | 예매 가능 좌석 1석을 고르고 예매하기를 누르면 판정한다 | 제한 시간 안이면 ROUND_CLEAR. 좌석 없이 누르면 "좌석을 선택해 주세요"·라운드 계속 | engine: `PRAC-05`, game: `PRAC-05` |
| PRAC-06 | 난이도 표대로 라운드가 어려워진다 | `getRoundConfig`가 표와 같다. 1 미만/비정수 라운드는 `RangeError` | engine: `PRAC-06`, game: `PRAC-06` |
| PRAC-07 | 제한 시간이 지나면 즉시 게임이 끝난다 | 남은 시간 0이면 입력을 기다리지 않고 GAME_OVER·도달 라운드 표시. 시간 초과가 좌석 판정보다 우선 | engine: `PRAC-07`, game: `PRAC-07` |
| PRAC-08 | 공연장별 최고 기록을 저장한다 — **로컬 상시 + 로그인 시 서버 업로드** | 라운드 종료 시 흐름·공연장별(`<siteId>:<venueId>`) 최고 기록을 **localStorage에 저장**한다(저장 실패해도 게임은 동작). 클리어 라운드가 많을수록, 같으면 누적 시간이 짧을수록 좋은 기록이다. GAME_OVER에서 "랭킹 등록"을 택해 로그인하면 로컬 기록을 `POST /api/practice/results`로 업로드해 랭킹에 반영한다 | engine: `isBetterRecord`, game: `PRAC-08`(로컬 저장), backend: `PracticeResultServiceTest.*`(업로드) |
| PRAC-09 | 테스트용 결정적 모드 | `?seed=<정수>`면 같은 seed에서 같은 문자·좌석. seed가 있을 때만 보안문자 요소에 `data-code` 노출 | engine: `PRAC-09` |
| PRAC-10 | 접근성 | 예매 가능 좌석은 `button`, 이름 `예매 가능 좌석 <구역> <번호>`. 판매 완료는 `aria-hidden`. 보안문자 입력란에 label | game: `PRAC-04` |
| PRAC-11 | 결과 화면 | ROUND_CLEAR엔 소요·구간 시간 표시·타이머 멈춤. **GAME_OVER는 모달**로 떠(배경 흐림) 종료 사유·라운드별 기록 표·최고 기록(신기록 표시)·**랭킹**·"랭킹 등록" 프롬프트를 보인다. 다시 하기=같은 조건 1라운드, 공연장 바꾸기=READY | 사용자 작성 예정 |
| PRAC-17 | 게임 모드 | 연습/챌린지 모드를 고른다(기본 연습). 연습=고른 공연장 고정. 챌린지=라운드가 오를수록 좌석이 더 많은 공연장으로 자동 전환. 기록·랭킹은 모드별로 구분 | engine/game: `PRAC-17` ([게임 모드](#게임-모드)), 서버 랭킹은 후속 |
| PRAC-18 | 포스터 퍼즐 캡차 | 포스터는 **현재 진행중인 콘서트들의 포스터 중 랜덤**으로 고른다(예매 read-only. 포스터 없으면 기본 이미지 대체). `POSTER_PUZZLE` 단계는 포스터에서 한 조각이 빠진 이미지·분리된 조각·하단 슬라이더를 보인다. 슬라이더로 조각을 빈 칸에 맞추면(오차 허용 범위 내) 통과해 다음 단계로 간다. 범위를 벗어나면 통과하지 않는다. 타이머는 유지된다 | 사용자 작성 예정 |
| PRAC-12 | 흐름 preset | `SITE_PRESETS`가 위 표와 같고 흐름 규칙 준수. `isValidFlow`는 규칙 위반 거부. `nextStep`은 다음 단계/마지막 뒤 `null` | engine/game: `PRAC-12` |
| PRAC-13 | 회차 선택 단계 | 안내된 회차면 다음 단계로, 다른 회차면 안내·머묾. 타이머 계속 | game: `PRAC-13` |
| GC-03 | [구역 재탐색과 선택형 모의 선점](CONTENT_SPEC.md#gc-03-좌석-선택-연습) | 연습에서만 구역 복귀와 재선택을 허용하고 기존 제한 시간 안에서 진행한다. | 연결된 수락 기준 참고 |
| PRAC-14 | 구역 선택 단계 | 구역별 잔여석 표시. 잔여석 0 비활성. 고르면 그 구역 좌석만 | game: `PRAC-14` |
| PRAC-15 | 랭킹을 보여준다 | `GET /api/practice/ranking`으로 흐름·공연장(·기간)별 상위 기록을 받아 결과/시작 화면에 보여준다. 도달 라운드 내림차순, 같으면 누적 시간 오름차순 | backend: `PracticeRankingRepositoryTest.*`, e2e `practice-ranking.spec.ts` |
| PRAC-16 | 내 기록 조회 | 로그인 사용자는 `GET /api/practice/records/me`로 흐름·공연장별 최고 기록을 조회한다 | backend: `PracticeRecordControllerTest.*` |
| PRAC-BE-01 | 결과 제출 저장 | `POST /api/practice/results`는 인증 필요. 더 좋은 기록이면 최고 기록을 갱신하고, 아니면 개별 기록만 남긴다. 기록 테이블은 예매 테이블을 FK로 참조하지 않는다(값 저장) | backend: `PracticeResultControllerTest.*`, `PracticeResultServiceTest.*` |
| PRAC-BE-02 | 게임 전용 스키마 | 게임 테이블은 예매 스키마와 분리한다(별도 테이블/마이그레이션). concert/seat/booking FK 없음 | backend: `PracticeRepositoryTest.*` (DataJpaTest) |

비기능: 최대 공연장(~17,000석)에서도 구역 단위 렌더로 좌석 클릭·타이머가 멈추지 않아야 한다([좌석 렌더링과 성능](#좌석-렌더링과-성능)). 측정 도구 전까지는 브라우저에서 수동으로 확인하고 기록한다. PRAC-06은 Mac Chromium에서 실제 타이머의 변화와 좌석 선택 상태를 Playwright로 측정한다.

범위 안: **실제 공연장 좌석 구조 재현** — [좌석 렌더링 규칙](#좌석-렌더링과-성능)에 따라 실제 구역, 열, 번호, 등급을 활용한다. 포스터 퍼즐은 **현재 진행중인 콘서트 포스터 중 랜덤**으로 띄운다(예매 read-only).
범위 밖: 실제 예매 확정(쓰기)·대기열 진입, 각 사이트 화면 디자인·로고 재현(이름·단계 순서만 반영), 예매 새 창 모사, 모바일 전용 레이아웃.
화면에는 "실전 연습용이며 실제 예매가 되지 않는다"는 안내를 둔다.

## 기존 테스트 영향과 재작성

기능 계획이 프론트 전용 → 분리 풀스택으로 바뀌었으므로, 기존 테스트 중 **옛 전제를 인코딩한 부분은 테스트를 먼저 다시 쓴 뒤**(TDD red → 구현) 진행한다.

| 기존 테스트 | 현재 전제 | 조치 |
| --- | --- | --- |
| `frontend/e2e/practice-engine.spec.ts` (PRAC-02~09, 순수 로직) | 보안문자·좌석 배분·난이도·판정·결정적 난수 | **재사용.** 게임 플레이 로직은 바뀌지 않는다. `isBetterRecord`의 기록 비교 공식은 서버 집계와 공통 기준으로 유지 |
| `practice-game.spec.ts` PRAC-01 (로그인 없이 `/practice` 시작) | 비로그인 플레이 | **소폭 수정.** 비로그인 플레이 전제는 유지. 시작 버튼이 `익명으로 시작`/`랭킹 등록하기` 2개가 되도록만 보강 |
| `practice-game.spec.ts` PRAC-08 (`localStorage['ticketvault-practice-best']` 저장 검증) | 브라우저 저장 | **유지 + 추가.** 로컬 저장 검증은 그대로 재사용. GAME_OVER에서 로그인 후 `POST /api/practice/results` 업로드·랭킹 반영 검증을 신규로 추가 |
| (신규) | — | 백엔드 테스트(`PracticeResult/Record/Ranking*`), 로그인 가드 E2E, 랭킹 표시 E2E(`practice-ranking.spec.ts`)를 **테스트 선작성** |

재작성·신규 테스트는 모두 [테스트 정책](TEST_POLICY.md)의 SDD → TDD 순서를 따르며, 실제 수정은 구현 착수 시점에 red로 먼저 커밋한다. 이 문서는 그 재작성의 기준(요구사항)만 정한다.

## 네비게이션

상단 네비에 **"콘서트" 외에 "티켓팅 연습" 항목만 추가**한다(별도 네비바가 아니라 기존 네비에 항목 추가). `/practice`로 이동한다.

[화면 구조 개편](UI_RESTRUCTURE_PLAN.md)에서 주 메뉴는 이 두 항목만 남겼다(UIR-01, 구현 완료). 2026-12-11 개정 계획:

- `/`는 티켓팅 연습 홈이 된다. 좌석 게임(이 문서의 연습·챌린지 모드)은 홈 카드에서 `/practice`로 들어온다.
- game 서비스에 빠른 클릭 게임(UIR-CLICK), 포인트 원장(UIR-PT, 기본안), 펫 키우기(UIR-PET)를 더한다. 모두 예매·대기열 쓰기를 호출하지 않아 아래 서비스 분리 원칙을 유지한다.
- 실전 모의 티켓팅은 core가 맡는 별도 모드다. 챌린지 모드는 바꾸지 않는다. 실전 모드의 좌석 단계 화면은 이 게임의 단계 컴포넌트와 흐름 preset을 재사용한다.
- 로그인 사용자의 챌린지 기록 저장은 포인트 지급(UIR-PT-02) 대상이 된다.
- 포스터 퍼즐(PRAC-18)의 포스터 출처는 실전 공연을 공연 읽기에서 빼면서 다시 정한다(계획 문서 10장).

## 상태

| 영역 | 스펙 | 테스트 | 구현 |
| --- | --- | --- | --- |
| 게임 플레이(프론트 엔진) | 확정 | PRAC-02~09·12·17 검증됨 | 코어·흐름·챌린지 전환 함수 구현 |
| 게임 플레이(프론트 화면) | 확정 | 모든 preset·회차/구역·챌린지·read 콘텐츠·등록/로그인 복귀·랭킹/내 기록의 route mock 검증 | 플레이와 B-5 프론트 연동 구현, [검증 범위](services/practice.md#구현-내역). live API 통합·배포는 미실행 |
| 서버 기록·랭킹(백엔드) | **확정** (API·DB 스키마·치팅 기본검증·read 연동 포함) | B-1~B-4 PostgreSQL·서비스·HTTP 게임 테스트 검증 | 게임 스키마·결과 POST·내 기록 GET·공개 랭킹 GET 구현. B-5는 mock 검증, 실제 통합·배포 미실행. [검증 경계](services/practice.md#구현-내역) |
| 분리 아키텍처·인증 공유 | 확정 (이 문서) | 게임 범위 테스트로 분리·기존 인증 재사용 확인 | 코드 구현, 배포 환경의 실제 통합 미검증 |
