# API Specification — 콘서트 티켓팅 시스템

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

### 공통 에러 코드
| HTTP Status | 의미 |
|-------------|------|
| 400 | 잘못된 요청 (유효성 검사 실패) |
| 401 | 인증 필요 (토큰 없음/만료) |
| 403 | 권한 없음 |
| 404 | 리소스 없음 |
| 409 | 충돌 (중복 예매 등) |
| 429 | 요청 초과 → 대기열 진입 필요 (Phase 4) |
| 500 | 서버 오류 |

---

## 인증 API

| Method | URL | Request Body | Response | 비고 |
|--------|-----|-------------|----------|------|
| POST | `/api/auth/signup` | `SignupRequest` | `User` | |
| POST | `/api/auth/login` | `LoginRequest` | `LoginResponse` | JWT 발급. 동시 로그인 처리 한도 초과 시 `429` + `Retry-After` 반환 |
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
| GET | `/api/concerts/:id` | - | `Concert` | X |
| GET | `/api/concerts/:id/seats` | - | `Seat[]` | X |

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

---

## 외부 공연 API (AGG — 브랜치 구현 중)

[외부 공연 수집 명세](CONCERT_AGGREGATOR_SPEC.md)의 AGG-13이 기준이다. 외부 공연은 예매할 수 없으며 `/api/concerts`와 별개다.
같은 HTTP 계약을 사용하는 별도 빌드는 [외부 콘서트 조회 후보](GCP_CONCERT_CATALOG_SPEC.md)를 따른다.

| Method | Path | 인증 | 설명 |
|--------|------|------|------|
| GET | `/api/external-concerts?source={SOURCE}&page=0&size=20` | 불필요 | 수집한 외부 공연 목록. `source` 생략 시 전체 |

- `source`: `NOL_TICKET`, `INTERPARK`, `MELON_TICKET`, `YES24`. `INTERNAL`이나 알 수 없는 값은 400.
- `page` ≥ 0, `size` 1~50 (기본 20). 범위 밖이거나 숫자가 아니면 400. 숫자 형식 오류의 400은 전역 처리라 다른 API에도 적용된다. 정렬은 `startDate` 오름차순, 같으면 `id` 오름차순.
- 응답 `data`: `PageResponse<ExternalConcertResponse>`

```json
{ "id": 1, "source": "YES24", "externalId": "61224", "title": "...", "venue": "...",
  "startDate": "2026-12-25", "endDate": "2026-12-26",
  "posterUrl": "https://...", "detailUrl": "https://ticket.yes24.com/Perf/61224",
  "lastSeenAt": "2026-11-24T12:00:00" }
```

---

## 콘텐츠 확장 API (계획 — 미구현)

> 수락 기준과 테스트는 [콘텐츠 명세](CONTENT_SPEC.md)를 따른다. 티켓팅 연습 게임의 기록 API는 아래 표와 별도이며 [practice 계약](services/practice.md#백엔드-계약-게임-전용)을 따른다. 인증 `POST /api/practice/results`(201), 인증 `GET /api/practice/records/me`, 공개 `GET /api/practice/ranking`(200)과 프론트 연동을 구현했다(프론트는 mock 검증, 실제 통합·배포는 미실행).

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

## Virtual Room 클릭 순위·추천 API (UIR 계획)

> 계획이며 미구현이다. 수락 기준과 계산식은 [화면 구조 개편 계획](UI_RESTRUCTURE_PLAN.md#4-예매-클릭-순위-d-2-d-3)을 따른다.
> 예매 오픈 시각 `ticketOpenAt`과 `TICKET_NOT_OPEN`은 위 콘텐츠 확장 API(OPEN-01~03)를 그대로 쓴다.

| Method | URL | Query/Body | Response | 인증 | ID |
|--------|-----|-----------|----------|------|----|
| POST | `/api/queue/click` | `{ "concertId": number }` | `ClickRecordResponse` | O | UIR-30·31 |
| GET | `/api/queue/click-rank` | `concertId` | `ClickRankResponse` | O | UIR-33 |
| GET | `/api/concerts/recommendations` | `size` (1~20, 기본 4) | `RecommendedConcertsResponse` | O | UIR-50 |

- `POST /api/queue/click`: 신규 기록 `201`, 이미 기록이 있으면 첫 값을 `200`으로 반환한다. 오픈 전 `409 TICKET_NOT_OPEN`, `ticketOpenAt = null`이거나 공연이 없으면 `404`.
- `GET /api/queue/click-rank`: 기록이 없으면 `404`.
- 타입은 [대기열](services/queue.md#예매-클릭-순위-uir-계획), [공연](services/concert.md#추천-타입-uir-계획)을 따른다.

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
| `queue:{concertId}:click:{openEpochSec}` | Sorted Set (TTL 7일) | 계획(UIR-30·34). 회차(`ticketOpenAt`)별 사용자 첫 예매 클릭의 티켓팅 시간 (member = userId, score = ms) |

Phase7 JWT/controller timeout의 고정 서버 실패 코드는 [로그 계약](../scripts/load/PHASE7_RUNNER.md#fixed-failure-v1-구현-2026-10-12)을 따른다. 기존503·Retry-After·응답 body는 유지하며 진단 코드가 API payload에 추가되는 것은 아니다.

[Standalone practice candidate](services/standalone-practice.md)

Opt-in catalog and game routing, browser origins, and private name reply semantics follow the [integrated rehearsal contract](services/integrated-rollout.md).
