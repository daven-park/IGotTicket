# 화면 구조 개편 계획 (UIR)

> 상태: 기획 확정 (2026-12-06), 순위 모델 확정 (2026-12-08), 구현 미착수. 이 문서가 UIR 요구사항의 기준이다.
> 계약은 [Frontend](FRONTEND_SPEC.md#화면-구조-개편-uir-계획), [API](API_SPEC.md#virtual-room-클릭-순위추천-api-uir-계획),
> [대기열](services/queue.md#예매-클릭-순위-uir-계획), [공연](services/concert.md#추천-타입-uir-계획)에 반영했다.
> 구현은 [테스트 정책](TEST_POLICY.md) 순서(스펙 → 테스트 → 구현)를 따른다.

## 1. 배경과 목표

이 프로젝트는 티켓 오픈 트래픽을 감당하는 대기열 서비스 **Virtual Room**으로 시작했다.
Phase 1~7에서 좌석 동시성, Redis 대기열, 부하·장애 테스트로 그 서비스가 트래픽을 감당하는지 검증했다.

이제 서비스는 콘서트 예매를 돕는 **IGoTTicket**으로 바뀌었다. 새로 만든 기능을 따로 붙이지 않고,
이미 구현한 서비스를 콘텐츠의 재료로 쓴다.

| 기존 자산 | IGoTTicket에서의 쓰임 |
| --- | --- |
| Virtual Room 대기열 (`QueueService`, SSE, availability) | 예매 클릭을 기록하고 "오픈 후 몇 초에 눌렀는지, 몇 번째인지"를 겨루는 게임 |
| 티켓팅 연습 게임 (`/practice`) | 클릭 순위를 줄이는 연습장 |
| 외부 공연 수집 (`ExternalConcerts`, AGG) | 한 홈에서 여러 예매처 공연 모아보기 |
| 계획된 콘텐츠 (OPEN, WISH) | 예매 오픈 시각과 카운트다운, 추천의 근거 데이터 |

## 2. 결정 사항 (2026-12-06 사용자 확정)

| ID | 결정 |
| --- | --- |
| D-1 | "콘서트" 탭은 한 홈에서 여러 공연을 모아 보여준다 |
| D-2 | 클릭 순위는 가장 빠른 순서로 매긴다. 참여 인원 N명(기본 10,000)이 오픈 직후 1~2분 안에 몰린다고 가정하고, 언제 눌렀는지로 티켓팅 시간과 순위를 정한다. 실제 참여자가 적으면 가상 참여자로 채운다. 처음 계획한 N초 균등 배치는 2026-12-08 사용자 결정으로 이 가정으로 바꿨다 |
| D-3 | "오픈 후 클릭까지 N초" 표시는 필수다. [OPEN-01~04](CONTENT_SPEC.md#open--티켓오픈-예정)의 `ticketOpenAt`을 구현해 쓴다 |
| D-4 | "회원님에게 맞는 추천 콘서트"를 구현한다 |
| D-5 | 참여 인원 `N` = 10,000, 가상 참여자는 오픈 직후 몰림 분포(`W` = 120초, `τ` = 10초), 기록 정밀도는 ms다 (2026-12-08) |

## 3. 정보 구조 (IA)

### 상단 내비게이션

| 구분 | 현재 (`Layout.tsx`) | 목표 |
| --- | --- | --- |
| 주 메뉴 | 콘서트, 티켓팅 연습, 다른 예매처(flag), 예매내역, 문의(flag), 마이페이지, 관리자(flag) | **콘서트, 티켓팅 연습** 두 개 |
| 사용자 메뉴 | 이름, 로그아웃 | 이름을 누르면 드롭다운: 예매내역, 마이페이지, 다른 예매처(flag), 문의(flag), 관리자(flag), 로그아웃 |

라우트는 삭제하지 않는다.

### 페이지

| 경로 | 현재 | 목표 |
| --- | --- | --- |
| `/` | 자체 공연 목록 | 콘서트 홈: 추천(또는 오픈 임박) → 자체 예매 공연 → 다른 예매처 공연(flag) |
| `/concerts/:id` | 상세, 예매 버튼 | 오픈 전 카운트다운(OPEN-04), 오픈 후 예매 버튼 활성화 |
| `/queue/:concertId` | 다크 전용 대기 화면 | 라이트 기본, 실시간 순번, READY 시 클릭 순위 결과 |
| `/booking-room/:concertId` | 예매 | 대기 없이 들어온 사용자에게 클릭 순위 배너 |
| `/practice` | 연습 게임 | 유지. 클릭 순위 결과에서 들어오는 진입점 추가 |
| `/external-concerts` | flag 뒤 별도 화면 | 유지. 홈 섹션의 "더 보기" 대상 |

## 4. 예매 클릭 순위 (D-2, D-3)

### 대기열 순번을 쓰지 않는 이유

코드에서 확인한 사실:

- `QueueService` 입장 Lua는 공연별 `INCR` 시퀀스를 waiting ZSET score로 쓴다. 응답의 `position`은 `ZRANK`, `totalWaiting`은 `ZCARD`다.
  입장 직후에는 항상 맨 뒤라서 이 값으로는 순위를 만들 수 없다.
- availability에서 대기열이 필요 없다고 판정된 사용자는 대기열에 들어가지 않아 시퀀스가 없다.
- 시퀀스는 리셋되지 않는 누적값이고, 재입장(`REPLACE_SESSION_SCRIPT`)도 새 번호를 받는다.

그래서 순위는 티켓팅 시간(클릭 시각 − `ticketOpenAt`)으로 매긴다. 대기열을 거쳤는지와 관계없이 모든 사용자를 같은 기준으로 비교할 수 있다.

### 티켓팅 시간 기록

- 예매 클릭 시 프론트는 `POST /api/queue/click`과 기존 availability를 동시에 보낸다. 화면 전환은 availability 결과만 기다린다.
  availability는 GET이라 부수효과를 넣지 않는다.
- 서버가 요청을 받은 시각으로 티켓팅 시간을 계산한다. 클라이언트가 보낸 시각은 쓰지 않는다.
- 저장 단위는 ms 정수, 화면 표시는 소수점 셋째 자리까지의 초(예: `3.512초`)다.
- 사용자·회차별 첫 클릭만 기록한다. Redis `ZADD NX`로 `queue:{concertId}:click:{openEpochSec}` ZSET에 `userId`를 ms score로 넣는다. 재클릭은 첫 값을 돌려준다.
- `ticketOpenAt`이 `null`인 공연은 기록하지 않는다(`404`). 오픈 전 클릭은 `409 TICKET_NOT_OPEN`이며 기록하지 않는다(OPEN-03과 같은 코드).

### 순위 계산: 오픈 직후에 몰리는 가상 참여자

실제 콘서트 예매는 오픈 후 1~2분 안에 수만 명이 몰리고, 그중 대부분이 처음 몇 초에 누른다. 가상 참여자도 이렇게 배치한다.

설정값 세 개를 둔다.

| 값 | 기본 | 뜻 |
| --- | --- | --- |
| `N` | 10,000 | 참여 인원(실제 + 가상) |
| `W` | 120초 | 모든 가상 참여자가 누르는 구간 |
| `τ` | 10초 | 몰림 정도. 작을수록 앞쪽에 더 몰린다 |

- 실제 참여자 수 `R` = `ZCARD`, 가상 참여자 수 `V = max(0, N − R)`
- 가상 참여자의 클릭 시각은 `W`초에서 자른 지수 분포를 따른다. `t`초까지 누른 비율은
  `F(t) = (1 − e^(−t/τ)) / (1 − e^(−W/τ))`다.
  기본값이면 절반이 6.9초, 90%가 23초, 99%가 46초 안에 누르고, 120초에 모두 누른다.
- 내 티켓팅 시간이 `t`초일 때
  - 나보다 빠른 실제 참여자 = `ZCOUNT`로 `t`보다 작은 score 수
  - 나보다 빠른 가상 참여자 = `t > W`이면 `V`, 아니면 `clamp(ceil(V × F(t)) − 1, 0, V)`. 같은 시각이면 나를 앞에 둔다
  - 순위 = 빠른 실제 + 빠른 가상 + 1, 전체 = `R + V`
  - 상위 X% = `ceil(순위 / 전체 × 100)`
- 예: 기본값이고 실제 참여자가 나뿐이면(R = 1, V = 9,999)

  | 내 기록 | 순위 | 상위 |
  | --- | --- | --- |
  | 0.214초 | 212위 | 3% |
  | 1초 | 952위 | 10% |
  | 3.512초 | 2,962위 | 30% |
  | 10초 | 6,321위 | 64% |
  | 120초 초과 | 10,000위 | 100% |

- 순위는 ms 단위로 갈린다. 처음 몇 초에는 1ms에 약 1명꼴이라 소수점 셋째 자리가 순위를 바꾼다.
- 계산은 백엔드 한 곳에서 한다. 같은 입력이면 같은 결과가 나오도록 `exp`만 쓰는 닫힌 식으로 둔다.
- 늦게 누른 사람은 항상 시간이 더 길다. 그래서 실제 참여자 사이의 내 순위는 이후 클릭으로 바뀌지 않는다.
- 결과 화면에 실제·가상 인원을 함께 표시한다. 가상 인원을 실제처럼 보이게 하지 않는다.

### 회차

클릭 순위는 오픈 순간에만 겨룰 수 있다. 오픈이 지난 공연에서도 다시 체험할 수 있도록 회차를 둔다.

- 회차는 `ticketOpenAt` 값 하나다. 키에 오픈 시각(epoch 초)을 넣으므로 관리자가 `ticketOpenAt`을 새 시각으로 바꾸면 새 회차가 시작된다.
  이전 회차 기록은 지우지 않고 TTL로 정리한다(마지막 기록 후 7일).
- `ticketOpenAt` 변경은 기존 공연 수정 API(`PUT /api/concerts/{id}`, ADMIN)로 한다. 수정 폼에 입력 칸을 둔다(OPEN-01 구현 범위).
- 회차를 바꿔도 좌석·예매 데이터는 그대로다. 체험용 공연의 좌석 초기화는 이번 범위 밖이다.
- 순위 조회는 현재 `ticketOpenAt`의 회차만 본다.

### 예외 상황

| 상황 | 동작 |
| --- | --- |
| 비로그인 사용자가 예매 클릭 | 기존처럼 로그인으로 보낸다. 클릭은 기록하지 않는다. 로그인 후 다시 누른 시각이 기록된다 |
| 여러 탭에서 동시에 클릭 | 사용자 기준 첫 1건만 남는다(UIR-31) |
| click 요청 실패 | 재시도하지 않는다. 늦게 보낸 재시도는 티켓팅 시간이 달라지기 때문이다. 결과 화면은 순위 영역을 숨긴다 |
| 오픈 직후 대기열 진입, 대기 중 새로고침 | 클릭 기록은 이미 서버에 있으므로 READY 때 그대로 조회한다 |
| 회차 변경 중 클릭 | 요청 시점의 `ticketOpenAt`으로 계산한다. 새 회차가 아직 오픈 전이면 `409` |

## 5. 추천 콘서트 (D-4)

- 로그인 사용자: `GET /api/concerts/recommendations?size=4`. 규칙 기반으로 시작한다.
  1. 후보: `status = AVAILABLE`, 공연일이 지나지 않았고, 사용자가 이미 예매하지 않은 자체 공연
  2. 점수: 예매 이력(`CONFIRMED`)과 아티스트가 같으면 +3, 공연장이 같으면 +1. [WISH](CONTENT_SPEC.md#wish--찜)가 구현되면 찜한 공연의 아티스트 +2를 더한다
  3. 정렬: 점수 내림차순, 같으면 `ticketOpenAt` 오름차순(`null`은 뒤로), 그다음 id 오름차순
  4. 점수가 0인 후보만 있으면 빈 목록을 반환한다
- 비로그인이거나 추천이 비어 있으면 홈은 [OPEN-02](CONTENT_SPEC.md#open--티켓오픈-예정) `GET /api/concerts/upcoming`으로 "곧 예매가 열리는 공연"을 보여준다.
- 외부 공연은 추천 후보에 넣지 않는다.

## 6. 화면 상세

문구는 담백한 명사형으로 쓴다. 수치는 예시다.

### 사용자 메뉴 (UIR-02)

| 요소 | 내용 |
| --- | --- |
| 트리거 | "{이름}님" 버튼, 펼침 화살표 |
| 항목 순서 | 예매내역 · 마이페이지 · 다른 예매처(flag) · 문의(flag) · 관리자(flag, ADMIN) · 구분선 · 로그아웃 |
| 모바일 | 햄버거 메뉴 안에서 주 메뉴 아래 같은 순서로 나열 |
| 접근성 이름 | 주 메뉴 `nav` "주 메뉴", 햄버거 버튼 "전체 메뉴"(`aria-expanded`), 모바일 펼침 영역 `nav` "모바일 메뉴" |

다른 예매처는 2026-12-09 사용자 결정으로 헤더 주 메뉴에서 사용자 메뉴로 옮긴다. 비로그인 사용자는 P6 홈 섹션(UIR-53) 전까지 직접 주소로만 들어간다.

### 공연 상세 카운트다운 (OPEN-04)

| 상태 | 버튼 | 보조 문구 |
| --- | --- | --- |
| 오픈 전 | 비활성 "예매 오픈까지 00:12:05" | "12월 20일 20:00 오픈" |
| 오픈 후 | 활성 "예매하기" | 없음 |
| `ticketOpenAt = null` | 활성 "예매하기" | 없음 |

### 클릭 순위 결과 카드 (UIR-41, UIR-42)

| 영역 | 문구 |
| --- | --- |
| 라벨 | "나의 티켓팅 기록" |
| 주 수치 | "3.512초" |
| 순위 | "10,000명 중 2,962번째" |
| 보조 | "상위 30%" · "실제 1명 · 가상 9,999명" |
| 링크 | "연습하고 순위 줄이기" |

- 표시와 이동 시점은 UIR-41, UIR-42를 따른다. 1.5초 지연은 READY 유효 시간(현재 `ready-ttl-seconds: 300`)에 비해 짧다.
- 예매 화면 배너 문구: "티켓팅 기록 3.512초 · 10,000명 중 2,962번째". 닫기 버튼이 있다.

### 콘서트 홈 (UIR-51~53)

| 순서 | 섹션 제목 | 내용 |
| --- | --- | --- |
| 1 | "회원님에게 맞는 추천 콘서트" 또는 "곧 예매가 열리는 공연" | 카드 4개, 오픈 시각 표시 |
| 2 | "IGoTTicket 예매 공연" | 기존 목록, 검색 유지 |
| 3 | "다른 예매처 공연" (flag) | 출처 라벨, "예매처에서 보기", "더 보기" |

## 7. 요구사항과 수락 기준

테스트 이름에 ID를 넣는다. 백엔드 클래스 이름은 구현 시 기존 패키지 구조에 맞춘다.

### P1 내비게이션 (프론트)

| ID | 수락 기준 | 테스트 |
| --- | --- | --- |
| UIR-01 | 데스크톱·모바일 주 메뉴는 로그인 여부와 flag에 관계없이 "콘서트", "티켓팅 연습" 두 개다. 햄버거 버튼에 `aria-expanded`가 있고 모바일 메뉴는 항목 선택으로 닫힌다 | `components/Layout.test.tsx` ‘UIR-01 main navigation’: `desktop and mobile main menus have only two items (%s)`, `links main items to their routes`, `marks the hamburger expanded state and closes the mobile menu after navigation` |
| UIR-02 | 로그인 사용자는 이름 버튼("{이름}님", 펼침 화살표)으로 사용자 메뉴를 연다. 화살표는 접근 이름에 들어가지 않는다. 예매내역, 마이페이지, 로그아웃이 있고 다른 예매처·문의·관리자는 flag와 권한에 따라 보인다. 항목은 6장 순서를 따른다. Esc, 바깥 클릭, 메뉴 밖 링크의 키보드 활성화, 항목 선택으로 닫히고 버튼에 `aria-expanded`가 있다. 메뉴가 열린 채 로그인이 해제되면(토큰 갱신 실패 등) 오류 없이 닫히고, 다시 로그인해도 닫힌 상태다. 메뉴가 열린 채 화면이 Layout 밖으로 바뀌어도 오류가 없다. 비로그인이면 이름 버튼 대신 로그인·회원가입이 있고, 모바일의 로그인·회원가입·예매내역은 누르면 해당 경로로 가며 모바일 메뉴가 닫힌다 | `Layout.test.tsx` ‘UIR-02 user menu’: `shows login and signup instead of a user menu for guests`, `navigates and closes the mobile menu from each auth link (%s, %s)`, `opens from the name button and lists items in order for a member with all flags on`, `shows a decorative expand arrow next to the name`, `adds the admin item only for administrators with the admin flag`, `hides flagged items when flags are off, even for administrators`, `closes with Escape, outside click and item selection`, `ignores other keys and toggles closed from the name button`, `closes the user menu without errors when the session ends while it is open`, `closes when a link outside the menu is activated from the keyboard`, `ignores outside presses after the layout is removed with the menu open`, `logs out from the user menu and closes it`, `lists main items then user items in the same order on mobile` |
| UIR-03 | `/bookings`, `/mypage`, `/inquiry`, `/admin` 직접 진입은 기존처럼 동작한다 | `Pages.test.tsx` 기존 테스트 유지 |

### P2 대기열 화면 (프론트)

| ID | 수락 기준 | 테스트 |
| --- | --- | --- |
| UIR-10 | `QueueWait`는 라이트 기본이고 다크 토글을 지원한다 | `QueueWait.test.tsx` ‘UIR-10’ |
| UIR-11 | WAITING 동안 실시간 순번과 예상 대기 시간을 보여준다. 기존 UX-07·UX-08 테스트는 전부 통과를 유지한다 | `QueueWait.test.tsx` 기존 + ‘UIR-11’ |

### P3 예매 오픈 시각

[OPEN-01~04](CONTENT_SPEC.md#open--티켓오픈-예정)를 그 명세의 수락 기준과 테스트대로 구현한다. UIR은 따로 요구사항을 두지 않는다.

### P4 티켓팅 시간과 순위 (백엔드)

| ID | 수락 기준 | 테스트 |
| --- | --- | --- |
| UIR-30 | `POST /api/queue/click`은 서버 수신 시각으로 티켓팅 시간을 계산해 첫 클릭만 저장하고 `ticketingMs`를 반환한다. 두 번째 요청은 첫 값을 그대로 돌려준다. 비로그인 `401`, 오픈 전 `409 TICKET_NOT_OPEN`, `ticketOpenAt = null`이면 `404` | `ClickRankServiceTest`(Testcontainers Redis), `QueueControllerTest` |
| UIR-31 | 같은 사용자의 클릭이 동시에 여러 번 와도 저장은 1건이다 | `ClickRankServiceTest` 동시성 |
| UIR-32 | 가상 참여자 계산은 순수 함수다. `t`가 커질수록 빠른 가상 참여자 수가 줄지 않는다. 기본값(N = 10,000, W = 120, τ = 10), R = 1일 때 0초 → 0명, 0.214초 → 211명, 3.512초 → 2,961명, 10초 → 6,320명, 30초 → 9,501명, 120.001초 → 9,999명이다. R ≥ N이면 0명이다 | `VirtualParticipantsTest` |
| UIR-33 | `GET /api/queue/click-rank?concertId=`는 4장 공식대로 `rank`, `total`, `topPercent`를 반환한다. N = 3, 실제 3명(0.1, 0.2, 0.3초)이면 0.2초 사용자는 2위, 전체 3, 상위 67%다. 기록이 없으면 `404` | `ClickRankServiceTest`, `QueueControllerTest` |
| UIR-34 | `ticketOpenAt`을 바꾸면 새 회차로 기록된다. 이전 회차에 기록이 있던 사용자도 새 회차에서 첫 클릭이 다시 저장되고, 순위는 새 회차 기록만 센다. 회차 키에는 TTL이 걸린다 | `ClickRankServiceTest` 회차 |

### P5 순위 결과 화면 (프론트)

| ID | 수락 기준 | 테스트 |
| --- | --- | --- |
| UIR-40 | 예매 클릭 시 click 요청과 availability를 동시에 보낸다. click 실패는 화면 전환을 막지 않는다 | `ConcertDetail.test.tsx` ‘UIR-40’ |
| UIR-41 | 대기열에서 READY가 되면 결과 카드(티켓팅 시간 `0.000초`, N명 중 M번째, 상위 X%, 실제·가상 인원)를 보여주고 1.5초 뒤 또는 "바로 예매하기" 클릭 시 예매 화면으로 이동한다. 순위 조회가 실패하거나 느리면 카드 없이 기존처럼 이동한다. 기존 READY 이동 테스트를 유지한다 | `QueueWait.test.tsx` ‘UIR-41’ |
| UIR-42 | 대기 없이 들어온 사용자는 예매 화면 상단 배너로 같은 결과를 본다. 순위 조회가 `404`면 배너를 숨긴다 | `BookingRoom.test.tsx` ‘UIR-42’ |
| UIR-43 | 결과에 "연습하고 순위 줄이기" 링크가 있고 `/practice?from=queue`로 간다. 연습 시작 화면에 안내 한 줄을 보여주며 게임 판정·기록 로직은 바꾸지 않는다 | `QueueWait.test.tsx`, `Practice.test.tsx` ‘UIR-43’ |
| UIR-44 | 초 표시는 순수 함수로 만든다. 3512ms → `3.512초`, 0ms → `0.000초` | `features/queue/clickRank.test.ts` |

### P6 콘서트 홈과 추천

| ID | 수락 기준 | 테스트 |
| --- | --- | --- |
| UIR-50 | 추천 API는 5장 규칙대로 후보를 거르고 정렬한다. 이미 예매한 공연, 지난 공연, 매진 공연은 나오지 않는다. 비로그인 `401` | `ConcertRecommendationServiceTest`, `ConcertControllerTest` |
| UIR-51 | 홈 첫 섹션은 로그인·추천 있음이면 "회원님에게 맞는 추천 콘서트", 그 밖에는 OPEN-02의 "곧 예매가 열리는 공연"이다. 추천 실패 시 오픈 임박으로 대체한다 | `ConcertList.test.tsx` ‘UIR-51’ |
| UIR-52 | 홈은 첫 섹션 → 자체 예매 공연 → 다른 예매처 공연 순서다. 한 섹션의 조회 실패는 그 섹션만 숨긴다 | `ConcertList.test.tsx` ‘UIR-52’ |
| UIR-53 | 다른 예매처 섹션은 `VITE_ENABLE_EXTERNAL_CONCERTS=true`일 때만 렌더링하고, 카드는 "예매처에서 보기"로 원 사이트에 연결한다. "더 보기"는 `/external-concerts`로 간다 | `ConcertList.test.tsx` ‘UIR-53 flag on/off’ |
| UIR-54 | 자체 예매 공연 카드는 기존 상세 → availability → 대기열 흐름으로 이어진다 | 기존 `ConcertDetail.test.tsx` 유지 |

## 8. 단계와 PR 순서

| 순서 | 범위 | 선행 |
| --- | --- | --- |
| 1 | P1 내비게이션 | 없음 |
| 2 | P2 대기열 화면 | 없음 (1과 병렬 가능) |
| 3 | P3 OPEN-01~04 | 없음. queue 회귀가 필요하다 |
| 4 | P4 티켓팅 시간과 순위 | 3 |
| 5 | P5 순위 결과 화면 | 2, 4 |
| 6 | P6 추천 API와 홈 | 3 (오픈 임박 섹션이 OPEN-02를 쓴다) |

PR마다 독립적으로 develop에 병합한다. API·DB가 바뀌는 PR은 같은 PR에서 API·DB·services 문서를 고친다.
테스트·빌드·커버리지는 [AGENTS 실행 위치](../AGENTS.md#실행-위치-2026-12-09-사용자-변경)를 따르고, 머지 판정은 PR CI 결과로 한다.

## 9. 남은 확인 사항

- `N`을 공연별로 바꾸는 설정은 P4에서 다룬다. `W`·`τ`는 실제 참여 기록이 쌓이면 다시 맞춘다.
- 클릭 기록이 추가하는 Redis 쓰기 부하는 [부하 명세](LOAD_TEST_SPEC.md) 범위에서 따로 확인한다. 실제 서비스 부하는 별도 승인 범위다.

## 10. 범위 밖

- 외부 공연 수집 활성화(약관 확인 전), 결제, 체험용 공연의 좌석·예매 초기화
- 다중 Pod 안전성 gate 이전의 replica 증가
