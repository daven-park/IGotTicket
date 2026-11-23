import { useEffect, useRef, useState } from 'react';
import {
  createRng, generateCaptcha, getRoundConfig, isBetterRecord, judgeRound, pickOpenSeats,
  verifyCaptcha, type BestRecord, type VenueId,
} from './engine';
import { readLocalRecords, saveLocalRecord } from './localRecords';
import { DEFAULT_PRACTICE_CONTENT, type PracticeContent, type PracticePoster, type PracticeSeat } from './usePracticeContent';

export type PracticePhase = 'READY' | 'CAPTCHA' | 'POSTER_PUZZLE' | 'SEAT_SELECT' | 'ROUND_CLEAR' | 'GAME_OVER';
export interface RoundTimes {
  captchaMs: number;
  puzzleMs: number;
  seatMs: number;
  totalMs: number;
}

const TIMER_INTERVAL_MS = 100;
const PUZZLE_MIN_POSITION = 25;
const PUZZLE_POSITION_RANGE = 51;
const PUZZLE_TOLERANCE = 3;
const POSTER_SEED_OFFSET = 0x504f5354;

interface GameState {
  phase: PracticePhase;
  venueId: VenueId;
  round: number;
  captcha: string;
  openSeats: number[];
  seats: PracticeSeat[] | null;
  poster: PracticePoster | null;
  puzzleTarget: number;
  startedAt: number;
  stageStartedAt: number;
  elapsedMs: number;
  captchaMs: number;
  puzzleMs: number;
  history: RoundTimes[];
  best: BestRecord | undefined;
  newRecord: boolean;
  message: string;
}

function isPlaying(phase: PracticePhase): boolean {
  return phase === 'CAPTCHA' || phase === 'POSTER_PUZZLE' || phase === 'SEAT_SELECT';
}

const INITIAL_GAME: GameState = {
  phase: 'READY', venueId: 'kspo-dome', round: 1, captcha: '', openSeats: [], seats: null, poster: null,
  puzzleTarget: PUZZLE_MIN_POSITION, startedAt: 0, stageStartedAt: 0, elapsedMs: 0,
  captchaMs: 0, puzzleMs: 0, history: [], best: undefined, newRecord: false, message: '',
};

