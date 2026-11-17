# 콘텐츠 확장 명세 (SDD 기준)

> 2026-11-17 작성. 제품 범위는 [PRD 5.5](PLANNING.md#55-콘텐츠-확장-도메인), 타입 계약은
> [연습 게임](services/practice.md)·[찜](services/wishlist.md)·[공연](services/concert.md)을 따른다.
> 이 문서의 상태 열은 계획이며, 구현 완료는 테스트 실행 근거로만 바꾼다.

## 진행 방식

[테스트 정책](TEST_POLICY.md)의 SDD·TDD·커버리지 기준을 따른다. 이 문서는 그 정책에서 말하는 스펙이다.
구현이 끝나면 `services/*.md`의 구현 내역과 아래 상태를 갱신한다.

| 영역 | 테스트 위치 | 먼저 커밋할 수 있는가 |
| --- | --- | --- |
| 연습 게임 엔진(순수 함수) | 현재 `frontend/e2e/practice-engine.spec.ts` (Playwright runner). 커버리지 측정을 위해 [T-0d](TEST_POLICY.md#7-도구-도입-작업-미완료)에서 Vitest로 이전 | 가능. `tsconfig.app.json`은 `src`만 빌드하고 CI는 E2E를 돌리지 않는다 |
| 연습 게임 화면 | `frontend/e2e/practice-game.spec.ts` | 가능(위와 같은 이유) |
| backend 기능 | `backend/src/test/java/.../domain/{concert,wishlist}/**` | 불가. CI의 `gradle test`가 컴파일에 실패한다. 기능 PR 안에서 테스트를 구현보다 먼저 커밋한다 |

## 구현 순서

| 순서 | 기능 | 이유 |
| --- | --- | --- |
| 0 | [T-0 측정 도구 도입](TEST_POLICY.md#7-도구-도입-작업-미완료) | 커버리지를 잴 수 없으면 기능을 완료로 기록할 수 없다 |
| 1 | PRAC 티켓팅 연습 게임 | 프론트만으로 완결되며 backend/DB 위험이 없다 |
| 2 | GENRE 장르 카테고리 | 컬럼 하나와 필터 하나라서 이후 기능의 목록 화면이 기댈 수 있다 |
| 3 | OPEN 티켓오픈 예정 | 예매 가능 여부와 대기열 진입 조건이 바뀌므로 queue 회귀가 필요하다 |
| 4 | WISH 찜 | 독립 테이블과 CRUD |
| 5 | RANK 예매 랭킹 | 집계·캐시 설계가 필요하고, 다중 Pod gate 전에는 로컬 캐시만 쓴다 |

---

## PRAC — 티켓팅 연습 게임

공연장 좌석 맵에서 1~4개만 열리는 예매 가능 좌석(포도알)을 찾아 제한 시간 안에 예매를 완료하는
프론트 전용 게임이다. 실제 예매 API와 대기열을 호출하지 않는다. 기록은 브라우저에만 저장한다.

### 라운드 흐름

시작 화면에서 **예매 흐름(사이트)**과 **공연장**을 고른다. 라운드 안의 단계 순서는 고른 흐름을 따른다.

```
READY(흐름·공연장 선택) ─시작─▶ [흐름의 단계들을 순서대로] ─마지막 단계 완료─▶ ROUND_CLEAR ─다음─▶ 첫 단계(다음 라운드)
                                   │ 어느 단계에서든 제한 시간 초과
                                   └──────────────────────────────▶ GAME_OVER(결과·최고 기록)
```

| 단계 | 화면 | 완료 조건 |
| --- | --- | --- |
| `DATE_SELECT` | 회차 목록 중 안내된 회차 고르기 | 안내된 회차를 고른다. 다른 회차면 "회차를 다시 확인해 주세요"를 보이고 단계에 머문다 |
| `CAPTCHA` | 6자리 보안문자 입력 | PRAC-02 |
| `SECTION_SELECT` | 구역 목록과 구역별 잔여석 | 잔여석이 있는 구역을 고른다. 잔여석 0 구역은 누를 수 없다. 이후 좌석 맵은 그 구역만 그린다 |
| `SEAT_SELECT` | 좌석 맵 | 예매 가능 좌석 1석을 고르고 확인 버튼을 누른다 |

흐름 preset (단계 순서는 **사용자 확인 전 가정**이다. 확인하면 `verified`를 `true`로 바꾸고 이 표를 고친다):

| id | 이름 | 단계 순서 | verified |
| --- | --- | --- | --- |
| `basic` | 기본 연습 | CAPTCHA → SEAT_SELECT | 해당 없음 (기본값) |
| `nol` | NOL티켓 | DATE_SELECT → CAPTCHA → SECTION_SELECT → SEAT_SELECT | false |
| `interpark` | 인터파크 티켓 | DATE_SELECT → CAPTCHA → SECTION_SELECT → SEAT_SELECT | false |
| `melon` | 멜론티켓 | DATE_SELECT → CAPTCHA → SEAT_SELECT | false |
| `yes24` | YES24 티켓 | DATE_SELECT → SEAT_SELECT → CAPTCHA | false |

흐름 규칙: `CAPTCHA`와 `SEAT_SELECT`는 정확히 한 번씩 있어야 한다. `SECTION_SELECT`가 있으면 `SEAT_SELECT`보다 앞에 온다.
같은 단계는 반복하지 않는다. 마지막 단계의 확인 버튼 이름은 `예매하기`이고, 그 앞 단계의 버튼은 `다음`이다.
단, CAPTCHA의 버튼은 위치와 관계없이 `입력 완료`다.

제한 시간은 첫 단계가 표시된 순간부터 마지막 단계를 완료할 때까지 잰다. 보안문자 입력 속도도 실력에 포함한다.
ROUND_CLEAR에서는 시간이 흐르지 않는다.

### 난이도 표

| 라운드 | 전체 좌석 | 제한 시간 |
| --- | --- | --- |
| 1 | 1,000 | 20초 |
| 2 | 2,000 | 18초 |
| 3 | 3,000 | 16초 |
| 4 | 4,000 | 14초 |
| 5 | 5,000 | 12초 |
| 6 | 6,000 | 10초 |
| 7 이상 | 6,000 | 8초 |

공식: `totalSeats = min(1000 × round, 6000)`, `timeLimitMs = max(20000 − 2000 × (round − 1), 8000)`.
값은 `engine.ts`의 상수로만 관리한다.

### 요구사항과 수락 기준

| ID | 요구사항 | 수락 기준 | 테스트 |
| --- | --- | --- | --- |
| PRAC-01 | `/practice`에서 흐름과 공연장을 골라 시작한다 | 흐름 5개와 공연장 3곳(KSPO DOME, 고척스카이돔, 올림픽홀)이 radio로 보인다. 흐름 기본값은 `기본 연습`이다. 시작하면 1라운드의 첫 단계로 간다. 로그인은 필요 없다 | game: `PRAC-01` |
| PRAC-02 | 매 라운드 6자리 알파벳 보안문자를 통과해야 라운드를 끝낼 수 있다. 위치는 흐름을 따르며, 기본 연습에서는 맨 앞이다 | 문자는 `^[A-Z]{6}$`. 입력은 앞뒤 공백을 무시하고 대소문자를 구분하지 않는다. 오답이면 안내 문구를 보이고, 새 문자로 바꾸고, 입력을 비운다. 타이머는 멈추지 않는다 | engine: `PRAC-02`, game: `PRAC-02` |
| PRAC-03 | 좌석 맵은 공연장 구역 비율대로 전체 좌석을 배치한다 | 구역별 좌석 수 합 = 전체 좌석. 각 구역은 비율 기준 ±1석 이내 | engine: `PRAC-03` |
| PRAC-04 | 라운드마다 예매 가능 좌석 1~4석이 무작위 위치에 열린다 | 개수 ∈ [1,4], 위치는 중복 없이 [0, totalSeats) 범위. 나머지는 판매 완료로 표시되고 누를 수 없다 | engine: `PRAC-04`, game: `PRAC-04` |
| PRAC-05 | 예매 가능 좌석 1석을 고르고 예매하기를 누르면 판정한다 | 제한 시간 안이면 ROUND_CLEAR. 좌석 없이 누르면 "좌석을 선택해 주세요"를 보이고 라운드는 계속된다 | engine: `PRAC-05`, game: `PRAC-05` |
| PRAC-06 | 난이도 표대로 라운드가 어려워진다 | `getRoundConfig`가 표와 같다. 1 미만이거나 정수가 아닌 라운드는 `RangeError` | engine: `PRAC-06`, game: `PRAC-06` |
| PRAC-07 | 제한 시간이 지나면 즉시 게임이 끝난다 | 남은 시간이 0이 되면 입력을 기다리지 않고 GAME_OVER로 가며 도달 라운드를 보여준다. 판정에서 시간 초과가 좌석 판정보다 우선한다 | engine: `PRAC-07`, game: `PRAC-07` |
| PRAC-08 | 공연장별 최고 기록을 저장한다 | `localStorage['ticketvault-practice-best']`에 `{['<siteId>:<venueId>']: {round, totalMs}}`로 저장한다 (흐름별, 공연장별). 클리어 라운드가 많을수록, 같으면 누적 시간이 짧을수록 좋은 기록이다. 저장소 접근이 실패해도 게임은 동작한다 | engine: `PRAC-08`, game: `PRAC-08` |
| PRAC-09 | 테스트용 결정적 모드 | `?seed=<정수>`면 같은 seed에서 같은 문자·좌석이 나온다. seed가 있을 때만 보안문자 요소에 `data-code`를 노출한다 | engine: `PRAC-09` |
| PRAC-11 | 결과 화면 | ROUND_CLEAR에는 소요 시간과 구간 시간(보안문자, 좌석 선택)을 보여주고, 이 화면에서는 타이머가 멈춘다. GAME_OVER에는 종료 사유, 라운드별 기록 표, 최고 기록(갱신 시 신기록 표시)을 보여준다. 다시 하기는 같은 공연장의 1라운드로, 공연장 바꾸기는 READY로 간다 | 사용자 작성 예정 ([가이드 10단계](PRACTICE_GAME_GUIDE.md#10단계--prac-11-결과-화면)) |
| PRAC-12 | 흐름 preset | `SITE_PRESETS`가 위 표와 같고 모두 흐름 규칙을 지킨다. `isValidFlow`는 규칙 위반(보안문자 없음, 좌석 중복, 구역이 좌석보다 뒤)을 거부한다. `nextStep`은 다음 단계를, 마지막 단계 뒤에는 `null`을 돌려준다 | 사용자 작성 예정 ([가이드 11단계](PRACTICE_GAME_GUIDE.md#11단계--prac-1214-흐름-선택)) |
| PRAC-13 | 회차 선택 단계 | 안내된 회차를 고르면 다음 단계로 간다. 다른 회차면 안내 문구를 보이고 머문다. 타이머는 계속 흐른다 | 사용자 작성 예정 |
| PRAC-14 | 구역 선택 단계 | 구역마다 잔여석 수를 보여준다. 잔여석 0 구역은 비활성이다. 구역을 고르면 그 구역의 좌석만 그린다 | 사용자 작성 예정 |
| PRAC-10 | 접근성 | 예매 가능 좌석은 `button`이고 이름은 `예매 가능 좌석 <구역> <번호>`. 판매 완료 좌석은 스크린리더에서 숨긴다(`aria-hidden`). 보안문자 입력란에는 label이 있다 | game: `PRAC-04` |

비기능: 6,000석을 표시해도 좌석 클릭과 타이머 표시가 멈추지 않아야 한다. 측정 도구가 정해지기 전까지는 VM 브라우저에서 수동으로 확인하고 그 결과를 기록한다.

범위 밖: 서버 랭킹, 실제 공연장 좌석 번호 재현, 각 사이트의 화면 디자인·로고 재현(이름과 단계 순서만 반영), 예매 새 창 모사, 모바일 전용 레이아웃.
화면에는 "각 사이트와 무관한 연습용 흐름"이라는 안내를 둔다.

---

## GENRE — 장르 카테고리/필터

| ID | 요구사항 | 수락 기준 | 테스트(예정) |
| --- | --- | --- | --- |
| GENRE-01 | 공연에 장르를 둔다 | `genre ∈ {CONCERT, MUSICAL, CLASSIC, FESTIVAL}`, NOT NULL. 기존 행은 migration에서 `CONCERT`로 채운다 | `ConcertRepositoryTest.genre_check_constraint` (DataJpaTest) |
| GENRE-02 | 목록을 장르로 거른다 | `GET /api/concerts?genre=MUSICAL`은 해당 장르만 반환한다. `search`와 함께 쓸 수 있다. 허용하지 않는 값이면 400 | `ConcertControllerTest.list_filters_by_genre`, `ConcertControllerTest.list_rejects_unknown_genre` |
| GENRE-03 | 목록 화면에 장르 탭이 있다 | 전체/콘서트/뮤지컬/클래식/페스티벌 탭. 선택한 탭은 URL query `genre`로 유지한다 | e2e `concert-genre.spec.ts` |
| GENRE-04 | 관리자 등록/수정 폼에서 장르를 고른다 | 필수 선택값이다 | `ConcertServiceTest.create_persists_genre` |

## OPEN — 티켓오픈 예정

| ID | 요구사항 | 수락 기준 | 테스트(예정) |
| --- | --- | --- | --- |
| OPEN-01 | 공연에 예매 오픈 시각을 둔다 | `ticketOpenAt` nullable. null이면 즉시 오픈이다. `ticketOpenAt ≤ concertDate` | `ConcertServiceTest.rejects_open_after_concert_date` |
| OPEN-02 | 오픈 예정 목록을 제공한다 | `GET /api/concerts/upcoming`은 `ticketOpenAt > now` 공연을 오픈 시각 오름차순으로 반환하고 `serverTime`을 함께 준다 | `ConcertControllerTest.upcoming_sorted_with_server_time` |
| OPEN-03 | 오픈 전에는 예매할 수 없다 | 오픈 전에 `GET /availability`, 대기열 진입, `POST /api/bookings`를 호출하면 409 `TICKET_NOT_OPEN`. 대기열 Redis 상태는 만들지 않는다 | `QueueAvailabilityServiceTest.not_open_returns_conflict`, `BookingServiceTest.rejects_before_open` |
| OPEN-04 | 카운트다운을 보여준다 | 카운트다운은 서버 시각과의 차이를 보정해서 계산한다. 0이 되기 전에는 예매 버튼이 비활성이고, 0이 되면 페이지를 새로 고치지 않아도 활성화된다 | e2e `concert-open.spec.ts` (`page.clock`) |

## WISH — 찜

| ID | 요구사항 | 수락 기준 | 테스트(예정) |
| --- | --- | --- | --- |
| WISH-01 | 공연을 찜하고 해제한다 | `PUT /api/wishlists/{concertId}` (멱등), `DELETE /api/wishlists/{concertId}` (없어도 204). 인증이 필요하다 | `WishlistControllerTest.put_is_idempotent`, `WishlistControllerTest.delete_missing_is_204` |
| WISH-02 | 중복 저장을 막는다 | `(user_id, concert_id)` UNIQUE. 동시에 PUT 2회를 보내도 1행만 생긴다 | `WishlistServiceIntegrationTest.concurrent_put_single_row` |
| WISH-03 | 내 찜 목록을 본다 | `GET /api/wishlists/me`는 최근 찜한 순서로 공연 요약을 반환한다. 삭제된 공연은 제외한다 | `WishlistRepositoryTest.lists_latest_first` |
| WISH-04 | 카드와 상세 화면에서 찜을 토글한다 | 비로그인이면 로그인 화면으로 보낸다. 요청이 실패하면 낙관적 갱신을 되돌린다 | e2e `wishlist.spec.ts` |

## RANK — 예매 랭킹

| ID | 요구사항 | 수락 기준 | 테스트(예정) |
| --- | --- | --- | --- |
| RANK-01 | 기간별 예매 수 순위 | `GET /api/concerts/ranking?period=DAILY\|WEEKLY&limit=10` (limit 1~50). 기간 안에 들어온 `CONFIRMED` 예매 수의 내림차순, 같으면 공연 id 오름차순 | `ConcertRankingRepositoryTest.counts_confirmed_in_window` |
| RANK-02 | 취소분 제외 | `CANCELLED`는 집계하지 않는다 | `ConcertRankingRepositoryTest.excludes_cancelled` |
| RANK-03 | 캐시 | 응답을 60초 동안 캐시하고 `generatedAt`을 포함한다. 다중 Pod gate 전에는 Pod 로컬 캐시만 쓴다 | `ConcertRankingServiceTest.caches_within_ttl` |
| RANK-04 | 메인에 랭킹 섹션이 있다 | 일간/주간 탭과 1~10위 | e2e `concert-ranking.spec.ts` |

## 상태

| 기능 | 스펙 | 테스트 | 구현 |
| --- | --- | --- | --- |
| PRAC | 확정. [진행 가이드](PRACTICE_GAME_GUIDE.md) | PRAC-01~10 작성됨, 미실행 (red 예상: 구현 없음). PRAC-11~14 미작성. 흐름 preset 순서는 사용자 확인 대기 | 미구현 |
| GENRE / OPEN / WISH / RANK | 초안 | 케이스 이름만 있음 | 미구현 |
