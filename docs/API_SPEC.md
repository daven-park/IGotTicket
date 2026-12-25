# API Specification — 콘서트 티켓팅 시스템

game 챌린지의 비동기 제출 응답, 본인 지급 상태 조회와 core의 멱등 정산 API의 변경 계약은 [game-core 정산 계약](GAME_CORE_TRANSACTION_PLAN.md#구현-계약)을 따른다.

DEMO-08 취소 후 재예매 계약과 V4의 활성 예매 유일성 전환은 [Booking 계약](services/booking.md#demo-08-취소-후-재예매-계약)을 따른다. 기존 전체 seat_id 유일 제약 설명은 이전 schema 기록이며 새 전환은 실제 검증과 배포 결과로 구분한다.

> 백엔드/프론트엔드 개발 시 이 문서를 우선 참조할 것.
> Phase별로 API가 변경되는 경우 해당 Phase에 명시한다.

---

## 기본 규칙

- Base URL:
  - 로컬: `http://localhost:8080`
  - 운영: `https://{domain}` (추후 결정 시 업데이트)
  - 프론트 `.env` 설정:
    ```
    VITE_API_BASE_URL=http://localhost:8080
    # 운영 시: VITE_API_BASE_URL=https://{domain}
    ```
- 모든 요청/응답은 `application/json`
- 인증이 필요한 API는 헤더에 JWT 포함

```
Authorization: Bearer {accessToken}
X-Queue-Token: {queueToken}    // 대기열 통과 후 예매 요청 시 (Phase 4)
```

### 공통 응답 형식
```json
{
  "success": true,
  "data": { ... },
  "message": "optional"
}
```

P5부터 오류 `ApiResponse`에 선택 문자열 필드 `code`를 추가한다. 기존 `success`, `data`, `message`는 유지하며 기존 클라이언트는 `code`를 무시할 수 있다. 코드가 지정된 오류는 [실전 개인 모드 API](#실전-개인-모드-api-p5)를 따른다.

### 공통 에러 코드
| HTTP Status | 의미 |
|-------------|------|
| 400 | 잘못된 요청 (유효성 검사 실패) |
| 401 | 인증 필요 (토큰 없음/만료) |
| 403 | 권한 없음 |
| 404 | 리소스 없음 |
| 409 | 충돌 (중복 예매 등) |
| 410 | 실전 방 종료 (P5) |
| 429 | 요청 초과 → 대기열 진입 필요 (Phase 4) |
| 500 | 서버 오류 |

---

## 인증 API

| Method | URL | Request Body | Response | 비고 |
|--------|-----|-------------|----------|------|
| POST | `/api/auth/signup` | `SignupRequest` | `User` | |
| POST | `/api/auth/login` | `LoginRequest` | `LoginResponse` | JWT 발급. 동시 로그인 처리 한도 초과 시 `429` + `Retry-After` 반환. P5의 BOT 로그인은 잘못된 자격 증명과 같은 `401` 응답을 반환 |
| POST | `/api/auth/logout` | `{ "refreshToken": string }` | - | 인증된 현재 access token과 refresh token을 Redis에 만료 시각까지 폐기 |
| POST | `/api/auth/refresh` | `{ "refreshToken": string }` | `{ "accessToken": string }` | |

```json
// POST /api/auth/signup
{
  "email": "user@example.com",
  "password": "string",
  "name": "홍길동"
}

// POST /api/auth/login
{
  "email": "user@example.com",
  "password": "string"
}
// Response
{
  "accessToken": "eyJ...",
  "refreshToken": "eyJ...",
  "user": { "id": 1, "email": "...", "name": "...", "role": "USER" }
}
```

---

## 사용자 API

| Method | URL | Request Body | Response | 인증 |
|--------|-----|-------------|----------|------|
| GET | `/api/users/me` | - | `User` | O |
| PUT | `/api/users/me` | `UpdateUserRequest` | `User` | O |

```json
// PUT /api/users/me
{
  "name": "새이름",
  "password": "newpassword"   // optional
}
```

---

## 콘서트 API

### 조회 API

| Method | URL | Query Params | Response | 인증 |
|--------|-----|-------------|----------|------|
| GET | `/api/concerts` | `search`, `page`, `size` | `PageResponse<Concert>` | X |
| GET | `/api/concerts/:id` | - | `Concert` | 일반 공개, P5 REAL은 방 소유자만 |
| GET | `/api/concerts/:id/seats` | - | `Seat[]` | 일반 공개, P5 REAL은 방 소유자만 |

```json
// GET /api/concerts?search=아이유&page=0&size=10
// Response
{
  "content": [ { "id": 1, "title": "아이유 콘서트", ... } ],
  "totalElements": 1,
  "totalPages": 1,
  "page": 0,
  "size": 10
}

// GET /api/concerts/1/seats
[
  { "id": 1, "section": "A", "row": "1", "number": 1, "grade": "VIP", "price": 150000, "status": "AVAILABLE" },
  ...
]
```

P5에서는 목록과 검색에 `NORMAL` 공연만 포함한다. `REAL` 공연 상세와 좌석은 방 소유자만 조회할 수 있고 그 외에는 `404`다. [실전 개인 모드 API](#실전-개인-모드-api-p5)를 따른다.

### 관리 API (ADMIN)

| Method | URL | Request Body | Response | 인증 |
|--------|-----|-------------|----------|------|
| POST | `/api/concerts` | `ConcertCreateRequest` | `Concert` | O (ADMIN) |
| PUT | `/api/concerts/:id` | `ConcertUpdateRequest` | `Concert` | O (ADMIN) |
| DELETE | `/api/concerts/:id` | - | - (`204`) | O (ADMIN) |

```json
// POST /api/concerts
{
  "title": "아이유 콘서트 - 여름 스페셜",
  "artist": "아이유",
  "venue": "KSPO DOME",
  "concertDate": "2026-08-01T19:00:00",
  "price": 150000,
  "imageUrl": "https://example.com/poster.jpg",
  "status": "AVAILABLE",
  "seatPlans": [
    { "section": "A", "grade": "VIP", "price": 150000, "seatCount": 120, "seatsPerRow": 12 },
    { "section": "B", "grade": "R", "price": 120000, "seatCount": 200, "seatsPerRow": 20 }
  ]
}
```

#### `seatPlans` 규칙
- 관리자 HTTP 등록은 `NORMAL` 공연을 만들고 `@FutureOrPresent` 검증을 적용한다. P5 방 생성은 내부에서 `REAL`로 공연 생성 로직을 호출하고 이 HTTP 검증을 거치지 않는다.
- 프론트는 섹션 단위 입력만 수행한다. (`section`, `grade`, `price`, `seatCount`, `seatsPerRow`)
- 백엔드는 `seatPlans`를 기반으로 좌석을 자동 생성한다.
- `totalSeats`, `availableSeats`는 요청으로 받지 않고 백엔드에서 계산한다.
- `SOLD_OUT`은 관리자가 등록/수정 요청으로 지정하지 않는다. 잔여 좌석이 0이 될 때 백엔드가 자동 설정하고, 취소로 좌석이 복구되면 `AVAILABLE`로 되돌린다.
- `row`는 숫자 문자열 기준으로 생성한다. (`"1"`, `"2"`, `"3"` ...)
- 각 row의 seat number는 `1..seatsPerRow`로 자동 부여된다.

---

## 예매 API

| Method | URL | Request Body | Response | 인증 | Phase |
|--------|-----|-------------|----------|------|-------|
| POST | `/api/bookings` | `BookingRequest` | `Booking` | O | 1~ |
| GET | `/api/bookings/me` | - | `Booking[]` | O | 1~ |
| DELETE | `/api/bookings/:id` | - | - | O | 1~ |

```json
// POST /api/bookings
{
  "concertId": 1,
  "seatId": 42
}
// Response
{
  "id": 100,
  "concert": { ... },
  "seat": { ... },
  "status": "CONFIRMED",
  "bookedAt": "2026-05-19T10:00:00Z",
  "totalPrice": 150000
}
```

> Phase 4부터 트래픽 초과 시 `429` 반환 → 대기열 진입 필요

P5의 REAL 예매에는 항상 대기열 토큰이 필요하다. [실전 예매 및 취소 계약](#실전-공연의-공통-api-사용)을 따른다.

---

## 대기열 API (Phase 4)

| Method | URL | Request Body | Response | 인증 | 비고 |
|--------|-----|-------------|----------|------|------|
| POST | `/api/queue/enter` | `{ "concertId": number, "clientId": string }` | `QueueEnterResponse` | O | 신규 `201`, 기존 세션 재사용 `200` |
| GET | `/api/queue/status/:uuid` | - | `QueueStatus` (SSE) | O | EventSource는 이 경로에서만 `?token={JWT}` 허용 |
| GET | `/api/queue/status/:uuid/snapshot` | - | `QueueStatus` (JSON) | O | Bearer header 필요, query JWT만 전달하면 `401` |
| GET | `/api/queue/token/:uuid` | `X-Queue-Client-Id` header | `QueueToken` | O | READY owner 탭만 발급 가능 |
| POST | `/api/queue/exit` | `{ "uuid": string }` | - | O | 세션 반납 |
| POST | `/api/queue/replace` | `{ "uuid": string, "concertId": number, "clientId": string }` | `QueueEnterResponse` | O | 기존 권한을 취소하고 새 WAITING 세션 생성 |
| POST | `/api/queue/takeover` | `{ "uuid": string, "clientId": string }` | `QueueEnterResponse` | O | 명시적으로 owner 탭 이전, 기존 token 무효화 |

### 동일 계정의 다중 탭 정책

- 동일 사용자·동일 콘서트에 대해 Queue session은 하나만 허용한다.
- 중복 `enter`는 새 UUID를 만들지 않고 기존 세션 식별자·상태·owner 여부를 반환한다. `WAITING`은 여러 탭에서 조회할 수 있지만, `READY` 상태의 token 발급과 예매는 owner 탭 하나만 수행한다.
- `POST /api/queue/enter`: 기존 세션 재조회와 퇴장이 계속 경합하면 제한된 재시도 후 `503`과 `Retry-After: 1`을 반환한다. 동일 계정·콘서트·clientId로 재시도한다. 상세 정책은 [대기열 계약](services/queue.md)을 따른다.
- `clientId`는 탭 구분용 식별자이며, 서버 session HASH의 `ownerClientId`와 대조한다. JWT 사용자 검증을 대체하는 보안 credential은 아니다.
- 기존 admission을 포기하고 새 대기열을 시작할 때는 `replace`를 사용한다. 기존 token·active slot·세션·중복 index 정리와 새 WAITING 생성이 하나의 서비스 연산으로 처리된다.

```json
// POST /api/queue/enter → Response
{
  "uuid": "550e8400-e29b-41d4-a716-446655440000",
  "position": 342,
  "totalWaiting": 1200,
  "estimatedWaitSeconds": 68,
  "status": "WAITING",
  "reused": false,
  "owner": true,
  "ownerClientId": "tab-client-id"
}

// 기존 READY 세션 재사용 시 position/totalWaiting/estimatedWaitSeconds는 null
// owner=false인 탭은 GET /api/queue/token 요청이 403으로 거절된다.

// SSE: GET /api/queue/status/:uuid
// Content-Type: text/event-stream
// data: { "uuid": "...", "position": 150, "totalWaiting": 1000, "estimatedWaitSeconds": 30, "status": "WAITING" }
// data: { "uuid": "...", "position": 1, "status": "READY" }

// GET /api/queue/token/:uuid → Response
{
  "token": "abc123xyz",
  "concertId": 1,
  "expiresAt": "2026-05-19T10:05:00Z"
}
```

`QueueToken.expiresAt`은 UTC ISO 8601 문자열이다. 발급 시각에서 토큰 TTL을 더한 시각과 READY 전환 시각에서 READY 세션 TTL을 더한 시각 중 이른 값을 반환한다. READY 전환 시각을 기록하지 않은 기존 세션에는 토큰 TTL을 사용한다. [UIR-REAL-12](services/real.md#실전-예매-가능-시간과-만료-안내-uir-real-12)

---

## 외부 공연 API (AGG — 브랜치 구현 중)

[외부 공연 수집 명세](CONCERT_AGGREGATOR_SPEC.md)의 AGG-13이 기준이다. 외부 공연은 예매할 수 없으며 `/api/concerts`와 별개다.
같은 HTTP 계약을 사용하는 별도 빌드는 [외부 콘서트 조회 후보](GCP_CONCERT_CATALOG_SPEC.md)를 따른다.

| Method | Path | 인증 | 설명 |
|--------|------|------|------|
| GET | `/api/external-concerts?source={SOURCE}&page=0&size=20&startFrom=&startTo=` | 불필요 | 수집한 외부 공연 목록. `source` 생략 시 전체. 선택 `startFrom`·`startTo`(ISO 날짜, 양끝 포함)는 시작일 범위로 거르고, 형식 오류나 `startFrom > startTo`는 400 ([UIR-HOME-06](UI_RESTRUCTURE_PLAN.md#p2-홈과-접근-프론트-구현-완료)) |

- `source`: `NOL_TICKET`, `INTERPARK`, `MELON_TICKET`, `YES24`. `INTERNAL`이나 알 수 없는 값은 400.
- `page` ≥ 0, `size` 1~50 (기본 20). 범위 밖이거나 숫자가 아니면 400. 숫자 형식 오류의 400은 전역 처리라 다른 API에도 적용된다. 정렬은 `startDate` 오름차순, 같으면 `id` 오름차순.
- 응답 `data`는 기존 `content`, `totalElements`, `totalPages`, `page`, `size`를 유지하고 `lastSeenBySource`를 추가한다(UIR-MK-28).
- `lastSeenBySource`는 요청 출처, 날짜 범위, 페이지와 관계없이 모든 외부 출처의 저장 행 전체에서 구한 최신 `last_seen_at`을 담는다. 시각은 `lastSeenAt`과 같은 ISO LocalDateTime이며 저장 행이 없는 출처의 값은 `null`이다. 목록이 비어도 같은 기준을 적용한다.

```json
{
  "content": [],
  "totalElements": 0,
  "totalPages": 0,
  "page": 0,
  "size": 20,
  "lastSeenBySource": {
    "NOL_TICKET": null,
    "INTERPARK": null,
    "MELON_TICKET": null,
    "YES24": "2026-11-24T12:00:00"
  }
}
```

`content` 항목 예시

```json
{ "id": 1, "source": "YES24", "externalId": "61224", "title": "...", "venue": "...",
  "startDate": "2026-12-25", "endDate": "2026-12-26",
  "posterUrl": "https://...", "detailUrl": "https://ticket.yes24.com/Perf/61224",
  "lastSeenAt": "2026-11-24T12:00:00" }
```

---

## 콘텐츠 확장 API (계획 — 미구현)

> 수락 기준과 테스트는 [콘텐츠 명세](CONTENT_SPEC.md)를 따른다. 티켓팅 연습 게임의 기록 API는 아래 표와 별도이며 [practice 계약](services/practice.md#백엔드-계약-게임-전용)을 따른다. 인증 `POST /api/practice/results`(201), 인증 `GET /api/practice/records/me`, 공개 `GET /api/practice/ranking`(200, 선택 인증 시 `me`, `period=WEEK_KST` 추가 — UIR-MK-21·24, `Cache-Control: no-store`·`Vary: Authorization`)과 프론트 연동을 구현했다(프론트는 mock 검증, 실제 통합·배포는 미실행).

| Method | URL | Query/Body | Response | 인증 | ID |
|--------|-----|-----------|----------|------|----|
| GET | `/api/concerts` | 기존 + `genre` | `PageResponse<Concert>` | X | GENRE-02 |
| GET | `/api/concerts/upcoming` | `page`, `size` | `{ serverTime, content: Concert[] }` | X | OPEN-02 |
| GET | `/api/concerts/ranking` | `period=DAILY\|WEEKLY`, `limit` (1~50, 기본 10) | `{ period, generatedAt, items: RankingItem[] }` | X | RANK-01 |
| PUT | `/api/wishlists/:concertId` | - | `204` (멱등) | O | WISH-01 |
| DELETE | `/api/wishlists/:concertId` | - | `204` (없어도 204) | O | WISH-01 |
| GET | `/api/wishlists/me` | `page`, `size` | `PageResponse<Concert>` | O | WISH-03 |

- `Concert` 응답에 `genre`, `ticketOpenAt`(nullable ISO 8601)을 추가한다. 타입은 [공연](services/concert.md)을 따른다.
- 오픈 전에 `GET /api/concerts/:id/availability`, 대기열 진입, `POST /api/bookings`를 호출하면
  `409`와 `code: "TICKET_NOT_OPEN"`을 반환한다 (OPEN-03).

## 티켓팅 연습 API (UIR 계획)

> 수락 기준은 [화면 구조 개편 계획](UI_RESTRUCTURE_PLAN.md#8-요구사항과-수락-기준)을 따른다.
> 2026-12-06 계획의 `POST /api/queue/click`, `GET /api/queue/click-rank`, `GET /api/concerts/recommendations`는 2026-12-11 개정으로 대체·보류했다([대체된 요구사항](UI_RESTRUCTURE_PLAN.md#11-대체된-요구사항-2026-12-11)).

| Method | URL | Response | 인증 | ID |
| --- | --- | --- | --- | --- |
| GET | `/api/time` | `{ serverEpochMs: number }` | X | UIR-CLOCK-01 |

`serverEpochMs`는 공용 `serverClock`에서 읽는다. 빠른 클릭의 `totalMs` 범위는 0~120,000ms이며 양 끝값을 포함한다.

오픈 전 클릭(`EARLY`)은 [브라우저의 최근 기록](services/practice.md#백엔드-계약-게임-전용)에만 저장하고 서버에 제출하지 않는다. 이 판은 대기 중인 최고 기록의 재전송도 시작하지 않는다. `GET /api/practice/ranking?mode=quick-click`은 400을 반환한다.

P7의 `POST /api/practice/results` 응답 확장은 [포인트 API](#포인트-api-p7)를 따른다.

## 실전 개인 모드 API (P5)

> 템플릿 값과 화면은 [실전 개인 모드 서비스](services/real.md)를 따른다.

`/api/real/**`는 Bearer 로그인이 필요하다. 인증 실패는 `401`이다. 방과 결과는 소유자만 읽는다. 다른 사용자의 방과 없는 방은 같은 `404`를 반환한다.

| Method | URL | JSON 요청 | 상태와 `data` |
| --- | --- | --- | --- |
| GET | `/api/real/templates` | 없음 | `200 RealTemplates` |
| POST | `/api/real/rooms` | `RealRoomCreateRequest` | `201 RealRoom` |
| GET | `/api/real/rooms/active` | 없음 | 자신의 `WAITING` 또는 `OPEN` 방은 `200 RealRoom`, 없으면 본문 없이 `204` |
| GET | `/api/real/rooms/{roomId}` | 없음 | `200 RealRoom` |
| GET | `/api/real/rooms/{roomId}/result` | 없음 | `200 RealResult` |

본문이 있는 성공 응답은 `{ "success": true, "data": ..., "message": null }` 형식이다. 아래 타입은 JSON 필드 이름과 자료형이다. `number` 필드는 정수다. 선택 필드는 `waitMinutes` 하나다. nullable 필드는 값이 없을 때 JSON `null`을 보낸다.

```typescript
type RealFlow = 'nol' | 'melon' | 'yes24';
type RealZone = 'VIP' | 'A' | 'B' | 'C' | 'D' | 'E' | 'F';
type RealGrade = 'VIP' | 'R' | 'S';

type RealRound = { round: 1 | 2 | 3; startsAt: string };
type RealTemplate = {
  templateId: string;
  artist: string;
  title: string;
  venue: string;
  flow: RealFlow;
  imageUrl: null;
  rounds: RealRound[];
  exclusiveSale: boolean;            // UIR-MK-26 단독판매 여부
  intermissionMinutes: number | null; // UIR-MK-26 인터미션 분, 없으면 null
};

type RealTemplates = {
  templates: RealTemplate[];
  seatOptions: { seatCount: number; available: boolean }[];
  botOptions: (1000 | 3000)[];
  waitOptions: (1 | 3 | 5)[];
  defaultWaitMinutes: 5;
};

type RealRoomCreateRequest = {
  templateId: string;
  seatCount: number;
  botCount: 1000 | 3000;
  waitMinutes?: 1 | 3 | 5;
};

type RealRoom = {
  roomId: number;
  concertId: number | null;
  status: 'WAITING' | 'OPEN' | 'CLOSED';
  openAt: string;
  expiresAt: string;
  briefing: RealTemplate & {
    targetRound: 1 | 2 | 3;
    targetZone: RealZone;
    fallbackZone: RealZone;
    seats: number;
    competitors: number;
  };
};

type RealResult = {
  outcome: 'SUCCESS' | 'SOLD_OUT' | 'NOT_FINISHED';
  clickMs: number | null;
  queuePosition: number | null;
  queueTotal: number | null;
  estimatedQueueWaitSeconds: number | null;
  realCount: 1;
  botCount: number;
  seat: { grade: RealGrade; section: RealZone; row: string; number: number } | null;
  totalMs: number | null;
};
```

- 보관 정리한 개인 방과 공용 회차 상세의 `concertId`는 `null`이다. `WAITING`, `OPEN` 상태에는 항상 공연 ID가 있다. 방 ID로 결과를 조회할 수 있으며 공용 회차 랭킹과 내 도전도 각각의 조회 조건에 따라 유지된다. 정리된 방의 대기열 화면은 결과 보기 링크를 제공한다.
- `startsAt`는 회차의 KST 오프셋을 포함한 ISO 8601 문자열이다. `openAt`, `expiresAt`은 UTC ISO 8601 문자열이다. `targetRound`는 `rounds[].round` 값이다. 모든 템플릿의 관람 시간은 150분, 관람 등급은 8세 이상으로 고정한다. 화면은 제목으로 CSS 포스터를 생성하며 `imageUrl`은 항상 `null`이다.
- `seatOptions`는 잠긴 값까지 오름차순으로 반환한다. `available`은 서버 설정의 상한을 반영한다. `botOptions`와 `waitOptions`도 오름차순이다. `waitMinutes` 생략 시 5분을 쓴다.
- 결과는 소유자의 첫 성공 예매가 있으면 `SUCCESS`, 확보한 좌석이 없고 전체 잔여석이 0이면 `SOLD_OUT`, 그 외에는 `NOT_FINISHED`다. 클릭 전에는 `clickMs`, `queuePosition`, `queueTotal`이 모두 `null`이다. 클릭 뒤 `queuePosition`은 최초 진입 직후의 1부터 시작하는 실제 대기열 순번이다. `queueTotal`은 결과에 표시하는 전체 경쟁 인원(`realCount + botCount`)이다. SSE의 `totalWaiting`은 현재 대기 인원이다. `seat`와 `totalMs`에는 첫 성공 예매의 좌석과 `booked_at − open_at`의 ms를 사용한다. 성공 전에는 두 값이 `null`이다.
- 개인·공용 결과의 `estimatedQueueWaitSeconds`는 최초 대기열 입장 시 서버가 계산한 입장 속도 기준 예상 대기 시간(초)이다. 예매 성공 여부와 관계없이 보존한다. 입장 전이나 기존 기록에 추정치가 없으면 `null`이다. [UIR-REAL-13](services/real.md#실전-결과의-최초-대기-인원과-예상-대기-시간-uir-real-13)

| 조건 | HTTP | `code` |
| --- | --- | --- |
| 없는 템플릿, 목록 밖 숫자, 잘못된 타입 또는 필수 입력 누락 | 400 | 공통 유효성 오류 |
| 목록에 있으나 상한 초과인 좌석 수 | 400 | `REAL_SEATS_LOCKED` |
| 기존 `WAITING` 또는 `OPEN` 방 | 409 | `REAL_ROOM_ACTIVE` |
| 실전 공연의 오픈 시각 전 `POST /api/queue/enter` 또는 `POST /api/queue/replace` | 409 | `TICKET_NOT_OPEN` |
| 종료되거나 만료된 실전 방의 대기열 진입, 교체 또는 예매 | 410 | `REAL_ROOM_CLOSED` |
| 실전 예매 취소 | 409 | `REAL_BOOKING_FINAL` |

위 표에서 이름을 정한 오류는 문자열 `code`를 최상위에 추가한다. 예를 들어 잠긴 좌석은 `{ "success": false, "data": null, "message": "선택한 좌석 수는 아직 열리지 않았습니다", "code": "REAL_SEATS_LOCKED" }`를 반환한다. 클라이언트는 분기에 `code`를 사용한다.

### 실전 공연의 공통 API 사용

- 방 소유자는 `POST /api/queue/enter`와 `POST /api/queue/replace`의 `concertId`에 방의 공연 ID를 보낸다. 다른 사용자에게는 `404`다. 오픈 전 또는 종료 후에는 대기열이나 결과를 변경하지 않는다. 첫 성공 `enter`만 클릭 기록을 남긴다. 요청, 응답, SSE와 토큰 형식은 [대기열 API](#대기열-api-phase-4)를 따르며 예상 대기 시간은 해당 공연의 입장 속도로 계산한다.
- `GET /api/concerts/{concertId}`와 `GET /api/concerts/{concertId}/seats`는 인증된 방 소유자에게만 기존 `Concert`와 `Seat[]` 형식으로 응답한다. 비로그인과 다른 사용자는 `404`를 받는다. 좌석 필드는 `id`와 `concertId`(정수), `section`과 `row`(문자열), `number`(정수), `grade`(등급), `price`(원 단위 정수), `status`(`AVAILABLE | RESERVED | SOLD | HOLD`)다. 목표 회차 외에는 좌석 조회를 호출하지 않는다.
- READY인 소유 탭에서 기존 토큰 API의 `token`을 받아 `X-Queue-Token`으로 보낸다. `POST /api/bookings`의 `{ concertId, seatId }` 요청과 `201 Booking` 응답 형식은 유지한다. REAL은 대기열 여유와 관계없이 대기열 토큰과 방 소유권을 검사하고 종료되거나 만료된 방에는 `410 REAL_ROOM_CLOSED`를 반환한다.
- `DELETE /api/bookings/{id}`로 실전 예매를 취소하면 `409 REAL_BOOKING_FINAL`을 반환한다. 좌석, 예매 상태와 결과는 그대로 유지한다.
- 봇은 HTTP 대신 내부 서비스로 대기열에 들어가고 예매한다. 봇용 예매 메서드는 기존 좌석 선점과 확정 경로를 한 번 실행한다.

---

## 실전 공용 모드 API (P6)

> [회차 생성과 활성화 조건](services/real.md#공용-모드-p6)을 따른다.

`real.public.enabled`는 값이 정확히 `true`일 때만 활성화된다. 공용 기능이 꺼져 있으면 아래 공용 경로와 공용 회차에 대한 기존 실전 경로는 `404`를 반환한다. 기능이 켜져 있으면 `/api/real/**`는 Bearer 로그인이 필요하며 인증 실패는 `401`이다. 없는 회차와 개인 방 ID를 공용 경로에 보내면 `404`다.

| Method | URL | JSON 요청 | 상태와 `data` |
| --- | --- | --- | --- |
| GET | `/api/real/rounds/next` | 없음 | `200 RealPublicRound`, 안내할 회차가 없으면 본문 없이 `204` |
| POST | `/api/real/rounds/{roundId}/join` | 없음 | `200 RealPublicRound`, `joined: true`. 오픈 전 중복 등록도 같은 형식 |
| GET | `/api/real/rounds/{roundId}/ranking?limit=5` | 없음 | `200 RealRoundRanking` |
| GET | `/api/real/rooms/{roundId}` | 없음 | `200 RealPublicDetail`, 공용 참가자만 조회 |
| GET | `/api/real/rooms/{roundId}/result` | 없음 | `200 RealPublicResult`, 공용 참가자만 자신의 결과 조회 |

본문이 있는 성공 응답은 `{ "success": true, "data": ..., "message": null }`이다. 다음 타입은 프런트 mock에 쓰는 JSON 필드 계약이며 `number`는 정수다. 공용 `roundId`는 `real_rooms.id`이며 기존 상세, 대기열, 예매, 결과 화면에 전달하는 `roomId`와 같다.

```typescript
type RealPublicBriefing = RealRoom['briefing'] & { seats: 500 };

type RealPublicRound = {
  roundId: number;
  status: 'WAITING' | 'OPEN';
  openAt: string;
  briefing: RealPublicBriefing;
  joinedCount: number;
  joined: boolean;
};

type RealPublicDetail = Omit<RealRoom, 'briefing'> & {
  mode: 'PUBLIC';
  briefing: RealPublicBriefing;
};

type RealPublicResult = Omit<RealResult, 'realCount'> & {
  mode: 'PUBLIC';
  realCount: number;
};

type RealRoundRank = { rank: number; clickMs: number; totalMs: number };

type RealRoundRanking = {
  securedCount: number;
  realCount: number;
  items: (RealRoundRank & { nickname: string })[];
  me: RealRoundRank | null;
};
```

- `next`는 서버 시각 기준으로 종료 및 만료를 제외한다. `WAITING` 중 `openAt`이 가장 이른 회차를 반환하고, 없으면 `OPEN` 중 `openAt`이 가장 이른 회차를 반환한다. `openAt`과 상세의 `expiresAt`은 UTC ISO 8601 문자열이다. `joinedCount`는 참여 등록 행을 센 값이며 `joined`는 요청자의 참여 행 존재 여부다. `briefing.competitors`는 오픈 전 목표치 10000, 오픈 후 확정 `realCount + botCount`다.
- 공용 결과의 `realCount`는 오픈 전 현재 등록 인원, 오픈 후 확정 등록 인원이다. `botCount`는 오픈 전 0, 오픈 후 확정 봇 수다. 클릭 전 `clickMs`, `queuePosition`, `queueTotal`은 `null`이다. 첫 성공 클릭의 `queueTotal`은 확정 실제 인원과 봇 수의 합이다. P5의 결과 상태와 좌석, 시간 형식을 재사용한다.
- 랭킹은 결과 조회 시점까지 확정된 최초 좌석을 기준으로 집계한다. `securedCount`는 좌석을 확보한 실제 참가자 수, `realCount`는 결과와 같은 등록 인원이다. 둘 다 `limit`과 무관하다. `items`에는 봇과 미확보 참가자를 제외하고 `totalMs`, `clickMs` 오름차순으로 매긴 1부터의 순위를 반환한다. 두 시간이 같으면 사용자 ID 오름차순으로 순서를 고정한다. `nickname`은 사용자 표시 이름이다. `me`는 상위 목록 밖이어도 순위가 있으면 반환하며 순위가 없으면 `null`이다. 빈 랭킹의 `items`는 `[]`다. `limit`은 양의 정수이고 기본값은 5이며 잘못된 값은 `400`이다.
- 기존 공연 상세, 좌석, 대기열 및 예매 API는 공용 회차 상세의 `concertId`를 사용한다. 공용 공연의 접근 권한은 참가 여부로 판단하며 REAL 공연은 일반 목록과 검색에서 제외한다. 참가는 대기열 세션을 생성하지 않는다. 대기열 진입과 교체는 오픈 이후에 가능하고 예매에는 기존 대기열 토큰이 필요하다.

| 조건 | HTTP | `code` |
| --- | --- | --- |
| 공용 기능 비활성, 회차 없음 또는 참가자 전용 API에 미참가 사용자가 요청 | 404 | 생략 |
| 열린 회차에 참여 등록 요청 | 409 | `REAL_ROUND_JOIN_CLOSED` |
| 참가자의 오픈 전 대기열 진입 또는 교체 | 409 | `TICKET_NOT_OPEN` |
| 종료되거나 만료된 회차에 참여 등록, 참가자의 대기열 진입, 교체 또는 예매 | 410 | `REAL_ROOM_CLOSED` |

오류 응답은 기존 `ApiResponse` 형식으로 `success: false`, `data: null`, 문자열 `message`와 표에 지정된 경우에만 `code`를 포함한다. 오픈 전과 종료 후 거절된 대기열 요청은 대기열과 참가 기록을 변경하지 않는다.

---

## 포인트 API (P7)

지급 규칙은 [포인트 서비스](services/points.md)를 따른다. 아래 JSON은 HTTP 응답 본문 그대로이며 T7b mock에 사용한다. 모든 포인트와 집계 수는 정수다.

| Method | URL | 상태와 `data` |
| --- | --- | --- |
| GET | `/api/points/me` | `200`, 잔액과 KST 오늘 집계 |
| GET | `/api/points/history?page=0&size=20` | `200`, 포인트 지급 이력 `PageResponse` |
| POST | `/api/practice/results` | `201`, game 챌린지에는 지급 상태 추가, 지급 확정 시 정수 `pointsGranted` |
| GET | `/api/practice/results?resultId=42` | game 챌린지 본인 지급 상태 `200`, 미존재 또는 다른 계정 결과 `404` |
| GET | `/api/real/rooms/{roomId}/result` | 기존 `200 RealResult` 또는 `RealPublicResult`의 `data`에 필수 정수 `pointsGranted`, 객체 `pointsBySource` 추가 |

`/api/points/**`는 Bearer 로그인이 필요하며 요청자 본인의 원장만 반환한다. 인증이 없거나 유효하지 않으면 `401`이다. 챌린지 제출의 선택 필드와 실전 결과 응답은 아래 계약을 따른다.

`GET /api/points/me`의 `balance`는 전체 잔액이다. `today.gameGranted`는 한국 시간 오늘 00시 이상 다음 날 00시 미만에 등록된 `CHALLENGE`, `REAL_PERSONAL`, `REAL_PUBLIC_SUCCESS`, `REAL_PUBLIC_JOIN`, `BET_WIN`의 지급 합계다. 펫 보상, 펫 구매, 도전 등록 차감은 제외한다. `today.challengeGranted`는 오늘 챌린지 지급 합계, `today.personalPaidRounds`는 오늘 1P 이상 지급받은 실전 개인 판 수, `today.betsPlaced`는 오늘 배수 도전 등록 건수다. 해당 행이 없으면 각 합계와 횟수는 0이다.

```json
{
  "success": true,
  "data": {
    "balance": 1240,
    "today": {
      "challengeGranted": 300,
      "gameGranted": 630,
      "challengeCap": 300,
      "personalPaidRounds": 2,
      "personalCap": 5,
      "betsPlaced": 0,
      "betCap": 5
    }
  },
  "message": null
}
```

이력은 `created_at DESC, id DESC` 순이다. `page`는 0부터 시작하며 기본값은 0이다. `size`는 1~50이며 기본값은 20이다. 정수가 아니거나 범위 밖이면 `400`이다. 빈 페이지의 `content`는 `[]`다. `createdAt`은 UTC ISO 8601 문자열이며 `sourceType`은 `CHALLENGE`, `REAL_PERSONAL`, `REAL_PUBLIC_SUCCESS`, `REAL_PUBLIC_JOIN`, `BET_STAKE`, `BET_WIN`, `PET_IDLE`, `PET_SPEND` 중 하나다. `BET_STAKE`, `PET_SPEND`의 `amount`는 음수다.

```json
{
  "success": true,
  "data": {
    "content": [
      { "amount": 10, "sourceType": "CHALLENGE", "createdAt": "2026-12-12T03:00:00Z" }
    ],
    "totalElements": 1,
    "totalPages": 1,
    "page": 0,
    "size": 20
  },
  "message": null
}
```

`POST /api/practice/results`는 선택 UUID 문자열 `submissionId`를 받는다. 챌린지 등록을 재시도할 때 같은 사용자와 ID로 이미 확정된 지급이 있으면 최초 지급 금액을 반환한다. 프론트는 대기 중인 등록별 UUID를 브라우저에 저장해 새로고침 후에도 재사용하고 제출이 성공하면 지운다. [포인트 지급 계약](services/points.md)을 따른다.

챌린지 제출 성공 응답 예시는 부분 지급 10P다. 제출 결과의 지급이 없거나 챌린지 외 모드면 `pointsGranted`는 0이다. game 챌린지의 지급 상태가 `PENDING`이면 금액은 응답에서 생략한다. 프론트는 지급 확정 후 `GET /api/points/me`에서 오늘 누적액을 읽는다.

```json
{
  "success": true,
  "data": { "id": 42, "bestUpdated": false, "pointsGranted": 10 },
  "message": null
}
```

기존 game의 지급 API는 TLS와 `X-Practice-Service` 브리지 인증이 필요한 core의 `POST /internal/points/challenge`다. 새로운 game 작업자는 [신규 정산 API](GAME_CORE_TRANSACTION_PLAN.md#구현-계약)를 호출한다. 기존 API에서 요청은 `{ userId, resultId, reachedRound, submissionId? }`이며 `userId`, `resultId`는 양의 정수, `reachedRound`는 1~10000 정수, `submissionId`는 선택 UUID 문자열이다. 성공 시 `200`과 래퍼 없는 `{ "pointsGranted": 10 }`을 반환한다. 활성 브리지의 인증 실패는 `403`, 잘못된 요청은 `400`이다. 출처 키와 재시도는 [포인트 서비스](services/points.md#트랜잭션과-응답)를 따른다.

실전 결과의 `pointsBySource`는 해당 방과 참가자의 개인 성공, 공용 성공, 공용 참여 지급액을 각각 정수로 담는다. 세 키를 항상 반환하며 지급 기록이 없는 항목은 0이다. `pointsGranted`는 이 세 값의 합이다. 배수 도전 차감과 지급은 별도 도전 조회에서 확인한다. 두 모드 모두 원장에 지급이 없으면 0이다. 기존처럼 개인 응답에는 `mode`를 생략한다.

```json
{
  "success": true,
  "data": {
    "outcome": "SUCCESS",
    "clickMs": 120,
    "queuePosition": 1,
    "queueTotal": 1001,
    "realCount": 1,
    "botCount": 1000,
    "seat": { "grade": "VIP", "section": "VIP", "row": "1", "number": 4 },
    "totalMs": 12500,
    "pointsGranted": 174,
    "pointsBySource": { "REAL_PERSONAL": 174, "REAL_PUBLIC_SUCCESS": 0, "REAL_PUBLIC_JOIN": 0 }
  },
  "message": null
}
```

아래 공용 결과 예시는 성공 200P와 종료 참여 10P를 포함한다. 공용 종료 후에는 확보 좌석이 없어도 등록 참가자에게 지급한 10P가 포함된다.

```json
{
  "success": true,
  "data": {
    "mode": "PUBLIC",
    "outcome": "SUCCESS",
    "clickMs": 120,
    "queuePosition": 500,
    "queueTotal": 10000,
    "realCount": 24,
    "botCount": 9976,
    "seat": { "grade": "VIP", "section": "VIP", "row": "1", "number": 4 },
    "totalMs": 12500,
    "pointsGranted": 210,
    "pointsBySource": { "REAL_PERSONAL": 0, "REAL_PUBLIC_SUCCESS": 200, "REAL_PUBLIC_JOIN": 10 }
  },
  "message": null
}
```

---

## 배수 도전 API (P8)

등록 조건, 정산, 활성화 절차는 [배수 도전 서비스](services/points.md#배수-도전-p8)를 따른다. `real.bet.enabled`는 기본 `false`이며 값이 정확히 `true`일 때만 활성화된다. 꺼져 있으면 아래 세 경로는 `404`다. 배포 환경에서 활성화하려면 [계획 10장의 법적 검토](UI_RESTRUCTURE_PLAN.md#10-남은-확인-사항)를 완료한 뒤 사용자의 명시적 승인을 받아야 한다.

| Method | URL | JSON 요청 | 상태와 `data` |
| --- | --- | --- | --- |
| POST | `/api/real/rooms/{roomId}/bet` | `{"target":"TOP30","stake":100}` | `201 RealBet` |
| GET | `/api/real/rooms/{roomId}/bet` | 없음 | `200 RealBet`, 내 도전이 없으면 본문 없이 `204` |
| GET | `/api/points/bets/monthly?limit=5` | 없음 | `200 MonthlyBetRanking` |

활성 상태에서는 Bearer 로그인이 필요하다. 방 경로는 REAL 개인 방 소유자 또는 등록된 공용 회차 참가자만 접근한다. `roomId`는 `real_rooms.id`이며 공용에서는 `roundId`와 같다. 내 도전은 오픈 및 종료 후에도 조회한다. BOT 계정은 등록 또는 집계 대상에서 제외한다.

| 조건 | HTTP | `code` |
| --- | --- | --- |
| 비활성 플래그, 없는 방 또는 접근 권한이 없는 방 | 404 | 생략 |
| 활성 상태에서 로그인 없음 또는 인증 실패 | 401 | 공통 인증 오류 |
| 잘못된 목표, 정수가 아닌 금액 또는 `10..min(500, floor(balance × 0.2))` 범위 밖 | 400 | `REAL_BET_INVALID` |
| 개인 방 난이도 조건 미충족 | 400 | `REAL_BET_DIFFICULTY_LOCKED` |
| 오픈 시각과 같거나 지났거나 방이 닫힘 | 409 | `REAL_BET_CLOSED` |
| 한 방에 내 도전이 이미 있음 | 409 | `REAL_BET_DUPLICATE` |
| KST 당일 등록 5회 소진 | 429 | `REAL_BET_DAILY_LIMIT` |
| 월간 랭킹의 `limit`이 1~50 정수가 아님 | 400 | 생략 |

본문이 있는 성공 응답은 `{"success":true,"data":...,"message":null}`이다. 오류는 `success: false`, `data: null`, 문자열 `message`와 표에 지정된 경우 문자열 `code`를 사용한다. T8b는 상태 코드와 아래 JSON 필드를 그대로 모킹한다.

등록 직후의 POST 및 내 도전 GET 응답 예시다.

```json
{
  "success": true,
  "data": {
    "id": 42,
    "roomId": 17,
    "target": "TOP30",
    "stake": 100,
    "multiplier": 2,
    "status": "PLACED",
    "createdAt": "2026-12-12T03:00:00Z",
    "settledAt": null
  },
  "message": null
}
```

`target`은 `SEAT`, `TOP30`, `TOP10` 중 하나이며 `multiplier`는 각각 JSON 숫자 `1.5`, `2`, `3`이다. `id`, `roomId`, `stake`는 정수다. `status`는 `PLACED`, `WON`, `LOST` 중 하나다. 시각은 UTC ISO 8601 문자열이고 `settledAt`은 `PLACED`일 때만 `null`이다. 정산 화면은 이 응답을 사용한다. 기존 결과의 `pointsGranted`는 P7 지급만 반환한다. 도전 차감과 지급은 기존 이력 API에서 각각 음수 `BET_STAKE`, 양수 `BET_WIN`으로 노출한다.

상세 mock은 기존 방 조회의 `status`, `openAt`, `mode`(개인이면 생략), `briefing.seats`, `briefing.competitors`와 [기존 포인트 요약 JSON](#포인트-api-p7)의 `data.balance`를 사용한다. 개인은 `briefing.competitors - 1`로 봇 수를 계산한다. 내 도전 GET의 `204`는 활성화되어 있으나 내 도전이 없는 상태이고, 접근 가능한 방의 `404`에서는 P8 UI를 숨긴다. 등록이 성공하면 `201`로 받은 도전을 표시하고 잔액을 다시 조회한다. 일일 한도 소진 안내는 다음 오류 응답을 사용한다.

```json
{
  "success": false,
  "data": null,
  "message": "오늘 배수 도전 한도를 모두 사용했습니다.",
  "code": "REAL_BET_DAILY_LIMIT"
}
```

월간 랭킹의 `limit=1` 응답 예시다. `month`는 현재 KST 월의 `YYYY-MM` 문자열이다. `items`와 `me`는 같은 필드를 사용한다. `rank`는 전체 순위(1부터), `wins`와 `wonPoints`는 월간 승리 횟수와 `BET_WIN` 지급액 합계이며 모두 정수다. `nickname`은 사용자 표시 이름이다. `limit`의 기본값은 5이며 `items`에만 적용한다. 순위가 없으면 `me: null`, 집계 대상이 없으면 `items: []`를 반환한다. 월간 합계는 매월 1일 00:00 KST에 새로 집계한다.

```json
{
  "success": true,
  "data": {
    "month": "2026-12",
    "items": [
      { "rank": 1, "nickname": "연습자", "wins": 4, "wonPoints": 1200 }
    ],
    "me": { "rank": 6, "nickname": "나", "wins": 2, "wonPoints": 400 }
  },
  "message": null
}
```

---

## 문의 API (계획 — backend 미구현)

프런트 타입·API 호출 코드는 있으나 backend Controller/Service는 없다. 현재 호출 가능한 API로 간주하지 않는다.
문의 화면은 feature flag로 제어한다. [미구현 목록](PENDING_FEATURES.md) 참조.

| Method | URL | Request Body | Response | 인증 |
|--------|-----|-------------|----------|------|
| POST | `/api/inquiries` | `CreateInquiryRequest` | `Inquiry` | O |
| GET | `/api/inquiries/me` | - | `Inquiry[]` | O |

```json
// POST /api/inquiries
{
  "title": "예매 관련 문의",
  "content": "문의 내용..."
}
```

---

## 관리자 API (계획 — 백엔드 미구현)

> 아래 관리자 큐 API는 프론트엔드 타입/화면 계획에만 존재하며, 현재 Phase 4 백엔드에는 구현되지 않았다. 구현하거나 다음 Phase로 명시적으로 이관하기 전에는 호출 가능한 API로 간주하지 않는다.

| Method | URL | Request Body | Response | 인증 |
|--------|-----|-------------|----------|------|
| GET | `/api/admin/queue/stats` | - | `QueueStats` | O (ADMIN) |
| PUT | `/api/admin/queue/config` | `QueueConfigUpdateRequest` | `QueueStats` | O (ADMIN) |
| DELETE | `/api/admin/queue/flush` | - | - | O (ADMIN) |

```json
// GET /api/admin/queue/stats → Response
{
  "serviceId": "concert-1",
  "waitingCount": 342,
  "activeSessionCount": 50,
  "admitRatePerSecond": 5,
  "maxConcurrent": 50,
  "tokenTtlSeconds": 300
}

// PUT /api/admin/queue/config
{
  "maxConcurrent": 100,
  "admitRatePerSecond": 10,
  "tokenTtlSeconds": 180
}
```

---

## 예매 전체 플로우

```
공연 상세의 예매 클릭 → GET /api/concerts/:id/availability
    ├─ 200·queueRequired=false → 같은 탭에서 날짜 선택
    └─ 429 → 같은 탭에서 대기열 화면 → POST /api/queue/enter
               ├─ WAITING → SSE로 순번·대기시간 갱신
               └─ READY → 소유 탭이 GET /api/queue/token/:uuid
                           → 같은 탭에서 날짜 선택

날짜 선택 → 좌석 선택 → 주문 확인 → 모의 결제 → POST /api/bookings
    ├─ 대기열 통과 시 X-Queue-Token 헤더 전달
    ├─ 성공 (201) → 예매 완료
    └─ 실패 → 오류 표시
```

지연·재시도와 세션 복구 동작은 [프런트엔드 예매 진입 계약](FRONTEND_SPEC.md#같은-탭에서-예매와-대기열-진입)을 따른다.

---

## Redis 구조 (Phase 4 참고)

| Key 패턴 | Type | 용도 |
|----------|------|------|
| `queue:{concertId}:waiting` | Sorted Set | 콘서트별 대기 세션 UUID (score = 증가 순번) |
| `queue:{concertId}:sequence` | String | 콘서트별 대기 순번 증가 시퀀스 |
| `queue:session:{uuid}` | Hash | 사용자·콘서트·상태·생성 시각을 담은 대기 세션 |
| `queue:{concertId}:user:{userId}:session` | String | 동일 사용자의 콘서트별 현재 세션 UUID |
| `queue:{concertId}:active` | Set | 입장 권한(READY)을 받은 세션 UUID |
| `queue:token:{token}` | String (TTL) | 입장 허가 토큰 → 세션 UUID 매핑 |

Phase7 JWT/controller timeout의 고정 서버 실패 코드는 [로그 계약](../scripts/load/PHASE7_RUNNER.md#fixed-failure-v1-구현-2026-10-12)을 따른다. 기존503·Retry-After·응답 body는 유지하며 진단 코드가 API payload에 추가되는 것은 아니다.

[Standalone practice candidate](services/standalone-practice.md)

Opt-in catalog and game routing, browser origins, and private name reply semantics follow the [integrated rehearsal contract](services/integrated-rollout.md).
