# Practice 서비스 (티켓팅 연습 게임)

> 요구사항과 수락 기준: [티켓팅 연습 게임 명세](../PRACTICE_GAME_SPEC.md).
> 게임은 예매와 **분리된 독립 서비스**다(쓰기·기록·플레이 로직 분리). 단, 연습 현실감을 위해 **공연·포스터·좌석 구조는 예매의 실제 데이터를 read-only로 읽어** 쓴다(2026-11-23 완화).
> 기록은 **로컬(localStorage) 상시 저장**하고, 로그인 시 **게임 전용 백엔드(`/api/practice/**`)**에 업로드해 랭킹에 반영한다(로그인 선택).
> 예매의 예매/대기열 쓰기 로직(booking/queue)은 쓰지 않으며, 공유하는 것은 인증(JWT)과 예매 읽기 데이터다.

## 백엔드 전 구간 통합 검증 (2026-11-24)

[수락 기준 PRAC-BE-03](../PRACTICE_GAME_SPEC.md#백엔드-전-구간-통합-수락-기준-2026-11-24)을 먼저 작성하고,
[PracticeIntegrationTest](../../backend/src/test/java/com/ticketing/backend/domain/practice/PracticeIntegrationTest.java)를 추가했다.
공통 `IntegrationTestSupport`의 `@SpringBootTest`/MockMvc와 PostgreSQL 16·Redis 7 Testcontainers를
상속한다. 실제 `JwtUtil`이 발급한 토큰으로 보안 필터, 컨트롤러, 서비스, 리포지토리와 Flyway 적용 DB를
한 경로로 검증하며 mock/슬라이스를 사용하지 않는다. users FK가 없는 게임 테이블은 테스트 전후 별도로 정리한다.

8개 시나리오(범위 경계 4개를 포함한 **11 tests, failures 0, errors 0, skipped 0**)를 통과했다.
인증 제출/DB 저장, 최고 기록 개선·유지, 공개 랭킹 정렬·닉네임·공연장 필터,
본인 기록 격리, 비로그인 401, 범위 초과 400/무저장, 사용자별 429/Retry-After/무저장,
venue null 챌린지 제출·공개 랭킹·내 기록을 확인했다.

승인된 Windows 로컬 Docker 환경에서 backend 디렉터리의
`bash ./gradlew test --tests 'com.ticketing.backend.domain.practice.PracticeIntegrationTest'`를 실행했다.
Gradle Java 21 toolchain으로 **BUILD SUCCESSFUL in 51s**, 대상 suite 실행 시간 31.071초다.
로컬 근거는 `backend/build/test-results/test/TEST-com.ticketing.backend.domain.practice.PracticeIntegrationTest.xml`과
`backend/build/reports/tests/test/index.html`이며 Git에 포함하지 않는다.

선행 실행은 클래스가 없어 `No tests found for given includes`로 실패했다(19초).
추가한 특성 테스트는 첫 실행에서 모두 통과했으며, 이 선행 실패를 기능 결함 재현 red나
프로덕션 구현의 red→green으로 주장하지 않는다. 프로덕션 코드는 변경하지 않았다.
전체 suite·커버리지 gate·프론트와 실제 HTTP 서버 사이의 브라우저 통합·배포는 미실행이다.
JaCoCo 보고서는 test 태스크의 기존 후속 동작으로 생성됐으나 커버리지 달성은 주장하지 않는다.
커밋/푸시는 수행하지 않았다.

## 모듈 계약

순수 로직은 `frontend/src/features/practice/engine.ts` 한 파일에 둔다. 화면 컴포넌트는 이 모듈만 사용하고,
`Math.random`을 직접 호출하지 않는다. 시간은 화면 쪽에서 `performance.now()`로 잰다.

```typescript
export const CAPTCHA_LENGTH = 6;
export const MIN_OPEN_SEATS = 1;
export const MAX_OPEN_SEATS = 4;
export const BEST_RECORD_KEY = 'ticketvault-practice-best'; // 로컬 최고 기록(상시 저장). 로그인 시 서버 업로드로 랭킹 반영
export const CHALLENGE_VENUE_ROUNDS = 2; // 챌린지 모드: N라운드마다 다음(더 큰) 공연장으로 전환

export type GameMode = 'practice' | 'challenge'; // 연습(공연장 고정) / 챌린지(공연장 자동 전환)

export type Rng = () => number; // [0, 1)

export type VenueId = 'kspo-dome' | 'gocheok-skydome' | 'olympic-hall';

export interface VenueSection {
  id: string;     // 'FLOOR', '1F', '2F' ...
  label: string;  // 화면 표시명
  weight: number; // 좌석 배분 비율 (양수)
}

export interface Venue {
  id: VenueId;
  name: string;
  capacity: number;         // 공연장 총 좌석. 예매의 실제 공연장 데이터를 읽어 채운다. 챌린지 모드 좌석 수 기준
  sections: VenueSection[]; // 무대 기준 구역(실제 공연장 구조 read-only). 큰 공연장은 구역 단위로 렌더
}

// 챌린지 전환 순서(작은 → 큰). CHALLENGE_VENUE_ROUNDS 라운드마다 다음 공연장, 마지막은 반복
export const CHALLENGE_VENUE_ORDER: VenueId[]; // ['olympic-hall', 'kspo-dome', 'gocheok-skydome']

export interface RoundConfig {
  round: number;
  totalSeats: number;
  timeLimitMs: number;
}

export interface SectionAllocation {
  sectionId: string;
  count: number;
}

export type RoundResult = 'SUCCESS' | 'TIMEOUT' | 'NO_SELECTION' | 'INVALID_SEAT';

export type FlowStep = 'DATE_SELECT' | 'CAPTCHA' | 'POSTER_PUZZLE' | 'SECTION_SELECT' | 'SEAT_SELECT';
export type SiteId = 'basic' | 'nol' | 'interpark' | 'melon' | 'yes24';

export interface SitePreset {
  id: SiteId;
  name: string;        // 화면 표시명
  steps: FlowStep[];   // 라운드 안의 단계 순서 (PRAC-12). 모든 preset은 CAPTCHA 다음 POSTER_PUZZLE 포함
  verified: boolean;   // 실제 사이트 순서 확인됨 (2026-11-23 조사). basic 외 전부 true
}

export interface BestRecord {
  round: number;   // 클리어한 마지막 라운드
  totalMs: number; // 클리어한 라운드들의 소요 시간 합
}

export const VENUES: Venue[];
export const SITE_PRESETS: SitePreset[]; // 첫 항목이 basic (기본값)

/** 흐름 규칙 검사 (PRAC-12) */
export function isValidFlow(steps: FlowStep[]): boolean;
/** current가 null이면 첫 단계, 마지막 단계 뒤면 null (PRAC-12) */
export function nextStep(steps: FlowStep[], current: FlowStep | null): FlowStep | null;

/** 같은 seed는 같은 수열을 만든다 (PRAC-09). */
export function createRng(seed: number): Rng;
/** ^[A-Z]{6}$ (PRAC-02) */
export function generateCaptcha(rng: Rng): string;
/** 앞뒤 공백 무시, 대소문자 무시 (PRAC-02) */
export function verifyCaptcha(expected: string, input: string): boolean;
/** 난이도 표. round < 1 또는 정수가 아니면 RangeError (PRAC-06) */
export function getRoundConfig(round: number): RoundConfig;
/** PRAC-17: N라운드마다 다음 공연장, 마지막 공연장은 반복. 잘못된 round는 RangeError. */
export function challengeVenueForRound(round: number): VenueId;
/** PRAC-17: 전달한 현재 공연장의 capacity. 잘못된 round는 RangeError. */
export function challengeTotalSeats(round: number, venue: Venue): number;
/** 최대 잔여법 배분. 합 = totalSeats, 동률은 sections 순서 우선 (PRAC-03) */
export function allocateSeats(venue: Venue, totalSeats: number): SectionAllocation[];
/** 1~4개, 중복 없음, 오름차순, [0, totalSeats) (PRAC-04) */
export function pickOpenSeats(totalSeats: number, rng: Rng): number[];
/** 시간 초과 > 미선택 > 잘못된 좌석 > 성공 순서로 판정 (PRAC-05, PRAC-07) */
export function judgeRound(input: {
  openSeats: number[];
  selectedSeat: number | null;
  elapsedMs: number;
  timeLimitMs: number;
}): RoundResult;
/** 더 좋은 기록이면 true (PRAC-08) */
export function isBetterRecord(next: BestRecord, current: BestRecord | undefined): boolean;
```

rng 소비 순서: 라운드마다 `generateCaptcha` → `pickOpenSeats` → (POSTER_PUZZLE 있으면) 퍼즐 조각 목표 위치 → (DATE_SELECT 있으면) 안내 회차 선택. 보안문자 오답으로 다시 만들 때도 같은 rng를 쓴다. (포스터 이미지는 예매 read API에서 고르며 rng 엔진과 무관.)

## 화면 계약 (E2E가 의존하는 부분)

선택 항목은 radio가 아니라 **버튼**으로 고른다(설명 텍스트 없이 버튼만). 선택 상태는 `aria-pressed`로 노출한다.

| 요소 | 선택 방법 |
| --- | --- |
| 게임 모드 선택 | `getByRole('button', { name: /연습 모드/ })`, `getByRole('button', { name: /챌린지 모드/ })` |
| 흐름 선택 | `getByRole('button', { name: <흐름 이름> })` (예: `기본 연습`, `NOL티켓`) |
| 공연장 선택 | `getByRole('button', { name: <공연장 이름> })` (연습 모드에서만 노출) |
| 회차 / 구역 (PRAC-13, 14) | `getByRole('button', { name: /회차/ })`, `getByRole('button', { name: /잔여 \d+석/ })` |
| 시작 | `getByRole('button', { name: /익명으로 시작/ })`, `getByRole('button', { name: /랭킹 등록하기/ })` |
| 보안문자 | `getByTestId('practice-captcha')`. seed 모드에서만 `data-code`를 노출한다 |
| 보안문자 입력 | `getByLabel('보안문자 입력')`, `getByRole('button', { name: '입력 완료' })` |
| 라운드/좌석 수 | `getByTestId('practice-round')` 텍스트에 `라운드 N`과 `N,NNN석` |
| 예매 가능 좌석 | `getByRole('button', { name: /^예매 가능 좌석 / })` |
| 단계 확인 | 마지막 단계는 `getByRole('button', { name: '예매하기' })`, 그 앞은 `'다음'`. 보안문자는 항상 `'입력 완료'` |
| 클리어 / 다음 | 텍스트 `라운드 N 성공`, `getByRole('button', { name: '다음 라운드' })` |
| 종료 | 텍스트 `게임 종료`, `최고 기록` |
| 결과 동작 (PRAC-11) | `getByRole('button', { name: '다시 하기' })`, `getByRole('button', { name: '공연장 바꾸기' })` |

---

## 백엔드 계약 (게임 전용)

게임 전용 백엔드다. 경로는 `/api/practice/**`로 예매 API와 분리한다. **결과 제출·내 기록 조회는 로그인(JWT) 필요, 랭킹 조회는 공개**다.
게임 **기록 테이블**은 예매 스키마를 FK로 참조하지 않는다(값 참조). 공연장 좌석 구조는 예매의 **read-only 데이터로 읽어** 쓰고, 포스터 퍼즐 이미지는 **현재 진행중인 콘서트 포스터 중 랜덤**(예매 read-only)으로 쓴다. 읽기는 기존 예매 API(`GET /api/concerts`, `GET /api/concerts/{id}/seats`)를 프론트에서 재사용한다. "진행중" 정의·매핑·예외는 [예매 read 연동](../PRACTICE_GAME_SPEC.md#예매-read-연동-read-only)을 따른다.

```typescript
// 라운드 종료 결과 업로드 (PRAC-08, PRAC-BE-01)
export interface PracticeResultRequest {
  mode: GameMode;            // 'practice' | 'challenge' | 'quick-click'(UIR-CLICK-04: siteId 'basic', venueId null, reachedRound 0, totalMs 0~120000)
  siteId: SiteId;            // 'basic' | 'nol' | 'interpark' | 'melon' | 'yes24'
  venueId: VenueId | null;   // 연습=공연장, 챌린지=null(공연장이 바뀜)
  reachedRound: number;      // 클리어한 마지막 라운드
  totalMs: number;           // 클리어한 라운드들의 소요 시간 합
}

// POST 성공: HTTP 201, ApiResponse<PracticeResultResponse>
export interface PracticeResultResponse {
  id: number;
  bestUpdated: boolean;
}

// 내 최고 기록 (PRAC-16): 모드·흐름·공연장별. 키 '<mode>:<siteId>:<venueId|all>'
export type MyRecords = Record<string, BestRecord>;

// 랭킹 한 줄 (PRAC-15)
export interface RankingEntry {
  rank: number;
  nickname: string;          // 표시용 이름 (기존 계정)
  reachedRound: number;
  totalMs: number;
}

export interface RankingResponse {
  mode: GameMode;
  siteId: SiteId;
  venueId: VenueId | null;
  period: 'ALL' | 'DAILY' | 'WEEKLY' | 'WEEK_KST';
  generatedAt: string; // ISO-8601 instant
  items: RankingEntry[];
  me?: RankingEntry | null; // UIR-MK-21: 인증 사용자의 같은 스코프·기간 전체 순위(limit 미적용). 게스트·기록 없음은 null
}
```

| 메서드·경로 | 용도 | 인증 |
| --- | --- | --- |
| `POST /api/practice/results` | 결과 업로드. 더 좋은 기록이면 `practice_best` 업서트 | 필요 |
| `GET /api/practice/records/me` | 내 최고 기록(모드·흐름·공연장별) | 필요 |
| `GET /api/practice/ranking?mode=&siteId=&venueId=&period=&limit=` | 랭킹 상위 N. 도달 라운드 내림차순, 같으면 totalMs 오름차순. `generatedAt` 포함. `mode=quick-click`은 공개 랭킹이 없어 400. 인증 헤더가 있으면 `me`를 채우고(거부된 토큰은 게스트로 취급), 응답은 `Cache-Control: no-store`, `Vary: Authorization` | 공개(선택 인증) |

빠른 클릭은 오픈 후 0~120,000ms(양 끝값 포함)만 제출한다. 최근 기록, 최고 기록, 미전송 최고 기록은 브라우저에 계정별로 저장한다. 이전 공용 기록은 게스트 기록으로 사용한다. 실패한 최고 기록은 같은 계정의 재진입 또는 다음 유효한 클릭 때 한 번 재시도한다. 더 빠른 판이 있으면 새 최고 기록으로 대체하고, 업로드가 성공하면 해당 대기를 지운다. 수락 기준은 [UIR-CLICK](../UI_RESTRUCTURE_PLAN.md#p4-빠른-클릭-게임-game-프론트-구현-완료)을 따른다.

오픈 전 클릭은 같은 기기와 계정 범위의 최근 20개에 `EARLY`로 남고, 기존 숫자 기록과 함께 재진입 시 복원된다. 게스트 기록은 로그인 계정과 분리한다. `EARLY`는 최고 기록, 재전송 대기, 순위 계산에 반영하지 않으며, 해당 판이 끝나도 업로드나 재전송 요청을 보내지 않는다. 수락 기준은 [UIR-MK-25](../UI_RESTRUCTURE_PLAN.md#p10-b-스키마-변경-없는-서버-추가)를 따른다.

테이블(`practice_result`, `practice_best`)의 컬럼·제약·인덱스·마이그레이션 경계와 제출 범위·사용자별 제한은 [게임 전용 DB 스키마](../PRACTICE_GAME_SPEC.md#db-스키마-게임-전용--예매-스키마와-분리)를 따른다. 예매 `DB_SPEC`에는 게임 테이블을 복제하지 않는다.
잘못된 제출 형식·범위는 400, 비로그인은 401, 제출 제한 초과는 429다.
UIR-MK-21·24(2026-12-16): 순위는 같은 모드·예매 흐름·공연장·기간에서 도달 라운드 내림차순, 누적 시간 오름차순, 사용자 ID 오름차순이며 TOP과 `me`를 한 조회에서 계산한다. 응답에 사용자 ID는 없다. `period=WEEK_KST`는 KST 월요일 00:00부터 조회 시각까지 `practice_result`에 제출된 결과에서 사용자별 최고 기록을 골라 계산한다. 기존 `ALL`, `DAILY`, `WEEKLY` 집계와 API 기본값 `ALL`은 그대로다. 홈과 좌석 게임 시작·종료 화면은 `WEEK_KST`를 요청해 `THIS WEEK`로 표시하고, 응답의 순위 값으로 내 행을 찾아 한 번만 강조한다.
내 기록과 랭킹 GET도 구현했으며 조회 파라미터·기간·정렬·표시명 대체의 구체 계약은 위 DB 스키마 링크의 B-3/B-4 절을 따른다.

---

## 구현 내역

| 기능 | 구현 방식 | 파일 위치 | 비고 |
|------|----------|----------|------|
| 엔진 PRAC-02~09·12 | 결정적 난수·보안문자·난이도·최대 잔여법·좌석 추출·판정·기록 비교・흐름 검사/다음 단계 | `frontend/src/features/practice/engine.ts` | preset 전부의 흐름 규칙과 위반 경계 검증 |
| 모든 preset의 익명 연습 | preset의 단계 순서, 라운드 전환·타이머·종료 모달·로컬 기록 | `frontend/src/pages/Practice.tsx`, `frontend/src/features/practice/{usePracticeGame,PracticePanels,FlowSelections,localRecords}.ts*` | 서버 업로드·랭킹은 후속 |
| PRAC-17 챌린지 | 모드 선택·공연장 자동 전환·현재 용량 기준 난이도·모드별 기록 | `engine.ts`의 `challengeVenueForRound`/`challengeTotalSeats`, `usePracticeGame.ts` | 로컬 기록 키 `challenge:<siteId>`. 연습 키 `<siteId>:<venueId>`와 분리 |
| B-1/B-2 게임 기록·결과 제출 | V5 스키마·엔티티·리포지토리·트랜잭션 서비스·인증 POST/검증 | `backend/src/main/java/com/ticketing/backend/domain/practice/`, `backend/src/main/resources/db/migration/V5__practice_schema.sql` | GET 내 기록·랭킹·프론트 업로드는 후속 |
| B-3/B-4 내 기록·랭킹 | 인증 사용자별 기록 키·공개 그룹/기간별 랭킹·표시명 일괄 조회 | `PracticeQueryService`, `PracticeController`, `PracticeRanking*`/`PracticeRecordResponse` DTO, `V6__practice_ranking_index.sql` | 사용자 테이블은 읽기만. 프론트 B-5는 후속 |
| B-5 프론트 기록 연동 | 게임 API 클라이언트·명시적 등록·로그인 복귀·랭킹/서버 내 기록 표 | `frontend/src/api/practice.ts`, `features/practice/{usePracticeBackend,practiceContinuation,PracticeBackendPanels}.ts*`, `pages/Practice.tsx`, `pages/Login.tsx` | 익명은 자동 업로드하지 않음. 로그인 복귀 요청에는 토큰/사용자 정보를 넣지 않음 |
| PRAC-13·14 | 안내 회차 선택 후 확인, 구역별 게임 잔여석·선택 구역만 렌더 | `frontend/src/features/practice/FlowSelections.tsx`, `roundSections.ts` | 모든 활성 단계의 타이머 유지, `<siteId>:<venueId>` 기록 키 |
| 예매 read 콘텐츠 | 기존 `getConcerts` 전체 페이지·진행중 포스터 풀·공연장 대표 공연의 `getSeats` 재사용 | `frontend/src/features/practice/usePracticeContent.ts`, `SourceSeatMap.tsx` | 진행중 우선→같은 공연장 최근 종료→기본 구역. 실시간 판매 상태·가격 제외. 연습은 [난이도 표](../PRACTICE_GAME_SPEC.md#난이도-표)에 맞춰 실제 좌석을 추출하거나 기본 배치를 사용 |

2026-11-24 로컬 검증(이번 작업의 Windows 실행 예외 승인): 화면 테스트를 먼저 재작성하고
`npx playwright test e2e/practice-game.spec.ts --max-failures=1`로 PRAC-01의 기본 연습 버튼 부재 red를 확인했다
(14개 수집, 첫 실패에서 중단). 코어 화면 구현 후 같은 파일 전체는 **14 passed**, `npm run build`는
**exit 0**이다. 기존 PRAC-01~08과 퍼즐 오답·퍼즐/좌석 시간 초과·클리어 타이머 정지·재시작·손상 기록을 확인했다.
커버리지는 미측정이며, 전체 게임 완료·배포를 뜻하지 않는다. 기존 예매 화면 회귀는 이번 작업에서 실행하지 않았다.

같은 날 후속 read 연동에서는 API route mock 테스트 **6 failed**(이미지·실제 좌석·대체 규칙·페이징·오류 안내 미구현)를 먼저 확인했다.
구현 후 `npx playwright test e2e/practice-game.spec.ts`는 기존 코어 포함 **20 passed (31.9s)**,
`npm run build`는 타입 검사·Vite 빌드 모두 **exit 0**이다(승인된 Windows 로컬).
목록/좌석 오류 시 기본 콘텐츠를 사용하고, 로딩 중 시작을 막아 타이머가 조회 시간을 소비하지 않게 했다.
시작한 게임은 콘텐츠를 고정하고 포스터만 라운드마다 별도 난수 수열로 고르므로 엔진 seed 수열에 영향을 주지 않는다.
테스트에서는 GET 외 예매 요청이 없음을 확인했으며, 실제 배포 API와의 live 검증·커버리지 측정은 미실행이다.

후속 흐름 일반화(2026-11-24): PRAC-12~14 테스트 12개를 추가하고 제한 실행으로 **4 failed / 8 did not run** red를 확인했다
(엔진 흐름 함수 3개 `not implemented`, NOL 버튼 비활성). 구현 후
`npx playwright test e2e/practice-engine.spec.ts e2e/practice-game.spec.ts`는 **50 passed (57.6s)**
(엔진 21·화면 29), `npm run build`는 타입 검사·Vite 빌드 모두 **exit 0**이다(승인된 Windows 로컬).
CAPTCHA는 `입력 완료`, 그 밖의 중간 단계는 `다음`, 마지막 좌석 단계는 `예매하기`로 확인한다.
구역 단계가 있는 흐름은 실제 좌석 전체에서 잔여석을 구하고 고른 구역만 렌더하며, 기본 좌석에서도 같은 인덱스를 유지한다.
서버 업로드·랭킹·챌린지·live API 검증·커버리지 측정과 기존 예매 화면 회귀는 후속 범위다.

후속 챌린지 구현(2026-11-24): 신규 PRAC-17 테스트 5개를 선작성하고 제한 실행에서
**3 failed / 2 did not run** red를 확인했다(전환 함수 미구현·RangeError assertion·모드 버튼 비활성).
구현 후 `npx playwright test e2e/practice-engine.spec.ts e2e/practice-game.spec.ts`는
**55 passed (1.0m)**(엔진 23·화면 32), `npm run build`는 타입 검사·Vite 빌드 모두 **exit 0**이다(승인된 Windows 로컬).
챌린지는 시작 전에 세 공연장의 콘텐츠를 준비해 라운드 전환 중 네트워크 대기 없이 타이머를 시작한다.
챌린지는 최소 공연장 용량 이상의 실제 좌석표만 사용한다. 작은 좌석표의 대체 규칙과 연습 모드의 라운드별 좌석 수는 [PRAC-06](../PRACTICE_GAME_SPEC.md#난이도-표)을 따른다.
구역 없는 흐름의 좌석 DOM은 표본과 열린 좌석으로 제한하고, 구역 흐름은 선택 구역만 렌더한다.
기본 용량의 1~7라운드 전환·마지막 반복·시간 제한·재시작·기록 키와 실제 좌석의 공연장 전환을 mock으로 확인했다.
서버 업로드·랭킹·로그인 경로 완성·live API 검증·커버리지 측정·기존 예매 회귀는 남아 있다.

백엔드 B-1/B-2(2026-11-24): 테스트 선작성 후 프로덕션 타입 부재로 `compileTestJava` red를 확인했다.
첫 구현 뒤 게임 테스트 34개를 통과했고, 숫자 오버플로·잘못된 JSON의 HTTP 오류 회귀 3개를 red로 확인한 뒤 게임 전용 400 처리를 추가했다.
최종 승인된 Windows 로컬의 게임 필터 테스트는 **39 passed / 실패·스킵 0**
(`PracticeRepositoryTest` 10, `PracticeResultServiceTest` 8, `PracticeResultControllerTest` 21), 별도 `:compileJava`는 **exit 0**이다.
리포지토리 테스트는 `@DataJpaTest` + PostgreSQL 16 Testcontainers이며 V1~V5 migration과 Hibernate validate를 사용했다.
기존 `IntegrationTestSupport`의 `@SpringBootTest`와 slice annotation은 함께 쓸 수 없어 같은 정적 컨테이너·DynamicPropertySource 패턴을 PostgreSQL 전용으로 적용했다.
실제 DB 저장·갱신·null UNIQUE·mode CHECK·예매 FK 부재·사용자별 제한과 인증/입력/429 HTTP 계약을 검증했다.
프로젝트 toolchain이 Java 21이라 설치된 JDK 21로 Gradle wrapper main을 실행했다(Java 17 설정이나 build 파일은 변경하지 않음).
전체 suite·전체 커버리지 gate·독립 커버리지 검증·배포 DB migration은 실행하지 않았다. 부분 테스트의 JaCoCo 리포트만 생성됐으며 95% 달성을 주장하지 않는다.

백엔드 B-3/B-4(2026-11-24): 조회 테스트를 먼저 추가해 신규 타입 부재의 `compileTestJava` red를 확인했다.
구현 후 같은 게임 필터 `test --tests "com.ticketing.backend.domain.practice.*"`는 **64 passed / 실패·오류·스킵 0**이다.
기존 B-1/B-2 39개에 내 기록 HTTP 3·랭킹 HTTP 14·조회 서비스 4·랭킹/개인 조회 PostgreSQL 4개를 더했다.
승인된 Windows 로컬 JDK 21/Gradle wrapper·PostgreSQL 16 Testcontainers로 V1~V6 migration과 Hibernate validate를 실행했고,
별도 `:compileJava` 및 `git diff --check`도 **exit 0**이다.
기간 필터는 UTC 경계를 기존 엔티티의 타임스탬프 저장 시간대로 변환하며 generatedAt은 Instant로 반환한다.
기존 게임 PostgreSQL 테스트를 공통 slice 기반 클래스로 옮겨 컨테이너·Spring context를 공유했다.
전체 suite·전체 커버리지 gate/독립 검증·배포 migration과 프론트 B-5는 실행하지 않았다.

프론트 B-5(2026-11-24): 업로드·랭킹·내 기록·로그인 복귀 테스트 8개를 먼저 추가하고 제한 실행에서
**2 failed / 6 did not run** red를 확인했다(랭킹/내 기록 표 부재).
구현 후 `npx playwright test e2e/practice-engine.spec.ts e2e/practice-game.spec.ts`는
**63 passed (1.0m)**(엔진 23·화면 40), `npm run build`는 타입 검사·Vite 빌드 모두 **exit 0**이다(승인된 Windows 로컬).
게임 API는 기존 axios의 인증 처리를 재사용한다. READY·종료 모달에 랭킹을 표시하고 로그인 상태에서 서버 내 기록을 조회한다.
GAME_OVER에서 사용자가 등록을 선택하면 해당 조건의 로컬 최고 기록을 제출하고 성공 후 조회를 갱신한다.
소수 밀리초는 정수로 반올림하며 서버 양수 계약에 맞게 최소 1ms로 정규화한다. 완료 기록이 없거나 서버 허용 범위를 넘으면 등록을 비활성화한다.
비로그인 등록·READY 로그인 시작의 복귀 의도는 세션 저장소에 모드/흐름/공연장·선택 기록만 담아 최대 15분 보관한다.
로그인 후 쿼리를 보존해 복귀하고 해당 요청을 일회성으로 소비한다. 등록 복귀는 READY에서 결과를 표시하고, 시작 복귀는 선택한 조건의 첫 단계로 진입한다.
익명 플레이에는 자동 POST/내 기록 GET이 없으며 업로드 실패에도 로컬 기록·재시작을 유지하고 재시도를 제공한다.
기존 예매/로그인 전체 회귀, backend 재실행, T-0d·커버리지 gate, 실제 API 통합·배포는 이번 단계에서 실행하지 않았다.

T-0d·프론트 측정(2026-11-24, 승인된 Windows 로컬): 엔진 수락 사례 23개(PRAC-02~09·12·17)를
`src/features/practice/engine.test.ts`로 이전하고 기존 `e2e/practice-engine.spec.ts`는 제거했다.
계산·assertion을 유지하고 Playwright 러너 의존만 Vitest로 바꿨다. 이전 절의 Playwright 엔진 명령은 당시 실행 기록이다.
`localRecords.test.ts` 21개, `roundSections.test.ts` 2개, `practiceContinuation.test.ts` 29개를 추가해
손상된 저장 값·저장소 오류·기록 비교·좌석 구역 경계·로그인 복귀 만료 경계와 업로드 허용 범위를 검증했다.

`npm run test:coverage`는 **21 files / 170 passed**(practice 75개),
`npx playwright test e2e/practice-game.spec.ts`는 **40 passed**, `npm run build`는 **exit 0**이다.
V8의 `frontend/coverage/coverage-summary.json`과 `lcov.info`를 생성했다(무시되는 로컬 산출물).

| 측정 범위 | 라인 | 분기 |
| --- | --- | --- |
| `src/features/practice/**` 전체 프로덕션 11개 파일 | 291/894 = 32.55% | 133/139 = 95.68% |
| 엔진·순수 유틸 4개 파일 | 291/291 = 100% | 132/132 = 100% |

분모에서 훅·컴포넌트를 제외하지 않았다. 나머지 7개 파일의 라인은 Vitest에서 실행되지 않았으며,
미실행 모듈의 V8 분기 분모는 실제 모든 분기를 드러내지 않으므로 전체 분기 수치만으로 gate 통과를 판정하지 않는다.
화면 E2E 통과는 V8 단위 커버리지에 합산하지 않았다. 전체 practice 라인 95%는 **미충족**이며
훅·컴포넌트 테스트 보강, 전체 회귀·실제 API 통합·배포는 남아 있다. 프로덕션 로직·커버리지 제외 규칙·정책 임계값은 변경하지 않았다.

### UI 단위 테스트 보강 (2026-11-24)

기존 PRAC 계약에 대한 특성 테스트 **67개**를 추가했다. 프로덕션 로직과 API·타입 계약은 변경하지 않았다.
Vitest/V8의 기존 `src/**/*.{ts,tsx}` 측정 설정을 유지해 기능 폴더·페이지·API를 모두 포함하며,
`main.tsx`·타입·테스트 파일 외 제외 항목을 추가하지 않았다.

| 계약·관찰 경계 | 추가 테스트 |
| --- | --- |
| PRAC-02~09·12~14·17·18: 모든 preset, 오답 재시도, 단계별 시간 초과, 마감 직후 좌석 판정, 타이머 정지, 로컬 최고 기록, 챌린지 전환 | `frontend/src/features/practice/usePracticeGame.test.ts` (15개) |
| PRAC-03·18: 전체 페이지 조회, 진행중/최근 종료 대표 공연, 좌석 정렬·가격/판매상태 제거, 빈 결과·API 오류 fallback, 오래된 응답 무시, 챌린지 선행 로딩 | `frontend/src/features/practice/usePracticeContent.test.ts` (8개) |
| PRAC-01·08·15·16: 익명/로그인, 업로드 성공·실패·중복 차단·재시도, 조회 갱신, 계정/조건 변경과 언마운트 | `frontend/src/features/practice/usePracticeBackend.test.ts` (8개) |
| PRAC-02~05·07·08·11·13~16·18: 입력·확인, 포스터 실패, 구역/표본 좌석, 모달·시간표, 랭킹/내 기록 로딩·오류·빈 결과, 등록 상태 | `frontend/src/features/practice/PracticePanels.test.tsx` (9개; `FlowSelections`·`SourceSeatMap`·`PracticeBackendPanels` 포함) |
| PRAC-01~18 페이지 연결: seed, 모드·흐름·공연장, 단계별 콜백, 등록/재시도, 로그인 복귀 의도 저장·소비·오류 | `frontend/src/pages/Practice.test.tsx` (24개) |
| PRAC-08·15·16: 게임 전용 HTTP 경로·응답 추출, 모드/기간별 params, 실패 전파 | `frontend/src/api/practice.test.ts` (3개) |

실행은 이번 요청에서 지정한 Windows 로컬 `frontend/` 경로다. `renderHook`/`render`, API mock,
`MemoryRouter`, fake timers와 가상 `performance.now()`를 사용했다. jsdom에 없는 dialog 열기/닫기는
테스트에서 보완했다. 최초 테스트 실행의 dialog 환경 실패와 중복 텍스트 선택자 실패를 수정했으며,
이 실행을 기능 구현의 red 증거로 취급하지 않는다. 기능 구현 변경은 없다.

최종 `npm run test:coverage`는 **27 files / 237 passed**(practice 관련 142개),
`npx playwright test e2e/practice-game.spec.ts`는 **40 passed**, `npm run build`는 **exit 0**이다.
기존 Vitest 전체를 포함했으며 지정 E2E는 mock API 회귀다. 실제 API 통합·배포와 다른 E2E 파일은 실행하지 않았다.

| V8 측정 범위 | 라인 | 분기 |
| --- | --- | --- |
| `src/features/practice/**` 프로덕션 11개 파일 | 894/894 = 100% | 458/464 = 98.70% |
| `src/pages/Practice.tsx` | 100% | 98.83% |
| `src/api/practice.ts` | 100% | 100% |
| 위 세 범위 합계 13개 파일 | 1,070/1,070 = 100% | 551/558 = 98.74% |

비율은 V8와 동일하게 소수 둘째 자리까지 내림했다. 개별 대상 파일도 라인·분기 95% 이상이다
(`usePracticeGame.ts` 분기 95.04%, `usePracticeContent.ts` 분기 97.77%, 나머지는 위 표 또는 100%).
`frontend/coverage/coverage-summary.json`·`lcov.info`는 무시되는 로컬 산출물이며 E2E 수치를 합산하지 않았다.
남은 미실행 분기는 비활성 상태의 중복 guard·항상 거치는 CAPTCHA/퍼즐 구간의 기본값 등이며 제외하지 않았다.

### 프론트↔실백엔드 라이브 E2E (2026-11-24)

mock 회귀와 별개로 `frontend/e2e/practice-live.spec.ts`는 실제 백엔드를 대상으로 돈다. 승인된 Windows 로컬에서
docker compose(PostgreSQL/Redis) + 백엔드 `bootRun`(local 프로파일, JWT/DB/Redis/CORS 주입) + vite 스택을 띄우고
`PRACTICE_LIVE=1 npx playwright test practice-live`로 **2 passed (6.7s)** 를 확인했다. 익명 플레이는 실제
`GET /api/concerts`·`/{id}/seats`로 좌석을 읽어 1라운드를 클리어하고 서버 기록 POST가 없음을, 로그인 등록은
실 계정 signup/login 뒤 로컬 최고 기록을 실제 `POST /api/practice/results`로 올려 실제 랭킹 표와
`records/me`에 반영됨을 검증한다. `PRACTICE_LIVE` 미설정 시 전부 skip되어 커버리지·mock E2E·CI에는 합산하지 않는다.
이 라이브 실행은 원격/부하 검증이나 배포를 대체하지 않는다.

빠른 클릭의 [공연별 예매 안내와 연습 시계](../CONTENT_SPEC.md#qc-01-공연-예매-대기-연습)는 프런트엔드에서 처리한다. 선택한 공연과 회차는 서버 기록에 포함하지 않는다.

## GC-02 독립 보안문자 연습

[화면과 판정](../CONTENT_SPEC.md#gc-02-보안문자-연습)은 기존 엔진의 generateCaptcha, verifyCaptcha를 별도 세션에서 호출한다.
문자와 결과는 화면 메모리에서만 관리한다. 게임 모드, 시드 난수 순서, 실전 인증, 결과 제출과 랭킹 API 계약은 그대로 둔다.

## GC-03 연습 좌석 상태

[좌석 선택 연습](../CONTENT_SPEC.md#gc-03-좌석-선택-연습)의 선점은 브라우저에서 라운드별 열린 좌석을 갱신한다. 기존 좌석표 조회를 유지하며 실제 선점 요청은 보내지 않는다. 로그인 복귀의 시작 요청에만 선택 옵션을 추가하며 기존 연습 기록과 업로드 요청 형식은 유지한다.
