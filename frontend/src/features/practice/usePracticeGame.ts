import { useEffect, useRef, useState } from 'react';
import {
  createRng, generateCaptcha, getRoundConfig, isBetterRecord, judgeRound, pickOpenSeats,
  verifyCaptcha, nextStep, SITE_PRESETS, VENUES, type FlowStep, type SiteId, type BestRecord, type VenueId,
  challengeVenueForRound, challengeTotalSeats, MIN_VENUE_SEATS, type GameMode, type RoundConfig,
} from './engine';
import { readLocalRecords, saveLocalRecord } from './localRecords';
import { DEFAULT_PRACTICE_CONTENT, type PracticeContent, type PracticePoster, type PracticeSeat, type VenueContents } from './usePracticeContent';
import { getRoundSections, visibleOpenSeats, type RoundSection } from './roundSections';

export type PracticePhase = 'READY' | FlowStep | 'ROUND_CLEAR' | 'GAME_OVER';
interface CompletedRound {
  venueId: VenueId;
  totalSeats: number;
}

export interface FailedRound {
  step: FlowStep;
  elapsedMs: number;
}

export interface RoundTimes {
  details?: CompletedRound;
  captchaMs: number;
  puzzleMs: number;
  seatMs: number;
  totalMs: number;
  dateMs: number;
  sectionMs: number;
}

const TIMER_INTERVAL_MS = 100;
const PUZZLE_MIN_POSITION = 25;
const PUZZLE_POSITION_RANGE = 51;
const PUZZLE_TOLERANCE = 3;
const POSTER_SEED_OFFSET = 0x504f5354;
export const DATE_OPTIONS = [1, 2, 3];
export function isPuzzleAligned(position: number, target: number): boolean {
  return Math.abs(position - target) <= PUZZLE_TOLERANCE;
}

const FLOW_STEPS: FlowStep[] = ['DATE_SELECT', 'CAPTCHA', 'POSTER_PUZZLE', 'SECTION_SELECT', 'SEAT_SELECT'];

interface GameState {
  phase: PracticePhase;
  mode: GameMode;
  venueId: VenueId;
  siteId: SiteId;
  round: number;
  totalSeats: number;
  captcha: string;
  openSeats: number[];
  seats: PracticeSeat[] | null;
  poster: PracticePoster | null;
  puzzleTarget: number;
  dateTarget: number;
  sections: RoundSection[];
  selectedSection: string | null;
  startedAt: number;
  stageStartedAt: number;
  elapsedMs: number;
  stageTimes: Partial<Record<FlowStep, number>>;
  history: RoundTimes[];
  failedRound?: FailedRound;
  nextRoundPreview?: RoundConfig & { venueId: VenueId };
  best: BestRecord | undefined;
  newRecord: boolean;
  message: string;
}

function isPlaying(phase: PracticePhase): phase is FlowStep {
  return FLOW_STEPS.some((step) => step === phase);
}

function endOnTimeout(game: GameState, step: FlowStep, elapsedMs: number): GameState {
  return { ...game, phase: 'GAME_OVER', elapsedMs, failedRound: { step, elapsedMs }, message: '' };
}

const INITIAL_GAME: GameState = {
  phase: 'READY', mode: 'practice', venueId: 'kspo-dome', siteId: 'basic', round: 1, totalSeats: getRoundConfig(1).totalSeats, captcha: '', openSeats: [], seats: null, poster: null,
  dateTarget: DATE_OPTIONS[0], sections: [], selectedSection: null,
  puzzleTarget: PUZZLE_MIN_POSITION, startedAt: 0, stageStartedAt: 0, elapsedMs: 0,
  stageTimes: {}, history: [], best: undefined, newRecord: false, message: '',
};

interface StartOptions {
  venueId: VenueId;
  siteId: SiteId;
  mode: GameMode;
  competition?: boolean;
  sourceContent?: PracticeContent;
  byVenue?: VenueContents;
}

function recordKey(mode: GameMode, siteId: SiteId, venueId: VenueId): string {
  return mode === 'challenge' ? `challenge:${siteId}` : `${siteId}:${venueId}`;
}

