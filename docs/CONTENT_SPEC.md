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

## QC-01 공연 예매 대기 연습

사용자 결정은 빠른 클릭의 큰 시계, 공연 상세형 예매 화면, 시작 전 예매처와 장소별 안내다.
작성자 제안으로 공개 공지 두 건을 연습 사례로 사용한다. 실제 판매 여부나 잔여석을 표시하지 않는다.
기존 3초, 조기 클릭, 순위, 계정별 기록 계약은 유지한다. 인증과 결제는 진행하지 않는다.

[QuickClick.test.tsx](../frontend/src/pages/QuickClick.test.tsx)의 QC-01 수락 기준

- `switches concert notices and sessions before booking` 공연 변경 시 회차, 가격, 매수, 준비와 입장 안내, 출처를 교체하고 첫 회차로 초기화한다. 진행 중 선택을 잠그고 재도전 시 선택을 유지한다.
- `tracks KST across midnight and locks the opening instant` 대기 중에도 초 단위 시계가 흐르고(표시는 [UIR-CLOCK-07](UI_RESTRUCTURE_PLAN.md#p3-서버-시계-백엔드-프론트-구현-완료)에 따라 소수점 없이) 시작 시 서버 보정값을 고정한다. 오픈 목표와 현재 시각은 날짜 경계를 넘어도 같은 KST 기준으로 표시한다.
- `labels the offline clock` 동기화 실패 시 기기 기준임을 판 안에서도 밝힌다.

### 사례 선정 근거

[방탄소년단 콘서트 인터파크 예매 팁](https://gelabts.tistory.com/entry/방탄소년단-콘서트-인터파크-티켓팅-팁)에서 로그인 지연,
[멜론티켓 이용 후기](https://gelabts.tistory.com/entry/melon-ticketing)에서 목표 구역 선택 경험을 참고했다.
후기는 로그인 점검과 대체 구역 준비 팁에만 사용한다. 특정 클릭 시점이나 성공률은 권장하지 않는다.

- [XIA GRAVITY 공지](https://weverse.io/kimjunsu/notice/34498?hl=ko)는 별도 참여 신청 없이 NOL에서 인증하며 선예매 명의와 전용 게이트를 확인한다.
- [NCT WISH 공지](https://weverse.io/nctwish/notice/40039?hl=ko)는 멜론티켓 인증 페이지와 계정 연결에 유의한다. [고척 교통 안내](https://sisul.or.kr/open_content/skydome/introduce/location_car.jsp)는 귀가 혼잡 안내에 쓴다.
- 이 조건은 해당 회차의 사례다. 다른 공연이나 같은 장소의 상시 정책으로 일반화하지 않는다.

## QC-02 예매처별 빠른 클릭

사용자 결정은 nar티켓, meron 가상 브랜드로 예매처별 선택 구조, 강조색, 준비 공지를 제공하는 것이다.
작성자 제안으로 QC-01 두 공연을 각각 연결한다. 실제 로고, 화면 이미지, 문구를 복제하지 않는다.
공연 정보는 사례로 인용하며 실사이트 명칭은 출처에서 구분한다. 두 유형 모두 PC 예매 흐름을 연습한다.

[QuickClick.test.tsx](../frontend/src/pages/QuickClick.test.tsx)의 QC-02 수락 기준

- `coordinates site tabs, date choices and timed booking` 남색 계열 nar티켓의 날짜 버튼과 회차를 연동한다. 녹색 계열 meron에서는 시간표 행을 눌러 회차를 고른다. 사이트와 공연 선택을 양방향 연동하고 선택 시각을 오픈 버튼 근처에서 확인한다. 시작부터 클릭까지 변경을 잠근다. 기존 3초와 클릭 판정은 유지한다.
- `shows preparation guidance and official examples` 본인인증, 선예매 인증, 수령 방식, 예매창 준비를 안내한다. 오픈 전, 대기 중 행동을 구분하고 근거를 링크한다.

### 안내 근거와 적용 한계

| 구분 | 근거 | 연습에 반영하는 내용 |
| --- | --- | --- |
| 공식 공연 사례 | [NOL 티켓 국내 예매와 배송](https://ticket.interpark.com/OtherSite/Ticket/Ticket_GoodsInfo.asp?Ca=01003&GroupCode=25012592) | 본인인증 조건과 일괄 배송 변경 기한을 확인한다. 배송지 사전 등록을 모든 공연에 요구하지 않는다. |
| 공식 공연 사례 | [멜론티켓 수령 안내](https://ticket.melon.com/performance/index.htm?prodId=210858) | 현장 수령은 본인 확인 서류, 배송은 주소를 확인한다. 공연별 상세 안내를 우선한다. |
| 과거 공지 | [2016년 XIA 1차 예매](https://ticket.melon.com/customerservice/noticeInform.htm?noticeHeaderCode=&noticeNo=5) | 5분 전 버튼 활성화와 정각 자동 전환 사례다. 모든 공연에 적용되는 새로고침 금지 시각으로 해석하지 않는다. |
| 이용 경험과 가이드 | [NOL 예매 경험](https://siyanote.com/blog/nol-ticket-ontime-booking-tips/), [멜론 PC 흐름](https://jabatda.com/guide/melon/), [멜론 이용 후기](https://gelabts.tistory.com/entry/melon-ticketing) | 카운트다운 자동 전환 여부, 회차 확인, 대기 중 페이지 유지, 구역 대안을 연습 팁으로 제시한다. 순번 손실이나 성공을 단정하지 않는다. |

실제 예매처의 공지 변경 시 사례별 원문과 절차를 다시 대조한다. 실시간 정책 수집은 하지 않는다.

## QC-03 시작 공지와 결과 분리

사용자 결정으로 빠른 클릭에 들어오면 시작 전 체크를 확인하는 공지를 열고 최고 기록, 클릭맵, 최근 기록은 판이 끝난 뒤에만 노출한다.
작성자 제안으로 기본 대화상자를 사용한다. 안내 확인만으로 게임을 시작하지 않는다. Esc로 닫을 수 있다.
[QuickClick.test.tsx](../frontend/src/pages/QuickClick.test.tsx)의 QC-03 수락 기준은 다음과 같다.

- `opens the site notice before practice and allows review` 진입과 예매처 변경 시 해당 사이트 공지를 연다. 마지막 확인 후 닫고 다시 열면 첫 장부터 보여 준다. 진행 중 다시 열 수 없고 재도전은 공지를 반복하지 않는다.
- `shows analysis only after a round and clears it on retry` 대기, 카운트다운, 오픈 상태에서는 기록을 감춘다. 성공, 조기 클릭, 시간 초과 뒤에는 기록을 보여 준다. 재도전과 다른 예매처 선택 시 이전 결과를 내린다.

QC-01, QC-02의 체크와 링크 검증은 공지 안에서 수행한다. UIR-CLICK-04, UIR-MK-04/05/25의 복원, 분포, 계정 분리 검증은 판 종료 후에 수행한다. 저장과 업로드 규칙은 유지한다.

## QC-04 한 장씩 읽는 예매 안내

사용자 결정으로 QC-03 공지를 질문 한 개씩 보여 주는 안내로 바꾼다. 공개 화면과 공식 안내를 쓰고 로그인 뒤 화면을 캡처하지 않는다.
작성자 제안으로 계정 확인, 선예매 인증, 수령 방법, 팝업, 대기열 순으로 안내한다.
사용자 결정으로 다섯 장 모두 ‘확인했어요’로 진행한다. 별도 체크박스와 확인 개수는 없애고 상단의 현재 단계와 진행률을 유지한다.
[QuickClick.test.tsx](../frontend/src/pages/QuickClick.test.tsx)와 [AppRoutes.test.tsx](../frontend/src/AppRoutes.test.tsx)에 연결한다.

- `QC-04 walks through one question at a time and returns without starting` 첫 장에 [NOL 공개 마이페이지](https://nol.yanolja.com/member/mypage)의 메뉴 캡처와 [본인인증 FAQ](https://board.yanolja.com/faq/content/index.html?id=675)를 연결한다. ‘확인했어요’를 누르면 한 장씩 넘어가고 마지막에는 연습을 시작하지 않고 공지만 닫는다. 이전 장으로 돌아갈 수 있다.
- `QC-04 restarts review and changes the guide with the site` 중간에 닫아도 다시 보기에서 첫 장부터 읽을 수 있다. 사이트 변경 시 첫 장으로 돌아간다. meron은 [멜론티켓 회원 정보 확인 사례](https://ticket.melon.com/csoon/detail.htm?csoonId=6936)와 공연별 안내를 보여 준다.
- QC-01, QC-02, QC-03, UIR-CLICK-03의 기존 링크와 점검 검증은 해당 장에서 진행한다. 닫기와 Esc를 허용하고 재도전 때 자동으로 열지 않는다.
- 브라우저로 키보드 이동, 작은 화면의 고정 하단 버튼과 본문 스크롤, 동작 줄이기 환경에서 전환 애니메이션 생략을 확인한다. 실제 캡처와 설명용 화면을 구분하고 개인정보를 수집하지 않는다.

QC-04 추가 요청. [계정 인증 화면을 기록한 이용 후기](https://azure-star.tistory.com/2481)에서 개인 값이 없는 메뉴와 버튼만 출처와 함께 인용한다. 공식 FAQ의 현재 경로와 구분한다. 원본 전체는 저장소에 넣지 않는다.
`QC-04 distinguishes account examples from the public menu`는 nar티켓에서 로그인 후 화면 예시를 펼치고 닫을 수 있고 meron에 노출하지 않는지 확인한다.

## QC-05 예매처별 대기와 모의 예매

사용자 결정으로 nar티켓과 meron의 대기 화면, 자동 입장, 보안문자, 좌석, 모의 결제와 결과를 연결한다.
실제 화면 캡처를 구조 조사에 활용하고 로고나 전체 화면은 복제하지 않는다. 아래는 연습 유형이며 실제 예매처의 모든 공연에 공통인 규칙으로 표시하지 않는다.

| 참고 자료 | 연습에 적용할 요소 |
| --- | --- |
| [인터파크 대기 화면 보도](https://www.hankyung.com/article/202309151417H), [NOL 대기열 FAQ](https://board.yanolja.com/faq/content/index.html?id=491) | nar티켓은 큰 순번 중심의 독립된 대기창과 선형 진행 표시를 사용한다. 기기와 창을 유지하도록 안내한다. |
| [멜론티켓 대기 화면 보도](https://www.fnnews.com/ampNews/202401260919077325), [아이유 콘서트 예매 후기](https://gelabts.tistory.com/entry/melon-ticketing) | meron은 예매 단계 안에 대기 순서, 뒤 인원, 연결 예상 시간을 함께 보여 준다. 자동 연결까지 창을 닫지 않도록 안내한다. |
| [NOL 예매 사례](https://jabatda.com/guide/nol/), [멜론 예매 사례](https://jabatda.com/guide/melon/), [티켓 수령 안내](https://ticket.melon.com/performance/index.htm?prodId=210858) | 인증 여부와 시점은 다를 수 있다. 프로젝트의 nar티켓 보안문자 → 구역, meron 구역 → 보안문자 순서를 유지한다. 수령 방법과 결제 수단은 연습용 선택지만 제공한다. |

[QuickClick.test.tsx](../frontend/src/pages/QuickClick.test.tsx)의 QC-05 기준

- `uses the click rank and opens nar booking automatically` 유효 클릭 시 기존 1만 명 모델의 순위를 시작 순번으로 사용한다. 현재 순번, 앞뒤 인원, 진행률, 남은 초를 갱신하고 시간이 끝나면 새 창 없이 자동 입장한다. 공지 마지막 장도 같은 유형의 예시를 사용한다.
- `practices meron zone first and completes a mock checkout` 선택한 공연, 회차를 유지하고 meron은 시간표 단계와 구역 선택부터 보여 준다. 두 유형 모두 보안문자 정답 확인, 판매 가능 좌석 한 개 선택, 등급별 가격, 수령 및 모의 결제 수단, 최종 결과를 제공한다. 실제 개인정보나 결제정보를 받지 않는다.
- `returns to records without duplicating a result` 중도 종료, 재도전, 조기 클릭, 제한 시간 초과, 기록만 보기에서 이전 대기 타이머와 선택을 남기지 않는다. 연습 중단으로 클릭 기록을 잃지 않는다. 클릭 시점에만 기존 기록 저장과 업로드를 적용한다. 모의 예매에서는 실제 대기열, 좌석, 예매 API를 호출하지 않는다.
- `supports correction and backtracking` 보안문자 오답, 닫기와 다시 입력, Escape로 인증창만 닫기, 수령 방법과 일치하는 완료 제목, 구역과 좌석 재선택, 가격에서 돌아가기, 모의 결제 전 수정이 가능하다.

[RealRoom.test.tsx](../frontend/src/pages/RealRoom.test.tsx)의 QC-05 기준

- `uses the room flow for live waiting, booking and results` 실전 모드에서는 실제 방의 흐름과 대기 응답에 따라 대기창, 보안문자, 좌석, 가격과 결과를 꾸민다. 기존 READY, 세션 복원, 토큰과 예매 요청은 유지한다. 일반 대기열과 yes24의 기존 흐름을 보존한다.
- `keeps mock payment local to confirmation` 실전 예매 확인에서 수령 방법과 모의 결제 수단을 바꿔도 실제 API에 전달하는 값은 기존 공연과 좌석, 토큰뿐이다. 별도 청구는 없다.

작성자 제안으로 기본값은 예매 전 과정, 가상 대기는 최초 순번에 따라 3~8초로 압축한다. 클릭 기록만 보는 선택지와 기록에서 이어가기, 대기 중 기록으로 돌아가기를 제공한다. 연습용 대기 시간은 점수에 포함하지 않는다. 실전 대기시간에는 적용하지 않는다.

- `QC-05 applies theme colors to current and completed steps`는 실전 예매창의 현재, 완료 단계를 테마 강조색과 배경으로 구분하는지 확인한다. 실전 화면의 색 값은 [UIR-REAL-14](services/real.md#실전-전용-색-테마-uir-real-14)의 실전 전용 색이다.

## QC-06 공연장과 좌석 경쟁

[빠른 클릭 테스트](../frontend/src/pages/QuickClick.test.tsx)의 QC-06과 [좌석 모델 테스트](../frontend/src/features/practice/competition.test.ts)를 기준으로 한다. 빠른 클릭 전 과정에서 QC-05의 공통 미니맵과 중단 초기화 규칙을 다음과 같이 확장한다.

- 예매처별 안내와 대기, 단계, 좌석 정보, 수령과 결제 배치를 나눈다. nar는 우측 요약, meron은 하단 요약, day25는 좌측 요약, 티켓웨이는 상단 요약이다. [YES24 공연 안내](https://m.ticket.yes24.com/Notice/18845)의 가입 기한과 회차, [티켓링크 공연 안내](https://facility.ticketlink.co.kr/help/notice/66365)의 멤버십 기한과 가격을 사용한다. day25는 인증 후 구역, 티켓웨이는 구역 후 인증으로 연습한다. 인증 순서와 대기, 수령, 결제 UI는 예시다.
- [KSPO](https://www.ksponco.or.kr/menu.es?mid=a20301030800), [고척](https://sisul.or.kr/open_content/publicity/youtubeDetail.do?pgno=30&yt_id=khBlUNpjioc), [인스파이어 관람 후기 모음](https://www.myteatime.kr/show-exhibition/?bmode=view&idx=176804308)의 층과 형태를 축약한다. 각 구역은 가상 24석이며([QC-08](#qc-08-실제-좌석-수로-고르는-좌석)에서 실제 좌석 수로 대체) 순번과 경과 시간에 따라 앞자리부터 경쟁한다. 선택 완료 시 타인이 선점하면 이선좌 안내 후 재선택한다. 늦은 순번에도 연습할 좌석을 남긴다.
- 모의 선점은 60초이며 실제 예매처 정책과 무관하다. 기록을 보는 중에도 만료되며 만료 시 좌석 선택으로 돌아간다. 가격에서 좌석으로 돌아가면 선점을 해제한다. 대기 중 기록을 보면 대기 타이머는 멈춘다. 같은 판은 회차, 단계와 선택을 보존하고 재시작과 사이트 변경 시 초기화한다. 보안문자 재진입 시 코드는 재발급한다.
- 완료 후 클릭, 인증, 구역과 좌석, 결제 단계별 소요 시간과 연습 팁을 제공한다. 대기는 제외하고 재시도 시간을 합산한다. 기존 점수, 업로드, 실전 방의 서버 계약에는 영향이 없다.

### QC-06 테스트별 확인 범위

- `completes %s with its own venue and review`는 day25와 티켓웨이의 안내, 구역, 가격, 결제 중 복귀, 단계별 기록을 검증한다.
- `pauses the queue, handles a lost seat and expires a hidden hold`는 대기 중단, 선점 경쟁에서 진 뒤의 재선택, 기록을 보는 사이의 만료를 검증한다.
- 공연장별 층 구분과 순위, 경과 시간에 따른 잔여석 검증은 QC-08 테스트로 옮겼다.

- `QC-06 clamps elapsed time before the first inventory update`는 입장과 인증 직후 첫 화면의 기준 시각이 이전 틱보다 늦어도 경과 시간 0초의 재고와 일치하는지 확인한다.

### QC-01~06 결정과 적용 범위

| 구분 | 결정 근거와 적용 범위 |
| --- | --- |
| 사용자 결정 | 예매처별 대기와 주의사항, 공개 화면과 후기 예시, 체크박스 없이 한 장씩 넘기는 공지, 종료 후 기록을 요청했다. |
| 사용자 승인 | 예매처별 화면과 순서, 좌석 경쟁, 선점 제한, 이어하기, 분석, YES24와 티켓링크 유형 추가를 포함한 잔여 작업을 요청했다. 구현 결과를 공유한 뒤 2026-12-18에 추가 피드백 없이 검증 후 머지 진행을 선택했다. |
| 작성자 제안 후 구현 결과에 대한 사용자 승인 | QC-01~04의 공연 사례와 기본 대화상자, 안내 순서, QC-05의 전 과정 기본값, 클릭 기록만 옵션, 모의 대기 3~8초, QC-06의 day25와 티켓웨이, 공연장 세 곳의 축약 배치와 60초 선점이 해당한다. 사용자 승인 범위는 공유한 구현 결과이며 개별 값을 사용자가 직접 제시한 것은 아니다. |
| 작성자 제안 후 구현 결과에 대한 사용자 승인 | 실전 방에서는 대기, 예매, 결과 화면에 테마를 적용하고 nar티켓과 meron의 확인 단계에 모의 수령과 결제 선택을 둔다. 사용자는 실전 모드 연동을 포함한 구현 결과를 공유받고 검증 후 머지 진행을 선택했다. 실전 대기와 좌석, 결제 요청의 서버 동작은 변경하지 않는다. |
| 작성자 제안 | QC-06의 구역별 24석 중 16석을 기본 재고로 둔다. 최초 순번을 VIP는 800, 그 외는 1400으로 나눈 정수 몫만큼 줄이고 각각 4초, 6초마다 한 자리씩 줄인다. 한 자리는 남긴다. 빠른 클릭의 모의 경쟁에만 적용한다. |

## QC-07 예매처처럼 보이는 연습 화면

2026-12-30 사용자 결정으로 빠른 클릭을 실제 콘서트 예매 사이트처럼 바꾸고, 게임 표현은 필요한 곳에만 쓴다. 예매처별 화면 구조와 공지 버튼도 실제 사이트 방식을 따른다. [D-15](UI_RESTRUCTURE_PLAN.md#2-결정-사항)의 빠른 클릭 게임 톤은 이 결정으로 대체한다.
가상 브랜드 이름을 쓰고 실제 로고, 화면 이미지, 문구를 복제하지 않는 QC-02 결정은 유지한다.

작성자 제안

- 게임 표현(픽셀 서체, 순위판, 클릭맵)은 판이 끝난 뒤의 기록 영역에만 쓴다. 상세, 카운트다운, 공지, 예매창은 사이트 톤이다.
- 상세 화면 구조를 예매처마다 다르게 둔다. nar티켓은 오른쪽 고정 예매 상자와 달력, meron은 제목 위 배지와 하단 가로 예매 줄, day25는 달력과 회차, 버튼을 나란히 둔 각진 표, 티켓웨이는 포스터 옆 정보와 선택 상자다.
- 공지는 하단에 ‘오늘 하루 열지 않기’와 ‘닫기’를 둔다. [멜론티켓 공연 페이지](https://ticket.melon.com/performance/index.htm?prodId=210858)의 ‘닫기’, ‘오늘 하루 이 창을 열지 않음’을 참고했다. 한 장씩 넘기는 ‘확인했어요’(QC-04 사용자 결정)는 유지한다.
- 상세 정보의 항목 순서와 탭은 위 멜론티켓 페이지에서 확인했다. 다른 예매처의 배치는 이용 가이드와 일반적인 구성을 바탕으로 한 예시다.

[QuickClick.test.tsx](../frontend/src/pages/QuickClick.test.tsx)의 QC-07 수락 기준

- `QC-07 lays out each store with its own schedule control` nar티켓과 day25는 달력, meron은 시간표, 티켓웨이는 선택 상자로 회차를 고른다. 공연이 없는 날은 고를 수 없으며 네 유형 모두 선택한 회차가 예매 대상에 반영된다.
- `QC-07 keeps game styling out until the round ends` 대기, 카운트다운, 오픈 중에는 ‘티켓오픈까지’, ‘예매 진행 중’으로 안내하고 순위와 기록을 보여 주지 않는다. 판이 끝나면 기록 영역으로 초점을 옮긴다.
- `QC-07 hides the notice for the rest of the KST day` ‘오늘 하루 열지 않기’를 누르면 같은 예매처의 공지를 KST 자정까지 자동으로 열지 않는다. 다른 예매처와 ‘공지 다시 보기’에는 영향이 없다. 저장소를 쓸 수 없으면 닫기만 한다.
- `QC-07 moves through the detail tabs with the keyboard` 상세 탭 세 개를 클릭, 화살표, Home, End로 이동한다.

QC-01~QC-03의 ‘시작’은 ‘연습 시작’으로, 카운트다운의 OPEN IN과 OPEN!은 위 문구로 바꾼다. 3초, 조기 클릭, 기록과 업로드 규칙은 그대로다.

## QC-08 실제 좌석 수로 고르는 좌석

2026-12-30 사용자 결정으로 빠른 클릭의 모의 예매는 구역 선택부터 개별 좌석까지 공연장의 실제 좌석 수만큼 표시한다. QC-06의 구역별 가상 24석을 대체한다.

| 공연장 | 확인한 수치 | 연습 구성 |
| --- | --- | --- |
| KSPO DOME | [공식 시설 안내](https://www.ksponco.or.kr/olympicpark/menu.es?mid=a20301030800)의 2층 1~22구역 6,472석, 3층 23~52구역 7,477석, 수용인원 15,000석 | 구역별 좌석 수는 공식 값이다. 플로어 좌석 수는 공개되지 않아 수용인원과의 차이 1,051석을 여섯 구역에 나눈다. 합계 15,000석 |
| 고척스카이돔 | [오프메이트](https://www.offmate.kr/seat-map/3)의 콘서트 구역별 좌석 수. 1층 101~114구역 2,301석, 2층 201~210구역 1,285석, 3층 301~322구역 1,377석, 4층 401~424구역 5,404석, 플로어 F1~F20 8,616석 | 집계 값을 그대로 쓴다. 좌석 정보가 없는 외야(115, 211, 323, 425구역부터)는 무대 쪽으로 보고 넣지 않는다. 합계 18,983석 |
| 인스파이어 아레나 | [오프메이트](https://www.offmate.kr/seat-map/8)의 구역별 좌석 수와 [엔드 스테이지 배치도 사례](https://dikr.co.kr/%EC%9D%B8%EC%8A%A4%ED%8C%8C%EC%9D%B4%EC%96%B4-%EC%95%84%EB%A0%88%EB%82%98-%EC%A2%8C%EC%84%9D%EC%88%98-%EC%B5%9C%EB%8C%80-15000%EC%84%9D-%EC%B8%B5%EB%B3%84-%EB%B0%B0%EC%B9%98%EB%8F%84-%EC%A1%B0/). 1층 101~115구역 3,173석, 2층 201~215구역 3,602석, 3층 308~315구역 2,106석, 플로어 2,040석 | 집계 값을 그대로 쓴다. 208구역이 무대 정면이고 301~307구역은 배치도에 없다. 합계 10,921석 |

고척과 인스파이어 수치는 2026-12-30에 조회한 팬 사이트 집계이며 공식 자료가 아니다. 같은 사이트의 KSPO DOME 값을 공식 수치와 비교하면 2층 15구역은 평균 1%, 3층 20구역은 평균 12%(최대 20%) 차이가 난다. 사용자가 이 결과를 확인하고 두 공연장에 쓰기로 결정했다(2026-12-30).
열과 번호, 무대 위치, 플로어 배열은 연습용이다. 스카이박스와 테이블석은 넣지 않는다. 화면에서도 공식 수치와 팬 사이트 집계, 연습용 구성을 구분해 안내한다.
재고는 QC-06에서 승인한 비율을 구역 크기에 맞춰 적용한다. 3분의 1은 이미 팔린 상태로 시작하고 앞 열일수록 많이 팔려 있다. 남은 좌석은 순번이 800번(플로어) 또는 1,400번(그 외)을 채울 때마다, 4초 또는 6초가 지날 때마다 16분의 1씩 줄어든다. 그 사이에는 줄지 않는다. 이때는 남은 좌석 가운데 가장 앞 열부터 팔리고, 같은 열 안의 순서는 정해져 있지 않다. 구역마다 한 자리는 남긴다. 60초 선점, 이선좌, 이어하기 규칙은 유지한다.

수락 기준과 테스트

- [competition.test.ts](../frontend/src/features/practice/competition.test.ts) `QC-08 matches the published seat totals` 공연장과 층별 좌석 합계, 대표 구역의 값, 구역 번호의 중복 없음을 확인한다.
- 같은 파일 `QC-08 sells every section in proportion to rank and time` 순번과 시간이 늘면 잔여석이 줄고 플로어가 더 빨리 줄며 최소 한 자리가 남는다.
- 같은 파일 `QC-08 sells in steps from the front row` 순번 799와 800, 1,399와 1,400, 3.99초와 4초, 5.99초와 6초의 경계에서만 재고가 줄고, 새로 팔린 좌석보다 앞 열에 남은 좌석이 없다.
- 같은 파일 `QC-06 clamps elapsed time before the first inventory update` 기존 경계를 새 재고에도 적용한다.
- [QuickClick.test.tsx](../frontend/src/pages/QuickClick.test.tsx) `QC-08 shows every seat of the chosen section` 구역 배치도의 구역 수, 전체 좌석 수, 선택한 구역의 좌석 버튼 수가 실제 구성과 같다. 좌석 확대와 축소, Enter와 Space 키의 구역 선택이 가능하다.
- QC-05, QC-06의 예매 흐름 테스트는 새 구역과 좌석 이름으로 진행한다.
- 브라우저에서 320px와 1280px로 네 예매처의 상세, 구역, 좌석, 완료를 확인한다.

## GC-02 보안문자 연습

[PR #294](https://github.com/daven-park/IGotTicket/pull/294)로 develop에 병합했다. 검증 범위는 [진행 현황](PROGRESS.md)에 기록했다.

사용자 결정은 연습 홈에서 독립 진입, 난이도 선택, 로컬 가상 문자, 오답 재시도, 종료 후 시간과 정확도 분석, 재도전이다.
한 판은 사용자 결정으로 5문제다. 2026-12-19 사용자가 아래 난이도 표현, 입력과 오답 판정, 집계와 결과 표시의 기존안을 승인했다. 실전 인증창과 같은 영문 6자와 대소문자 무시 규칙을 유지한다.
난이도는 입력 길이를 고정하고 읽기 부담만 바꾼다. 쉬움은 직립, 보통은 실전처럼 기울기와 줄무늬, 어려움은 더 큰 기울기와 높이 차이를 준다.

| 수락 기준 | 테스트 위치와 이름 (frontend 기준) |
| --- | --- |
| 비회원도 홈에서 기록 표시 없는 연습 링크로 진입한다. 기존 스테이지 번호를 유지한다. | src/pages/PracticeHome.test.tsx, GC-02 home entry |
| 보통 기본, 난이도 미리보기와 조작 안내, 시작 시 입력에 초점. 메뉴와 통계 없이 진행하며 Esc나 나가기로 설정에 복귀한다. | src/pages/CaptchaPractice.test.tsx, GC-02 setup and exit |
| 영문 6자만 제출한다. 빈 값, 미완성, 한글과 조합 중 Enter는 집계하지 않는다. 오답이면 같은 번호에서 새 문자를 내고 안내, 입력 초기화, 초점 복귀를 한다. 정답은 바로 다음 문제로 넘어간다. | 같은 파일, GC-02 retry and scoring |
| 시작부터 마지막 정답까지 단조 시계로 측정한다. 오답 시간을 포함한 총 시간, 문제당 평균, 문제별 시간과 오답 수, 정답 수 / 유효 제출 수의 백분율을 표시한다. 시간은 초 소수 둘째 자리, 정확도는 소수 첫째 자리까지 표시한다. 재도전은 난이도만 유지하고 기록을 초기화한다. | 같은 파일, GC-02 retry and scoring |
| PC 키보드와 모바일 터치로 홈 진입부터 오답, 완료, 재도전까지 가로 넘침 없이 진행한다. 연습 결과를 전송하지 않는다. | e2e/captcha.spec.ts, GC-02 desktop, GC-02 mobile |

## GC-03 좌석 선택 연습

사용자 결정으로 기존 연습 모드에서 잔여석이 있는 구역을 다시 탐색하고 모의 선점 뒤 다른 좌석을 고를 수 있게 한다. 점수 계산, 기록 키, 랭킹, 챌린지는 유지한다.
모의 선점은 기본으로 꺼 둔다. 켜면 전체 잔여석이 2석 이상인 라운드에서 첫 유효 좌석 제출을 한 번만 선점 처리한다. 마지막 1석은 보호하며 시간은 계속 흐른다.

| 수락 기준 | 테스트 위치와 이름 (frontend 기준) |
| --- | --- |
| 연습 설정에서만 모의 선점을 선택한다. 설정을 끄면 바로 성공할 수 있다. 켠 경우 선점 안내와 함께 선택을 해제하고 새 좌석을 요구한다. 같은 조건 재시작 시 설정을 유지한다. | src/pages/Practice.test.tsx, GC-03 모의 선점 설정 |
| 로그인 후 연습 시작은 켜 둔 옵션을 복원한다. 이전 형식, 잘못된 옵션, 챌린지 또는 업로드는 선점을 켜지 않는다. | src/features/practice/practiceContinuation.test.ts, GC-03 로그인 복귀 |
| 구역 단계가 있는 연습은 선점 설정과 무관하게 좌석 화면에서 구역 목록으로 돌아갈 수 있다. 선택을 지우고 같은 잔여석을 다시 보여 준다. 구역과 좌석 소요 시간은 각 방문을 누적한다. | src/features/practice/usePracticeGame.test.ts, GC-03 잔여 구역 탐색 |
| 빈 선택, 닫힌 좌석, 다른 구역 좌석은 선점을 소비하지 않는다. 선점한 좌석을 제외하고 잔여 수를 갱신한다. 선택 구역이 비면 구역으로 돌아간다. 같은 구역에 자리가 남거나 구역 단계가 없으면 좌석 단계에 머문다. 중복 제출은 기록을 늘리지 않는다. 다음 라운드는 다시 한 번 선점할 수 있다. | 같은 파일, GC-03 선점 후 재선택 |
| 전체 1석이면 첫 유효 제출로 성공한다. 챌린지에는 구역 복귀나 선점이 적용되지 않는다. 선점 설정은 시드 수열과 기록 키를 바꾸지 않는다. | 같은 파일, GC-03 마지막 좌석과 챌린지 |
| 구역 복귀 또는 재선택 중 제한 시간이 지나면 진행 중인 단계에서 종료하고 실패한 라운드를 기록에 추가하지 않는다. | 같은 파일, GC-03 재선택 제한 시간 |
| 좁은 화면에서도 구역 재탐색, 선점 안내 확인, 다른 좌석 선택, 라운드 완료를 진행할 수 있다. 조작 요소에는 접근 가능한 이름을 제공한다. | e2e/practice-game.spec.ts, GC-03 구역 재탐색과 선점 복구 |
