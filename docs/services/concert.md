# Concert 서비스

## 공연 수정과 좌석 위치 재사용

**CONCERT-01**. 예매 이력이 없는 공연은 관리자 수정 요청의 좌석 구성을 저장한다. 요청에 기존과 같거나 일부가 겹치는 구역·행·번호가 들어 있어도 `PUT /api/concerts/{id}`는 200을 반환한다. 수정 후 공연 상세와 좌석 조회에는 새 제목과 좌석 수, 가격·등급이 반영되고 이전 좌석 행은 제거된다. 예매 이력이 있으면 기존 409 응답과 원래 좌석을 유지한다. 좌석 위치의 고유 제약을 유지하며 공연 수정과 좌석 교체는 한 트랜잭션이다.

수락 테스트는 `ConcertApiIntegrationTest#concert01UpdatesSeatsAtOverlappingPositions`에서 동일 좌석 위치와 일부 위치 재사용을 실제 PostgreSQL로 확인한다. 예매 이력 409는 기존 `ConcertApiIntegrationTest#bookedConcertCannotReplaceSeatConfiguration`에서 확인한다.

로컬 격리 관측성 확인 중 같은 좌석 구성을 제출한 관리자 PUT에서 HTTP 500과 PostgreSQL `23505` (`uk_seats_concert_position`)을 관측했다. 기존 좌석과 겹치지 않는 구역으로 바꾼 요청은 200이었다.

수정 코드에서는 기존 좌석의 orphan 삭제를 flush한 뒤 같은 트랜잭션에서 새 좌석을 저장한다.

2026-11-27 AWS 격리 EC2에서 테스트 커밋 `2a2b505`의 두 PostgreSQL 통합 수락 사례가 각각 HTTP 500으로 실패했다. 첫 집계기의 오류 메시지 패턴을 고쳐 JUnit의 두 HTTP 판정을 다시 확인했다. 수정 커밋 `b0940fa` 적용 후 `./gradlew --no-daemon --console=plain --max-workers=1 clean check`에서 해당 두 사례 포함 450개가 통과했다. 실패와 skip은 0개였다. 운영과 로컬의 실행 중인 배포 이미지는 적용 대기 상태다.

실행 전 backend archive와 수정 Java 파일의 SHA-256을 원격에서 대조했다. 검증 EC2는 시작 후 7.3분 이내에 종료 상태를 확인했고, 소유 gp3 볼륨의 삭제도 확인했다.

## TypeScript 타입

```typescript
export interface Concert {
  id: number;
  title: string;
  artist: string;
  venue: string;
  concertDate: string;       // ISO 8601
  totalSeats: number;
  availableSeats: number;
  price: number;
  imageUrl?: string;
  status: 'AVAILABLE' | 'SOLD_OUT' | 'ENDED';
}

export type SeatGrade = 'VIP' | 'R' | 'S' | 'A';
export type SeatStatus = 'AVAILABLE' | 'RESERVED' | 'SOLD';

export interface Seat {
  id: number;
  concertId: number;
  section: string;   // 'A', 'B', 'C' ...
  row: string;       // 숫자 row 문자열: '1', '2', ...
  number: number;
  grade: SeatGrade;
  price: number;
  status: SeatStatus;
}

/** POST /api/concerts, PUT /api/concerts/:id 요청 시 seatPlans 항목 */
export interface SeatPlan {
  section: string;     // 구역명 (max 10)
  grade: SeatGrade;    // 좌석 등급
  price: number;       // 해당 등급 가격
  seatCount: number;   // 해당 구역 총 좌석 수
  seatsPerRow: number; // 한 행의 좌석 수
}

/** ConcertCreateRequest / ConcertUpdateRequest payload */
export interface ConcertFormData {
  title: string; artist: string; venue: string;
  concertDate: string; // ISO LocalDateTime "YYYY-MM-DDTHH:mm:ss"
  price: number;            // 대표 가격 (콘서트 카드 표시용)
  imageUrl?: string;
  status: ConcertStatus;
  seatPlans: SeatPlan[];    // @NotEmpty — 최소 1개 이상
}
```

### 외부 공연 타입 (AGG)

`GET /api/external-concerts` 응답. [외부 공연 수집 명세](../CONCERT_AGGREGATOR_SPEC.md)를 따른다.
독립 빌드와 검증 범위는 [GCP MSA 1단계 조회 후보](../GCP_CONCERT_CATALOG_SPEC.md)를 따른다.