export function usePracticeGame(seed: number | undefined) {
  const [game, setGame] = useState<GameState>(INITIAL_GAME);
  const competition = useRef(false);
  const pendingClaim = useRef(false);
  // A second click can arrive before React renders the new inventory.
  const submittedInventory = useRef<number[] | null>(null);
  const rng = useRef(createRng(0));
  const posterRng = useRef(createRng(0));
  const content = useRef<PracticeContent>(DEFAULT_PRACTICE_CONTENT);
  const venueContents = useRef<VenueContents>({});
  const roundConfig = getRoundConfig(game.round);
  const config = { ...roundConfig, totalSeats: game.totalSeats };

  useEffect(() => {
    if (!isPlaying(game.phase)) return;
    const timer = window.setInterval(() => {
      const elapsedMs = performance.now() - game.startedAt;
      setGame((current) => {
        if (!isPlaying(current.phase)) return current;
        return elapsedMs > config.timeLimitMs
          ? endOnTimeout(current, current.phase, elapsedMs)
          : { ...current, elapsedMs };
      });
    }, TIMER_INTERVAL_MS);
    return () => window.clearInterval(timer);
  }, [game.phase, game.startedAt, config.timeLimitMs]);

  function roundSetup(round: number, previous: GameState) {
    const roundConfig = getRoundConfig(round);
    const flow = SITE_PRESETS.find((preset) => preset.id === previous.siteId)!;
    const venueId = previous.mode === 'challenge' ? challengeVenueForRound(round) : previous.venueId;
    const roundContent = previous.mode === 'challenge' ? venueContents.current[venueId] ?? DEFAULT_PRACTICE_CONTENT : content.current;
    const venue = VENUES.find((entry) => entry.id === venueId)!;
    const source = roundContent.seats;
    const challenge = previous.mode === 'challenge';
    const minimum = challenge ? MIN_VENUE_SEATS : roundConfig.totalSeats;
    let seats = source && source.length >= minimum ? source : null;
    if (!challenge && seats && seats.length > minimum) {
      // Keep the original seat labels and sample across sections without consuming the game RNG.
      const ordered = seats;
      seats = Array.from({ length: minimum }, (_, index) =>
        ordered[Math.round(index * (ordered.length - 1) / (minimum - 1))]);
    }
    const totalSeats = challenge ? seats?.length ?? challengeTotalSeats(round, venue) : roundConfig.totalSeats;
    return { config: { ...roundConfig, totalSeats, venueId }, venue, seats, posters: roundContent.posters, flow };
  }

  function beginRound(round: number, previous: GameState): void {
    const { config, venue, seats, posters, flow } = roundSetup(round, previous);
    const { venueId, totalSeats } = config;
    const captcha = generateCaptcha(rng.current);
    const openSeats = pickOpenSeats(totalSeats, rng.current);
    pendingClaim.current = competition.current && openSeats.length > 1;
    const puzzleTarget = PUZZLE_MIN_POSITION + Math.floor(rng.current() * PUZZLE_POSITION_RANGE);
    const dateTarget = flow.steps.includes('DATE_SELECT') ? DATE_OPTIONS[Math.floor(rng.current() * DATE_OPTIONS.length)] : DATE_OPTIONS[0];
    const sections = getRoundSections(venue, seats, totalSeats, openSeats);
    // 포스터 선택은 보안문자·열린 좌석의 seed 수열을 소비하지 않는다.
    const poster = posters.length > 0 ? posters[Math.floor(posterRng.current() * posters.length)] : null;
    const now = performance.now();
    setGame({
      ...previous, venueId, totalSeats, round, phase: nextStep(flow.steps, null)!, captcha, openSeats, seats, poster, puzzleTarget,
      dateTarget, sections, selectedSection: null,
      startedAt: now, stageStartedAt: now, elapsedMs: 0, stageTimes: {}, nextRoundPreview: undefined, message: '',
    });
  }

  function start({ venueId, siteId, mode, sourceContent, byVenue, competition: enabled }: StartOptions): void {
    competition.current = mode === 'practice' && enabled === true;
    if (sourceContent) content.current = sourceContent;
    if (byVenue) venueContents.current = byVenue;
    const sessionSeed = seed ?? Date.now();
    rng.current = createRng(sessionSeed);
    posterRng.current = createRng(sessionSeed ^ POSTER_SEED_OFFSET);
    const key = recordKey(mode, siteId, venueId);
    const storedBest = readLocalRecords()[key];
    const memoryBest = key === recordKey(game.mode, game.siteId, game.venueId) ? game.best : undefined;
    const best = memoryBest && isBetterRecord(memoryBest, storedBest) ? memoryBest : storedBest;
    beginRound(1, { ...INITIAL_GAME, mode, venueId, siteId, best });
  }

  function advanceStep(now: number): GameState {
    if (!isPlaying(game.phase)) return game;
    const flow = SITE_PRESETS.find((preset) => preset.id === game.siteId)!;
    return {
      ...game, phase: nextStep(flow.steps, game.phase) ?? 'ROUND_CLEAR', stageStartedAt: now, message: '',
      stageTimes: { ...game.stageTimes, [game.phase]: (game.stageTimes[game.phase] ?? 0) + (now - game.stageStartedAt) },
    };
  }

  function isWithinTime(): boolean {
    if (!isPlaying(game.phase)) return false;
    const elapsedMs = performance.now() - game.startedAt;
    if (elapsedMs <= config.timeLimitMs) return true;
    setGame(endOnTimeout(game, game.phase, elapsedMs));
    return false;
  }

  function submitCaptcha(input: string): void {
    if (game.phase !== 'CAPTCHA' || !isWithinTime()) return;
    if (!verifyCaptcha(game.captcha, input)) {
      setGame({ ...game, captcha: generateCaptcha(rng.current), message: '보안문자가 일치하지 않습니다' });
      return;
    }
    setGame(advanceStep(performance.now()));
  }

  function submitPuzzle(position: number): void {
    if (game.phase !== 'POSTER_PUZZLE' || !isWithinTime()) return;
    if (!isPuzzleAligned(position, game.puzzleTarget)) {
      setGame({ ...game, message: '퍼즐 조각을 빈 칸에 맞춰 주세요' });
      return;
    }
    setGame(advanceStep(performance.now()));
  }

  function submitDate(date: number | null): void {
    if (game.phase !== 'DATE_SELECT' || !isWithinTime()) return;
    if (date !== game.dateTarget) {
      setGame({ ...game, message: '회차를 다시 확인해 주세요' });
      return;
    }
    setGame(advanceStep(performance.now()));
  }

  function submitSection(sectionId: string | null): void {
    if (game.phase !== 'SECTION_SELECT' || !isWithinTime()) return;
    const section = game.sections.find((entry) => entry.id === sectionId);
    if (!section || section.openCount === 0) {
      setGame({ ...game, message: '구역을 선택해 주세요' });
      return;
    }
    setGame({ ...advanceStep(performance.now()), selectedSection: sectionId });
  }

  function backToSections(): void {
    if (game.mode !== 'practice' || game.phase !== 'SEAT_SELECT' || game.selectedSection === null || !isWithinTime()) return;
    setGame({ ...advanceStep(performance.now()), phase: 'SECTION_SELECT', selectedSection: null });
  }

  function submitSeat(selectedSeat: number | null): void {
    if (game.phase !== 'SEAT_SELECT' || submittedInventory.current === game.openSeats || !isWithinTime()) return;
    const now = performance.now();
    const elapsedMs = now - game.startedAt;
    const venue = VENUES.find((item) => item.id === game.venueId)!;
    const openInSection = visibleOpenSeats(venue, game.seats, game.totalSeats, game.openSeats, game.selectedSection);
    const result = judgeRound({ openSeats: openInSection, selectedSeat, elapsedMs, timeLimitMs: config.timeLimitMs });
    if (result === 'TIMEOUT') {
      setGame(endOnTimeout(game, game.phase, elapsedMs));
      return;
    }
    if (result !== 'SUCCESS') {
      setGame({ ...game, message: result === 'NO_SELECTION' ? '좌석을 선택해 주세요' : '예매 가능 좌석을 선택해 주세요' });
      return;
    }
    submittedInventory.current = game.openSeats;
    if (pendingClaim.current) {
      pendingClaim.current = false;
      const openSeats = game.openSeats.filter((seat) => seat !== selectedSeat);
      const sections = getRoundSections(venue, game.seats, game.totalSeats, openSeats);
      const empty = openInSection.length === 1;
      const next = empty ? { ...advanceStep(now), phase: 'SECTION_SELECT' as const, selectedSection: null } : game;
      setGame({ ...next, openSeats, sections, message: empty
        ? '다른 사람이 먼저 선점했습니다. 다른 구역을 선택해 주세요.'
        : '다른 사람이 먼저 선점했습니다. 다른 좌석을 선택해 주세요.' });
      return;
    }
    const times: RoundTimes = {
      details: { venueId: game.venueId, totalSeats: game.totalSeats },
      captchaMs: game.stageTimes.CAPTCHA ?? 0, puzzleMs: game.stageTimes.POSTER_PUZZLE ?? 0,
      dateMs: game.stageTimes.DATE_SELECT ?? 0, sectionMs: game.stageTimes.SECTION_SELECT ?? 0,
      seatMs: (game.stageTimes.SEAT_SELECT ?? 0) + (now - game.stageStartedAt), totalMs: elapsedMs,
    };
    const history = [...game.history, times];
    const record: BestRecord = { round: game.round, totalMs: history.reduce((sum, entry) => sum + entry.totalMs, 0) };
    const newRecord = isBetterRecord(record, game.best);
    saveLocalRecord(recordKey(game.mode, game.siteId, game.venueId), record);
    setGame({ ...advanceStep(now), elapsedMs, history, nextRoundPreview: roundSetup(game.round + 1, game).config, newRecord, best: newRecord ? record : game.best });
  }

  function nextRound(): void {
    if (game.phase === 'ROUND_CLEAR') beginRound(game.round + 1, game);
  }

  function chooseVenue(): void {
    setGame({ ...game, phase: 'READY', failedRound: undefined, message: '' });
  }

  return { game, config, start, submitCaptcha, submitPuzzle, submitDate, submitSection, submitSeat, backToSections, nextRound, chooseVenue };
}
