export const CAPTCHA_LENGTH = 6;
export const MIN_OPEN_SEATS = 1;
export const MAX_OPEN_SEATS = 4;
export const BEST_RECORD_KEY = 'ticketvault-practice-best';
export const CHALLENGE_VENUE_ROUNDS = 2;

const CAPTCHA_ALPHABET = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ';
const SEATS_PER_ROUND = 1_000;
export const MAX_ROUND_SEATS = 6_000;
const INITIAL_TIME_LIMIT_MS = 20_000;
const TIME_DECREASE_PER_ROUND_MS = 2_000;
const MIN_TIME_LIMIT_MS = 8_000;
const RNG_MULTIPLIER = 1_664_525;
const RNG_INCREMENT = 1_013_904_223;
const UINT32_RANGE = 2 ** 32;

export type Rng = () => number;
export type VenueId = 'kspo-dome' | 'gocheok-skydome' | 'olympic-hall';

export interface VenueSection {
  id: string;
  label: string;
  weight: number;
}

export interface Venue {
  id: VenueId;
  name: string;
  capacity: number;
  sections: VenueSection[];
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
export type FlowStep = 'DATE_SELECT' | 'CAPTCHA' | 'POSTER_PUZZLE' | 'SECTION_SELECT' | 'SEAT_SELECT';
export type SiteId = 'basic' | 'nol' | 'interpark' | 'melon' | 'yes24';
export type GameMode = 'practice' | 'challenge';

export interface SitePreset {
  id: SiteId;
  name: string;
  steps: FlowStep[];
  verified: boolean;
}

export interface BestRecord {
  round: number;
  totalMs: number;
}

export const VENUES: Venue[] = [
  // 실제 좌석 구조를 읽기 전 사용하는 게임 기본 배분이다.
  {
    id: 'kspo-dome',
    name: 'KSPO DOME',
    capacity: 15_000,
    sections: [
      { id: 'FLOOR', label: '플로어', weight: 3 },
      { id: '1F', label: '1층', weight: 4 },
      { id: '2F', label: '2층', weight: 3 },
    ],
  },
  {
    id: 'gocheok-skydome',
    name: '고척스카이돔',
    capacity: 17_000,
    sections: [
      { id: 'FLOOR', label: '플로어', weight: 4 },
      { id: 'LOWER', label: '하단 관람석', weight: 3 },
      { id: 'UPPER', label: '상단 관람석', weight: 3 },
    ],
  },
  {
    id: 'olympic-hall',
    name: '올림픽홀',
    capacity: 3_000,
    sections: [
      { id: 'FLOOR', label: '플로어', weight: 2 },
      { id: '1F', label: '1층', weight: 1 },
      { id: '2F', label: '2층', weight: 1 },
    ],
  },
];

export const MIN_VENUE_SEATS = Math.min(...VENUES.map((venue) => venue.capacity));

export const SITE_PRESETS: SitePreset[] = [
  {
    id: 'basic',
    name: '기본 연습',
    steps: ['CAPTCHA', 'POSTER_PUZZLE', 'SEAT_SELECT'],
    verified: false,
  },
  {
    id: 'nol',
    name: 'NOL티켓',
    steps: ['DATE_SELECT', 'CAPTCHA', 'POSTER_PUZZLE', 'SECTION_SELECT', 'SEAT_SELECT'],
    verified: true,
  },
  {
    id: 'interpark',
    name: '인터파크 티켓',
    steps: ['DATE_SELECT', 'CAPTCHA', 'POSTER_PUZZLE', 'SECTION_SELECT', 'SEAT_SELECT'],
    verified: true,
  },
  {
    id: 'melon',
    name: '멜론티켓',
    steps: ['DATE_SELECT', 'CAPTCHA', 'POSTER_PUZZLE', 'SEAT_SELECT'],
    verified: true,
  },
  {
    id: 'yes24',
    name: 'YES24 티켓',
    steps: ['DATE_SELECT', 'CAPTCHA', 'POSTER_PUZZLE', 'SECTION_SELECT', 'SEAT_SELECT'],
    verified: true,
  },
];

export const CHALLENGE_VENUE_ORDER: VenueId[] = [
  'olympic-hall',
  'kspo-dome',
  'gocheok-skydome',
];

export function createRng(seed: number): Rng {
  let state = seed >>> 0;
  return (): number => {
    state = (Math.imul(state, RNG_MULTIPLIER) + RNG_INCREMENT) >>> 0;
    return state / UINT32_RANGE;
  };
}

export function generateCaptcha(rng: Rng): string {
  let captcha = '';
  for (let index = 0; index < CAPTCHA_LENGTH; index++) {
    const letterIndex = Math.floor(rng() * CAPTCHA_ALPHABET.length);
    captcha += CAPTCHA_ALPHABET[letterIndex];
  }
  return captcha;
}

export function verifyCaptcha(expected: string, input: string): boolean {
  return expected.trim().toUpperCase() === input.trim().toUpperCase();
}

function assertValidRound(round: number): void {
  if (!Number.isInteger(round) || round < 1) {
    throw new RangeError('round must be a positive integer');
  }
}

export function getRoundConfig(round: number): RoundConfig {
  assertValidRound(round);
  return {
    round,
    totalSeats: Math.min(MIN_VENUE_SEATS + SEATS_PER_ROUND * (round - 1), MAX_ROUND_SEATS),
    timeLimitMs: Math.max(
      INITIAL_TIME_LIMIT_MS - TIME_DECREASE_PER_ROUND_MS * (round - 1),
      MIN_TIME_LIMIT_MS,
    ),
  };
}

export function allocateSeats(venue: Venue, totalSeats: number): SectionAllocation[] {
  const totalWeight = venue.sections.reduce((sum, section) => sum + section.weight, 0);
  const quotas = venue.sections.map((section, index) => {
    const exactCount = (totalSeats * section.weight) / totalWeight;
    return { index, count: Math.floor(exactCount), remainder: exactCount % 1 };
  });
  const allocations = quotas.map(({ count }, index) => ({
    sectionId: venue.sections[index].id,
    count,
  }));
  const remainingSeats = totalSeats - quotas.reduce((sum, quota) => sum + quota.count, 0);
  const remainderOrder = [...quotas].sort(
    (left, right) => right.remainder - left.remainder || left.index - right.index,
  );
  for (let index = 0; index < remainingSeats; index++) {
    allocations[remainderOrder[index].index].count++;
  }
  return allocations;
}

export function pickOpenSeats(totalSeats: number, rng: Rng): number[] {
  const countRange = MAX_OPEN_SEATS - MIN_OPEN_SEATS + 1;
  const openCount = Math.min(totalSeats, MIN_OPEN_SEATS + Math.floor(rng() * countRange));
  const availableSeats = Array.from({ length: totalSeats }, (_, index) => index);
  const openSeats: number[] = [];
  for (let index = 0; index < openCount; index++) {
    const seatIndex = Math.floor(rng() * availableSeats.length);
    const [selectedSeat] = availableSeats.splice(seatIndex, 1);
    openSeats.push(selectedSeat);
  }
  return openSeats.sort((left, right) => left - right);
}

export function judgeRound(input: {
  openSeats: number[];
  selectedSeat: number | null;
  elapsedMs: number;
  timeLimitMs: number;
}): RoundResult {
  if (input.elapsedMs > input.timeLimitMs) return 'TIMEOUT';
  if (input.selectedSeat === null) return 'NO_SELECTION';
  if (!input.openSeats.includes(input.selectedSeat)) return 'INVALID_SEAT';
  return 'SUCCESS';
}

export function isBetterRecord(next: BestRecord, current: BestRecord | undefined): boolean {
  if (current === undefined) return true;
  if (next.round !== current.round) return next.round > current.round;
  return next.totalMs < current.totalMs;
}

export function isValidFlow(steps: FlowStep[]): boolean {
  if (new Set(steps).size !== steps.length) return false;
  const requiredSteps: FlowStep[] = ['CAPTCHA', 'POSTER_PUZZLE', 'SEAT_SELECT'];
  if (!requiredSteps.every((step) => steps.includes(step))) return false;
  if (steps.indexOf('POSTER_PUZZLE') !== steps.indexOf('CAPTCHA') + 1) return false;
  const sectionIndex = steps.indexOf('SECTION_SELECT');
  return sectionIndex === -1 || sectionIndex < steps.indexOf('SEAT_SELECT');
}

export function nextStep(steps: FlowStep[], current: FlowStep | null): FlowStep | null {
  if (current === null) return steps[0] ?? null;
  const currentIndex = steps.indexOf(current);
  if (currentIndex === -1) return null;
  return steps[currentIndex + 1] ?? null;
}

export function challengeVenueForRound(round: number): VenueId {
  assertValidRound(round);
  const venueIndex = Math.floor((round - 1) / CHALLENGE_VENUE_ROUNDS);
  return CHALLENGE_VENUE_ORDER[Math.min(venueIndex, CHALLENGE_VENUE_ORDER.length - 1)];
}

export function challengeTotalSeats(round: number, venue: Venue): number {
  assertValidRound(round);
  return venue.capacity;
}
