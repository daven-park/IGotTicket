> 과거 설계·인수인계 보관본. 현재 실행 기준이 아니다. [문서 지도](../README.md)

# DB Specification — 콘서트 티켓팅 시스템

> Database: PostgreSQL
> 테이블 변경 시 이 문서를 함께 업데이트한다.

---

## 테이블 목록

| 테이블 | 설명 |
|--------|------|
| `users` | 회원 정보 |
| `concerts` | 콘서트 정보 |
| `seats` | 콘서트별 좌석 |
| `bookings` | 예매 내역 |
| `inquiries` | 문의 내역 |

> 대기열 데이터는 Redis에서 관리 (DB 테이블 없음) → `docs/BACKEND_SPEC.md` 참조

---

## users

| 컬럼 | 타입 | 제약 | 설명 |
|------|------|------|------|
| id | BIGINT | PK, AUTO_INCREMENT | |
| email | VARCHAR(100) | UNIQUE, NOT NULL | 로그인 ID |
| password | VARCHAR(255) | NOT NULL | bcrypt 해시 |
| name | VARCHAR(50) | NOT NULL | |
| role | VARCHAR(10) | NOT NULL, DEFAULT 'USER' | `USER` \| `ADMIN` |
| created_at | TIMESTAMP | NOT NULL | |
| updated_at | TIMESTAMP | NOT NULL | |

```sql
CREATE TABLE users (
    id         BIGSERIAL PRIMARY KEY,
    email      VARCHAR(100) NOT NULL UNIQUE,
    password   VARCHAR(255) NOT NULL,
    name       VARCHAR(50)  NOT NULL,
    role       VARCHAR(10)  NOT NULL DEFAULT 'USER',
    created_at TIMESTAMP    NOT NULL DEFAULT now(),
    updated_at TIMESTAMP    NOT NULL DEFAULT now()
);
```

---

## concerts

| 컬럼 | 타입 | 제약 | 설명 |
|------|------|------|------|
| id | BIGINT | PK, AUTO_INCREMENT | |
| title | VARCHAR(200) | NOT NULL | 공연 제목 |
| artist | VARCHAR(100) | NOT NULL | 아티스트명 |
| venue | VARCHAR(200) | NOT NULL | 공연장 |
| concert_date | TIMESTAMP | NOT NULL | 공연 일시 |
| total_seats | INT | NOT NULL | 총 좌석 수 |
| available_seats | INT | NOT NULL | 잔여 좌석 수 |
| price | INT | NOT NULL | 기본 가격 |
| image_url | VARCHAR(500) | NULL | 포스터 이미지 URL |
| status | VARCHAR(20) | NOT NULL, DEFAULT 'AVAILABLE' | `AVAILABLE` \| `SOLD_OUT` \| `ENDED` |
| created_at | TIMESTAMP | NOT NULL | |
| updated_at | TIMESTAMP | NOT NULL | |

```sql
CREATE TABLE concerts (
    id               BIGSERIAL    PRIMARY KEY,
    title            VARCHAR(200) NOT NULL,
    artist           VARCHAR(100) NOT NULL,
    venue            VARCHAR(200) NOT NULL,
    concert_date     TIMESTAMP    NOT NULL,
    total_seats      INT          NOT NULL,
    available_seats  INT          NOT NULL,
    price            INT          NOT NULL,
    image_url        VARCHAR(500),
    status           VARCHAR(20)  NOT NULL DEFAULT 'AVAILABLE',
    created_at       TIMESTAMP    NOT NULL DEFAULT now(),
    updated_at       TIMESTAMP    NOT NULL DEFAULT now()
);
```

---

## seats

| 컬럼 | 타입 | 제약 | 설명 |
|------|------|------|------|
| id | BIGINT | PK, AUTO_INCREMENT | |
| concert_id | BIGINT | FK → concerts.id | |
| section | VARCHAR(10) | NOT NULL | 구역 (A, B, C ...) |
| row | VARCHAR(10) | NOT NULL | 숫자 row (`"1"`, `"2"` ...) |
| number | INT | NOT NULL | 좌석 번호 |
| grade | VARCHAR(10) | NOT NULL | `VIP` \| `R` \| `S` \| `A` |
| price | INT | NOT NULL | 좌석별 가격 |
| status | VARCHAR(10) | NOT NULL, DEFAULT 'AVAILABLE' | `AVAILABLE` \| `RESERVED` \| `SOLD` |
| created_at | TIMESTAMP | NOT NULL | |
| updated_at | TIMESTAMP | NOT NULL | |