export function usePracticeGame(seed: number | undefined) {
  const [game, setGame] = useState<GameState>(INITIAL_GAME);
  const rng = useRef(createRng(0));
  const posterRng = useRef(createRng(0));
  const content = useRef<PracticeContent>(DEFAULT_PRACTICE_CONTENT);
  const roundConfig = getRoundConfig(game.round);
  const config = { ...roundConfig, totalSeats: game.seats?.length ?? roundConfig.totalSeats };

  useEffect(() => {
    if (!isPlaying(game.phase)) return;
    const timer = window.setInterval(() => {
      const elapsedMs = performance.now() - game.startedAt;
      setGame((current) => {
        if (!isPlaying(current.phase)) return current;
        return {
          ...current, elapsedMs,
          phase: elapsedMs > config.timeLimitMs ? 'GAME_OVER' : current.phase,
        };
      });
    }, TIMER_INTERVAL_MS);
    return () => window.clearInterval(timer);
  }, [game.phase, game.startedAt, config.timeLimitMs]);

  function beginRound(round: number, previous: GameState): void {
    const roundConfig = getRoundConfig(round);
    const seats = content.current.seats?.slice(0, roundConfig.totalSeats) ?? null;
    const captcha = generateCaptcha(rng.current);
    const openSeats = pickOpenSeats(seats?.length ?? roundConfig.totalSeats, rng.current);
    const puzzleTarget = PUZZLE_MIN_POSITION + Math.floor(rng.current() * PUZZLE_POSITION_RANGE);
    const posters = content.current.posters;
    // 포스터 선택은 보안문자·열린 좌석의 seed 수열을 소비하지 않는다.
    const poster = posters.length > 0 ? posters[Math.floor(posterRng.current() * posters.length)] : null;
    const now = performance.now();
    setGame({
      ...previous, round, phase: 'CAPTCHA', captcha, openSeats, seats, poster, puzzleTarget,
      startedAt: now, stageStartedAt: now, elapsedMs: 0, captchaMs: 0, puzzleMs: 0, message: '',
    });
  }

  function start(venueId: VenueId, sourceContent?: PracticeContent): void {
    if (sourceContent) content.current = sourceContent;
    const sessionSeed = seed ?? Date.now();
    rng.current = createRng(sessionSeed);
    posterRng.current = createRng(sessionSeed ^ POSTER_SEED_OFFSET);
    const storedBest = readLocalRecords()[`basic:${venueId}`];
    const memoryBest = venueId === game.venueId ? game.best : undefined;
    const best = memoryBest && isBetterRecord(memoryBest, storedBest) ? memoryBest : storedBest;
    beginRound(1, { ...INITIAL_GAME, venueId, best });
  }

  function isWithinTime(): boolean {
    if (!isPlaying(game.phase)) return false;
    const elapsedMs = performance.now() - game.startedAt;
    if (elapsedMs <= config.timeLimitMs) return true;
    setGame({ ...game, phase: 'GAME_OVER', elapsedMs, message: '' });
    return false;
  }

  function submitCaptcha(input: string): void {
    if (game.phase !== 'CAPTCHA' || !isWithinTime()) return;
    if (!verifyCaptcha(game.captcha, input)) {
      setGame({ ...game, captcha: generateCaptcha(rng.current), message: '보안문자가 일치하지 않습니다' });
      return;
    }
    const now = performance.now();
    setGame({
      ...game, phase: 'POSTER_PUZZLE', captchaMs: now - game.startedAt,
      stageStartedAt: now, message: '',
    });
  }

  function submitPuzzle(position: number): void {
    if (game.phase !== 'POSTER_PUZZLE' || !isWithinTime()) return;
    if (Math.abs(position - game.puzzleTarget) > PUZZLE_TOLERANCE) {
      setGame({ ...game, message: '퍼즐 조각을 빈 칸에 맞춰 주세요' });
      return;
    }
    const now = performance.now();
    setGame({ ...game, phase: 'SEAT_SELECT', puzzleMs: now - game.stageStartedAt, stageStartedAt: now, message: '' });
  }

  function submitSeat(selectedSeat: number | null): void {
    if (game.phase !== 'SEAT_SELECT' || !isWithinTime()) return;
    const now = performance.now();
    const elapsedMs = now - game.startedAt;
    const result = judgeRound({ openSeats: game.openSeats, selectedSeat, elapsedMs, timeLimitMs: config.timeLimitMs });
    if (result === 'TIMEOUT') {
      setGame({ ...game, phase: 'GAME_OVER', elapsedMs });
      return;
    }
    if (result !== 'SUCCESS') {
      setGame({ ...game, message: result === 'NO_SELECTION' ? '좌석을 선택해 주세요' : '예매 가능 좌석을 선택해 주세요' });
      return;
    }
    const times: RoundTimes = {
      captchaMs: game.captchaMs, puzzleMs: game.puzzleMs,
      seatMs: now - game.stageStartedAt, totalMs: elapsedMs,
    };
    const history = [...game.history, times];
    const record: BestRecord = { round: game.round, totalMs: history.reduce((sum, entry) => sum + entry.totalMs, 0) };
    const newRecord = isBetterRecord(record, game.best);
    saveLocalRecord(`basic:${game.venueId}`, record);
    setGame({ ...game, phase: 'ROUND_CLEAR', elapsedMs, history, newRecord, best: newRecord ? record : game.best, message: '' });
  }

  function nextRound(): void {
    if (game.phase === 'ROUND_CLEAR') beginRound(game.round + 1, game);
  }

  function chooseVenue(): void {
    setGame({ ...game, phase: 'READY', message: '' });
  }

  return { game, config, start, submitCaptcha, submitPuzzle, submitSeat, nextRound, chooseVenue };
}
