# 화면 구조 개편 계획 (UIR)

> 상태: 기획 확정, 구현 미착수 (2026-12-06). 이 문서가 UIR 요구사항의 기준이다.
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
| D-2 | 클릭 순위는 가장 빠른 순서로 매긴다. 참여 인원 N명이면 오픈 시각부터 N초 구간에서 언제 눌렀는지로 티켓팅 시간과 순위를 정한다. 실제 참여자가 적으면 가상 참여자로 채운다 |
| D-3 | "오픈 후 클릭까지 N초" 표시는 필수다. [OPEN-01~04](CONTENT_SPEC.md#open--티켓오픈-예정)의 `ticketOpenAt`을 구현해 쓴다 |
| D-4 | "회원님에게 맞는 추천 콘서트"를 구현한다 |

## 3. 정보 구조 (IA)

### 상단 내비게이션

| 구분 | 현재 (`Layout.tsx`) | 목표 |
| --- | --- | --- |
| 주 메뉴 | 콘서트, 티켓팅 연습, 다른 예매처(flag), 예매내역, 문의(flag), 마이페이지, 관리자(flag) | **콘서트, 티켓팅 연습** 두 개 |
| 사용자 메뉴 | 이름, 로그아웃 | 이름을 누르면 드롭다운: 예매내역, 마이페이지, 문의(flag), 관리자(flag), 로그아웃 |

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
- 사용자·공연별 첫 클릭만 기록한다. Redis `ZADD NX`로 `queue:{concertId}:click` ZSET에 `userId`를 ms score로 넣는다. 재클릭은 첫 값을 돌려준다.
- `ticketOpenAt`이 `null`인 공연은 기록하지 않는다(`404`). 오픈 전 클릭은 `409 TICKET_NOT_OPEN`이며 기록하지 않는다(OPEN-03과 같은 코드).

### 순위 계산: N명, N초 구간

공연마다 참여 인원 `N`을 둔다(기본 10,000, 설정값). 구간은 오픈 시각부터 `N`초다.

- 실제 참여자 수 `R` = `ZCARD`, 가상 참여자 수 `V = max(0, N − R)`
- 가상 참여자는 구간 `N`초에 고르게 배치한다. `k`번째(1부터) 가상 참여자의 티켓팅 시간은 `k × N / V`초다.
  실제 참여자가 나뿐이면 거의 1초에 1명꼴이다.
- 내 티켓팅 시간이 `t`초일 때
  - 나보다 빠른 실제 참여자 = `ZCOUNT`로 `t`보다 작은 score 수
  - 나보다 빠른 가상 참여자 = `clamp(ceil(t × V / N) − 1, 0, V)`. 같은 시각이면 나를 앞에 둔다
  - 순위 = 빠른 실제 + 빠른 가상 + 1, 전체 = `R + V`
  - 상위 X% = `ceil(순위 / 전체 × 100)`
- 예: N = 10,000이고 실제 참여자가 나뿐이면(R = 1, V = 9,999) 0.214초는 1위, 3.512초는 4위, 구간을 넘기면 10,000위다.
- 늦게 누른 사람은 항상 시간이 더 길다. 그래서 실제 참여자 사이의 내 순위는 이후 클릭으로 바뀌지 않는다.
- 결과 화면에 실제·가상 인원을 함께 표시한다. 가상 인원을 실제처럼 보이게 하지 않는다.

## 5. 추천 콘서트 (D-4)

- 로그인 사용자: `GET /api/concerts/recommendations?size=4`. 규칙 기반으로 시작한다.
  1. 후보: `status = AVAILABLE`, 공연일이 지나지 않았고, 사용자가 이미 예매하지 않은 자체 공연
  2. 점수: 예매 이력(`CONFIRMED`)과 아티스트가 같으면 +3, 공연장이 같으면 +1. [WISH](CONTENT_SPEC.md#wish--찜)가 구현되면 찜한 공연의 아티스트 +2를 더한다
  3. 정렬: 점수 내림차순, 같으면 `ticketOpenAt` 오름차순(`null`은 뒤로), 그다음 id 오름차순
  4. 점수가 0인 후보만 있으면 빈 목록을 반환한다
- 비로그인이거나 추천이 비어 있으면 홈은 [OPEN-02](CONTENT_SPEC.md#open--티켓오픈-예정) `GET /api/concerts/upcoming`으로 "곧 예매가 열리는 공연"을 보여준다.
- 외부 공연은 추천 후보에 넣지 않는다.

## 6. 요구사항과 수락 기준

테스트 이름에 ID를 넣는다. 백엔드 클래스 이름은 구현 시 기존 패키지 구조에 맞춘다.

### P1 내비게이션 (프론트)

| ID | 수락 기준 | 테스트 |
| --- | --- | --- |
| UIR-01 | 데스크톱·모바일 주 메뉴는 로그인 여부와 flag에 관계없이 "콘서트", "티켓팅 연습" 두 개다 | `components/Layout.test.tsx` ‘UIR-01’ |
| UIR-02 | 로그인 사용자는 이름 버튼으로 사용자 메뉴를 연다. 예매내역, 마이페이지, 로그아웃이 있고 문의·관리자는 flag와 권한에 따라 보인다. Esc와 바깥 클릭으로 닫히고 버튼에 `aria-expanded`가 있다 | `Layout.test.tsx` ‘UIR-02’ |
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
| UIR-32 | 가상 참여자 계산은 순수 함수다. `t`가 커질수록 빠른 가상 참여자 수가 줄지 않는다. N = 10,000, R = 1일 때 0.214초 → 0명, 3.512초 → 3명, 3.0초 → 2명, 20,000초 → 9,999명이다. R ≥ N이면 0명이다 | `VirtualParticipantsTest` |
| UIR-33 | `GET /api/queue/click-rank?concertId=`는 4장 공식대로 `rank`, `total`, `topPercent`를 반환한다. N = 3, 실제 3명(0.1, 0.2, 0.3초)이면 0.2초 사용자는 2위, 전체 3, 상위 67%다. 기록이 없으면 `404` | `ClickRankServiceTest`, `QueueControllerTest` |

### P5 순위 결과 화면 (프론트)

| ID | 수락 기준 | 테스트 |
| --- | --- | --- |
| UIR-40 | 예매 클릭 시 click 요청과 availability를 동시에 보낸다. click 실패는 화면 전환을 막지 않는다 | `ConcertDetail.test.tsx` ‘UIR-40’ |
| UIR-41 | 대기열에서 READY가 되면 결과 카드(티켓팅 시간 `0.000초`, N명 중 M번째, 상위 X%, 실제·가상 인원)를 보여준 뒤 예매 화면으로 이동한다. 기존 READY 이동 테스트를 유지한다 | `QueueWait.test.tsx` ‘UIR-41’ |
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

## 7. 단계와 PR 순서

| 순서 | 범위 | 선행 |
| --- | --- | --- |
| 1 | P1 내비게이션 | 없음 |
| 2 | P2 대기열 화면 | 없음 (1과 병렬 가능) |
| 3 | P3 OPEN-01~04 | 없음. queue 회귀가 필요하다 |
| 4 | P4 티켓팅 시간과 순위 | 3 |
| 5 | P5 순위 결과 화면 | 2, 4 |
| 6 | P6 추천 API와 홈 | 3 (오픈 임박 섹션이 OPEN-02를 쓴다) |

PR마다 독립적으로 develop에 병합한다. API·DB가 바뀌는 PR은 같은 PR에서 API·DB·services 문서를 고친다.
테스트·빌드·커버리지는 AWS 원격에서 실행하고 Mac에서는 정적 검사만 한다.

## 8. 남은 확인 사항

- 참여 인원 기본값 10,000은 임시값이다. 공연 규모(`totalSeats`)에 맞출지는 P4 구현 전에 정한다.
- 클릭 기록이 추가하는 Redis 쓰기 부하는 [부하 명세](LOAD_TEST_SPEC.md) 범위에서 따로 확인한다. 실제 서비스 부하는 별도 승인 범위다.

## 9. 범위 밖

- 외부 공연 수집 활성화(약관 확인 전), 결제
- 다중 Pod 안전성 gate 이전의 replica 증가
