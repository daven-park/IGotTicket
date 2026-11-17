# Practice 서비스 (티켓팅 연습 게임)

> 요구사항과 수락 기준: [콘텐츠 명세 PRAC](../CONTENT_SPEC.md#prac--티켓팅-연습-게임). backend API는 없다.

## 모듈 계약

순수 로직은 `frontend/src/features/practice/engine.ts` 한 파일에 둔다. 화면 컴포넌트는 이 모듈만 사용하고,
`Math.random`을 직접 호출하지 않는다. 시간은 화면 쪽에서 `performance.now()`로 잰다.

```typescript
export const CAPTCHA_LENGTH = 6;
export const MIN_OPEN_SEATS = 1;
export const MAX_OPEN_SEATS = 4;
export const BEST_RECORD_KEY = 'ticketvault-practice-best';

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
  sections: VenueSection[]; // 실제 구조를 단순화한 구역. 실좌석 배치도가 아니다
}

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

export type FlowStep = 'DATE_SELECT' | 'CAPTCHA' | 'SECTION_SELECT' | 'SEAT_SELECT';
export type SiteId = 'basic' | 'nol' | 'interpark' | 'melon' | 'yes24';

export interface SitePreset {
  id: SiteId;
  name: string;        // 화면 표시명
  steps: FlowStep[];   // 라운드 안의 단계 순서 (PRAC-12)
  verified: boolean;   // 실제 사이트 순서를 사용자가 확인했는가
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

rng 소비 순서: 라운드마다 `generateCaptcha` → `pickOpenSeats` → (흐름에 DATE_SELECT가 있으면) 안내 회차 선택. 보안문자 오답으로 다시 만들 때도 같은 rng를 쓴다.

## 화면 계약 (E2E가 의존하는 부분)

| 요소 | 선택 방법 |
| --- | --- |
| 흐름 선택 | `getByRole('radio', { name: <흐름 이름> })` (예: `기본 연습`, `NOL티켓`) |
| 공연장 선택 | `getByRole('radio', { name: <공연장 이름> })` |
| 회차 / 구역 (PRAC-13, 14) | `getByRole('radio', { name: /회차/ })`, `getByRole('button', { name: /잔여 \d+석/ })` |
| 시작 | `getByRole('button', { name: '연습 시작' })` |
| 보안문자 | `getByTestId('practice-captcha')`. seed 모드에서만 `data-code`를 노출한다 |
| 보안문자 입력 | `getByLabel('보안문자 입력')`, `getByRole('button', { name: '입력 완료' })` |
| 라운드/좌석 수 | `getByTestId('practice-round')` 텍스트에 `라운드 N`과 `N,NNN석` |
| 예매 가능 좌석 | `getByRole('button', { name: /^예매 가능 좌석 / })` |
| 단계 확인 | 마지막 단계는 `getByRole('button', { name: '예매하기' })`, 그 앞은 `'다음'`. 보안문자는 항상 `'입력 완료'` |
| 클리어 / 다음 | 텍스트 `라운드 N 성공`, `getByRole('button', { name: '다음 라운드' })` |
| 종료 | 텍스트 `게임 종료`, `최고 기록` |
| 결과 동작 (PRAC-11) | `getByRole('button', { name: '다시 하기' })`, `getByRole('button', { name: '공연장 바꾸기' })` |

---

## 구현 내역

| 기능 | 구현 방식 | 파일 위치 | 비고 |
|------|----------|----------|------|
| (미구현) | | | 테스트 선작성: `frontend/e2e/practice-engine.spec.ts`, `frontend/e2e/practice-game.spec.ts` |