```sql
CREATE TABLE seats (
    id          BIGSERIAL   PRIMARY KEY,
    concert_id  BIGINT      NOT NULL REFERENCES concerts(id),
    section     VARCHAR(10) NOT NULL,
    row         VARCHAR(10) NOT NULL,
    number      INT         NOT NULL,
    grade       VARCHAR(10) NOT NULL,
    price       INT         NOT NULL,
    status      VARCHAR(10) NOT NULL DEFAULT 'AVAILABLE',
    created_at  TIMESTAMP   NOT NULL DEFAULT now(),
    updated_at  TIMESTAMP   NOT NULL DEFAULT now(),
    UNIQUE (concert_id, section, row, number)
);
```

### 좌석 자동 생성 규칙 (콘서트 생성/수정 시)

- 입력은 섹션 단위 `seatPlans`로 받는다.
  - `section`, `grade`, `price`, `seatCount`, `seatsPerRow`
- 각 섹션 좌석은 백엔드가 자동 생성한다.
- `row`는 숫자 문자열 (`"1"`, `"2"`, `"3"` ...)로 생성한다.
- 각 row 내 `number`는 `1..seatsPerRow`로 자동 부여한다.

---

## bookings

| 컬럼 | 타입 | 제약 | 설명 |
|------|------|------|------|
| id | BIGINT | PK, AUTO_INCREMENT | |
| user_id | BIGINT | FK → users.id | |
| concert_id | BIGINT | FK → concerts.id | |
| seat_id | BIGINT | FK → seats.id, UNIQUE | 중복 예매 방지 |
| status | VARCHAR(15) | NOT NULL, DEFAULT 'CONFIRMED' | `CONFIRMED` \| `CANCELLED` |
| total_price | INT | NOT NULL | |
| booked_at | TIMESTAMP | NOT NULL | |
| cancelled_at | TIMESTAMP | NULL | 취소 시각 |

```sql
CREATE TABLE bookings (
    id           BIGSERIAL   PRIMARY KEY,
    user_id      BIGINT      NOT NULL REFERENCES users(id),
    concert_id   BIGINT      NOT NULL REFERENCES concerts(id),
    seat_id      BIGINT      NOT NULL UNIQUE REFERENCES seats(id),
    status       VARCHAR(15) NOT NULL DEFAULT 'CONFIRMED',
    total_price  INT         NOT NULL,
    booked_at    TIMESTAMP   NOT NULL DEFAULT now(),
    cancelled_at TIMESTAMP
);
```

---

## inquiries

| 컬럼 | 타입 | 제약 | 설명 |
|------|------|------|------|
| id | BIGINT | PK, AUTO_INCREMENT | |
| user_id | BIGINT | FK → users.id | |
| title | VARCHAR(200) | NOT NULL | |
| content | TEXT | NOT NULL | |
| status | VARCHAR(10) | NOT NULL, DEFAULT 'PENDING' | `PENDING` \| `ANSWERED` |
| created_at | TIMESTAMP | NOT NULL | |
| updated_at | TIMESTAMP | NOT NULL | |

```sql
CREATE TABLE inquiries (
    id         BIGSERIAL    PRIMARY KEY,
    user_id    BIGINT       NOT NULL REFERENCES users(id),
    title      VARCHAR(200) NOT NULL,
    content    TEXT         NOT NULL,
    status     VARCHAR(10)  NOT NULL DEFAULT 'PENDING',
    created_at TIMESTAMP    NOT NULL DEFAULT now(),
    updated_at TIMESTAMP    NOT NULL DEFAULT now()
);
```

---

## ERD (텍스트)

```
users ──────────< bookings >────────── concerts
  │                                       │
  │                                       │
  └──────────< inquiries         seats >──┘
                                   │
                              bookings (seat_id FK)
```

---

## 인덱스 (권장)

```sql
-- 이메일 로그인 조회
CREATE INDEX idx_users_email ON users(email);

-- 콘서트 목록 검색
CREATE INDEX idx_concerts_title ON concerts(title);
CREATE INDEX idx_concerts_status ON concerts(status);

-- 내 예매 내역 조회
CREATE INDEX idx_bookings_user_id ON bookings(user_id);

-- 콘서트별 좌석 조회
CREATE INDEX idx_seats_concert_id ON seats(concert_id);

-- 내 문의 조회
CREATE INDEX idx_inquiries_user_id ON inquiries(user_id);
```

---

## 변경 이력

| 날짜 | 변경 내용 | Phase |
|------|----------|-------|
| - | 초기 설계 | 1 |
