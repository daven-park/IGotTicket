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
| 1 | PRAC 티켓팅 연습 게임 (분리 서비스) | 예매와 분리된 독립 서비스. 프론트 엔진 + 게임 전용 백엔드(서버 기록·랭킹). 상세는 [분리 명세](PRACTICE_GAME_SPEC.md) |
| 2 | GENRE 장르 카테고리 | 컬럼 하나와 필터 하나라서 이후 기능의 목록 화면이 기댈 수 있다 |
| 3 | OPEN 티켓오픈 예정 | 예매 가능 여부와 대기열 진입 조건이 바뀌므로 queue 회귀가 필요하다 |
| 4 | WISH 찜 | 독립 테이블과 CRUD |
| 5 | RANK 예매 랭킹 | 집계·캐시 설계가 필요하고, 다중 Pod gate 전에는 로컬 캐시만 쓴다 |

---

## PRAC — 티켓팅 연습 게임

> **기준 이동(2026-11-22):** 티켓팅 연습 게임은 **예매 서비스와 분리된 독립 서비스**로 재정의됐다.
> 권위 있는 명세는 [티켓팅 연습 게임 명세](PRACTICE_GAME_SPEC.md)이며, 아래 표는 **프론트 전용 초안 이력**이다.
> 변경점: 게임 전용 백엔드(`/api/practice/**`) 추가, 기록은 **로컬 상시 저장 + 로그인 시 서버 업로드**, **로그인 선택**(첫 화면 `익명으로 시작`/`랭킹 등록하기`, 랭킹 등록만 로그인), 랭킹 신설(PRAC-15). 예매의 쓰기·예매/대기열 로직은 쓰지 않되, 공연·포스터·좌석 구조는 read-only로 읽어 연습에 쓴다(2026-11-23 분리 완화).

상세 요구사항(PRAC-01~16, PRAC-BE-\*), 라운드 흐름·난이도·백엔드 계약·기존 테스트 영향은 모두 [티켓팅 연습 게임 명세](PRACTICE_GAME_SPEC.md)로 이관했다. 이 문서(콘텐츠 확장)에는 더 이상 중복해 두지 않는다.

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

2026-12-11 [화면 구조 개편](UI_RESTRUCTURE_PLAN.md#11-대체된-요구사항-2026-12-11) 개정으로 OPEN은 UIR 단계에서 분리했다. 실전 모의 티켓팅의 오픈 시각은 가상 공연이 가진다.

## WISH — 찜

| ID | 요구사항 | 수락 기준 | 테스트(예정) |
| --- | --- | --- | --- |
| WISH-01 | 공연을 찜하고 해제한다 | `PUT /api/wishlists/{concertId}` (멱등), `DELETE /api/wishlists/{concertId}` (없어도 204). 인증이 필요하다 | `WishlistControllerTest.put_is_idempotent`, `WishlistControllerTest.delete_missing_is_204` |
| WISH-02 | 중복 저장을 막는다 | `(user_id, concert_id)` UNIQUE. 동시에 PUT 2회를 보내도 1행만 생긴다 | `WishlistServiceIntegrationTest.concurrent_put_single_row` |
| WISH-03 | 내 찜 목록을 본다 | `GET /api/wishlists/me`는 최근 찜한 순서로 공연 요약을 반환한다. 삭제된 공연은 제외한다 | `WishlistRepositoryTest.lists_latest_first` |
| WISH-04 | 카드와 상세 화면에서 찜을 토글한다 | 비로그인이면 로그인 화면으로 보낸다. 요청이 실패하면 낙관적 갱신을 되돌린다 | e2e `wishlist.spec.ts` |

추천 콘서트(UIR-50)는 2026-12-11 개정으로 보류했다. 다시 진행하면 찜한 공연의 아티스트를 추천 점수에 반영한다.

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
| PRAC (분리 서비스) | [분리 명세](PRACTICE_GAME_SPEC.md)로 이동. 플레이 확정, 백엔드(서버 기록·랭킹) 초안 | 프론트 PRAC-01~10 작성됨·미실행. PRAC-11~14와 백엔드(PRAC-08 변경·15·16·BE-\*) 미작성 | 미구현 |
| GENRE / OPEN / WISH / RANK | 초안 | 케이스 이름만 있음 | 미구현 |

## GC-02 보안문자 연습

[로컬 구현과 검증 완료](PROGRESS.md), 병합 전.

사용자 결정은 연습 홈에서 독립 진입, 난이도 선택, 로컬 가상 문자, 오답 재시도, 종료 후 시간과 정확도 분석, 재도전이다.
아래 세부 수치와 판정은 작성자 제안이다. 짧은 반복을 위해 한 판은 5문제로 하고, 실전 인증창과 같은 영문 6자와 대소문자 무시 규칙을 유지한다.
난이도는 입력 길이를 고정하고 읽기 부담만 바꾼다. 쉬움은 직립, 보통은 실전처럼 기울기와 줄무늬, 어려움은 더 큰 기울기와 높이 차이를 준다.

| 수락 기준 | 테스트 위치와 이름 (frontend 기준) |
| --- | --- |
| 비회원도 홈에서 기록 표시 없는 연습 링크로 진입한다. 기존 스테이지 번호를 유지한다. | src/pages/PracticeHome.test.tsx, GC-02 home entry |
| 보통 기본, 난이도 미리보기와 조작 안내, 시작 시 입력에 초점. 메뉴와 통계 없이 진행하며 Esc나 나가기로 설정에 복귀한다. | src/pages/CaptchaPractice.test.tsx, GC-02 setup and exit |
| 영문 6자만 제출한다. 빈 값, 미완성, 한글과 조합 중 Enter는 집계하지 않는다. 오답이면 같은 번호에서 새 문자를 내고 안내, 입력 초기화, 초점 복귀를 한다. 정답은 바로 다음 문제로 넘어간다. | 같은 파일, GC-02 retry and scoring |
| 시작부터 마지막 정답까지 단조 시계로 측정한다. 오답 시간을 포함한 총 시간, 문제당 평균, 문제별 시간과 오답 수, 정답 수 / 유효 제출 수의 백분율을 표시한다. 시간은 초 소수 둘째 자리, 정확도는 소수 첫째 자리까지 표시한다. 재도전은 난이도만 유지하고 기록을 초기화한다. | 같은 파일, GC-02 retry and scoring |
| PC 키보드와 모바일 터치로 홈 진입부터 오답, 완료, 재도전까지 가로 넘침 없이 진행한다. 연습 결과를 전송하지 않는다. | e2e/captcha.spec.ts, GC-02 desktop, GC-02 mobile |