UIR-MK-28의 [목록 응답](../API_SPEC.md#외부-공연-api-agg--브랜치-구현-중)은 기존 페이지 필드에 `lastSeenBySource`를 추가한다. 화면 상단의 “마지막 확인”은 전체 탭에서는 시각이 있는 모든 출처, 단일 출처 탭에서는 선택한 출처의 시각을 표시한다. 필터나 페이지 이동으로 목록이 비어도 응답에 시각이 있으면 표시한다. 값이 `null`인 출처는 숨기며, 필드가 없거나 `null`이면 “마지막 확인”을 숨긴다.

```typescript
export type ExternalConcertSource = 'NOL_TICKET' | 'INTERPARK' | 'MELON_TICKET' | 'YES24';

export interface ExternalConcert {
  id: number;
  source: ExternalConcertSource;
  externalId: string;
  title: string;
  venue: string | null;
  startDate: string;   // yyyy-MM-dd
  endDate: string;     // yyyy-MM-dd
  posterUrl: string | null;
  detailUrl: string;
  lastSeenAt: string;  // ISO LocalDateTime
}
```

### 콘텐츠 확장 타입 (계획 — 미구현)

[GENRE/OPEN/RANK 명세](../CONTENT_SPEC.md)를 구현할 때 위 타입에 반영한다.

```typescript
export type ConcertGenre = 'CONCERT' | 'MUSICAL' | 'CLASSIC' | 'FESTIVAL';

// Concert에 추가
//   genre: ConcertGenre;
//   ticketOpenAt: string | null; // ISO 8601, null이면 즉시 오픈

export interface UpcomingConcertsResponse {
  serverTime: string; // 카운트다운 시계 보정용 (OPEN-04)
  content: Concert[];
}

export type RankingPeriod = 'DAILY' | 'WEEKLY';

export interface RankingItem {
  rank: number;         // 1부터
  concert: Concert;
  bookingCount: number; // 기간 안의 CONFIRMED 수
}

export interface RankingResponse {
  period: RankingPeriod;
  generatedAt: string;  // 캐시 생성 시각 (RANK-03)
  items: RankingItem[];
}
```

### 실전 공연 구분 (UIR 계획)

[실전 개인 모드](real.md)는 방마다 공연 생성 로직을 `kind = REAL`로 호출해 목표 회차 공연 하나와 좌석을 만든다. 내부 호출은 고정된 회차 일시에 관리자 HTTP의 `@FutureOrPresent`를 적용하지 않는다. [V9](../DB_SPEC.md#실전-개인-모드-v9-계획)의 기본 종류와 관리자 HTTP 등록의 종류는 `NORMAL`이다(UIR-REAL-01, 02).

| 읽기 경계 | 필수 조건 |
| --- | --- |
| `GET /api/concerts` | 조회와 총 건수 모두 `kind = 'NORMAL'`을 적용한 뒤 정렬, 페이징한다. 검색 조건은 `kind = 'NORMAL' AND (제목 일치 OR 아티스트 일치)`다. 실전 공연은 검색어 일치, 방 상태, 조회자의 권한과 무관하게 제외한다. |
| `GET /api/concerts/{id}`, `GET /api/concerts/{id}/seats` | REAL은 인증된 방 소유자에게만 기존 응답을 반환한다. 비로그인과 다른 사용자는 `404`를 받는다. 봇은 내부 서비스를 호출한다. [API 계약](../API_SPEC.md#실전-공연의-공통-api-사용)을 따른다. |
| 좌석 게임 공연 읽기 | 연습 콘텐츠는 공연 목록에서 후보를 가져오므로 REAL이 자동으로 제외된다. |
| 운영 큐 스냅샷 | 운영 지표 수집에 REAL 공연을 포함할 수 있다. core에는 관리자 통계 API가 없다. |

추천 콘서트(`GET /api/concerts/recommendations`)는 2026-12-11 개정으로 보류했다([대체된 요구사항](../UI_RESTRUCTURE_PLAN.md#11-대체된-요구사항-2026-12-11)).

---

## 구현 내역

| 기능 | 구현 방식 | 파일 위치 | 비고 |
|------|----------|----------|------|
| 목록 이동 | 상세에서 예매내역으로, 관리자 공연 양식 조회 실패 시 관리자 화면으로 이동하는 버튼은 [UIR-04](../UI_RESTRUCTURE_PLAN.md#p1-내비게이션-프론트-구현-완료)를 따른다 | `src/pages/ConcertDetail.tsx`, `src/pages/ConcertForm.tsx` | |
| 콘서트 목록 조회 | `getConcerts()` API 호출, 검색어 debounce 300ms, 에러 시 재시도 버튼 노출 | `src/pages/ConcertList.tsx`, `src/api/concert.ts` | `GET /api/concerts` |
| 콘서트 상세 조회 | `getConcertById()` API 호출, 예매 완료 시 `postMessage`로 잔여석 즉시 반영 | `src/pages/ConcertDetail.tsx`, `src/api/concert.ts` | `GET /api/concerts/{id}` |
| 좌석 조회 | `getSeats()` API 호출 | `src/api/concert.ts` | `GET /api/concerts/{id}/seats`, BookingRoom에서 사용 |
| 가용성 확인 | 백엔드 `GET /api/concerts/{id}/availability` 구현 완료 | `backend/.../concert/controller/ConcertController.java`, `backend/.../queue/service/QueueAvailabilityService.java` | 대기열이 필요하면 `429`, 프론트엔드 실연동/E2E는 진행 예정 |
| 콘서트 등록 | `createConcert()` POST, seatPlans 동적 입력 UI 포함, AdminRoute 보호 | `src/pages/ConcertForm.tsx`, `src/api/concert.ts` | `totalSeats`/`availableSeats`는 백엔드에서 seatPlans 기반 계산. `SOLD_OUT`은 관리자 입력이 아니라 서버가 잔여 좌석 0에서 자동 관리 |
| 콘서트 수정 | `updateConcert()` PUT, `getSeats()` 로 기존 좌석 로드 후 seatPlans pre-fill | `src/pages/ConcertForm.tsx` (`/admin/concerts/:id/edit`) | section+grade 기준 그룹핑 복원 |
| 콘서트 삭제 | `deleteConcert()` DELETE, confirm 다이얼로그 후 삭제 | `src/pages/ConcertList.tsx`, `src/pages/ConcertDetail.tsx` | ADMIN 로그인 시에만 버튼 노출 |
| 콘서트 목록 조회 (검색 + 페이징) | Spring Data JPA `Pageable` + 제목/아티스트 `ContainingIgnoreCase` 검색 | `backend/.../concert/{controller,service,repository}/**` | `GET /api/concerts` |
| 콘서트 상세 조회 (백엔드) | 서비스 계층 단건 조회 + `EntityNotFoundException` 처리 | `backend/.../concert/{controller,service}/**` | `GET /api/concerts/{id}` |
| 콘서트 좌석 목록 조회 (백엔드) | 좌석 리포지토리 정렬 조회(`section,row,number`) | `backend/.../concert/repository/SeatRepository.java` | `GET /api/concerts/{id}/seats` |
| 콘서트 생성/수정/삭제 (백엔드) | Request DTO 검증 + Service 트랜잭션 + Entity update 메서드 | `backend/.../concert/{controller,service,dto,entity}/**` | `POST/PUT/DELETE /api/concerts` (ADMIN 권한) |
| 좌석 자동 생성 (백엔드) | `seatPlans` 기반 자동 생성, row는 숫자 문자열(`1..n`) | `backend/.../concert/service/ConcertService.java` | 섹션별 가격 고정 + seat 번호 자동 부여 |
| 콘서트 날짜 유효성 검증 (백엔드) | `concertDate`에 `@FutureOrPresent` 적용 | `backend/.../concert/dto/{ConcertCreateRequest,ConcertUpdateRequest}.java` | 과거 날짜 등록 차단 |
| 삭제/연관관계 정리 (백엔드) | `Concert`-`Seat` 연관관계 `cascade = ALL`, `orphanRemoval = true` 적용 + DELETE `204` 응답 | `backend/.../concert/{entity/Concert.java,service/ConcertService.java,controller/ConcertController.java}` | 수동 좌석 삭제 로직 제거 |
| 감사 필드 일관화 (백엔드) | Spring Data Auditing(`@CreatedDate/@LastModifiedDate`) 적용 | `backend/.../concert/entity/{Concert,Seat}.java` | `@EntityListeners(AuditingEntityListener.class)` 포함 |
