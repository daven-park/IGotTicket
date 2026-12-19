import { act, cleanup, renderHook } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { BEST_RECORD_KEY, SITE_PRESETS, type SiteId } from './engine';
import { usePracticeGame } from './usePracticeGame';

let now = 0;
beforeEach(() => { localStorage.clear(); now = 0; vi.useFakeTimers(); vi.spyOn(performance, 'now').mockImplementation(() => now); });
afterEach(() => { cleanup(); vi.useRealTimers(); });
type Controller = ReturnType<typeof usePracticeGame>;
function clearRound(current: () => Controller): void {
  while (!['ROUND_CLEAR', 'GAME_OVER'].includes(current().game.phase)) {
    now += 100;
    const { game } = current();
    act(() => {
      if (game.phase === 'DATE_SELECT') current().submitDate(game.dateTarget);
      if (game.phase === 'CAPTCHA') current().submitCaptcha(game.captcha.toLowerCase());
      if (game.phase === 'POSTER_PUZZLE') current().submitPuzzle(game.puzzleTarget + 3);
      if (game.phase === 'SECTION_SELECT') current().submitSection(game.sections.find((section) => section.openCount > 0)!.id);
      if (game.phase === 'SEAT_SELECT') current().submitSeat(game.openSeats[0]);
    });
  }
}

describe('PRAC-02~09·12~14·17 상태 머신과 타이머', () => {
  it.each(SITE_PRESETS)('흐름_$id_구간기록과다음라운드', ({ id }) => {
    // Given
    const { result } = renderHook(() => usePracticeGame(42));
    act(() => result.current.start({ venueId: 'kspo-dome', siteId: id, mode: 'practice' }));
    // When
    clearRound(() => result.current);
    // Then
    expect(result.current.game.phase).toBe('ROUND_CLEAR');
    expect(result.current.game.history[0].totalMs).toBe(SITE_PRESETS.find((preset) => preset.id === id)!.steps.length * 100);
    expect(result.current.game.history[0].captchaMs).toBe(100);
    expect(result.current.game.best?.round).toBe(1);
    expect(JSON.parse(localStorage.getItem(BEST_RECORD_KEY)!)[`${id}:kspo-dome`].round).toBe(1);
    now += 50000;
    act(() => vi.advanceTimersByTime(50000));
    expect(result.current.game.phase).toBe('ROUND_CLEAR');
    act(() => result.current.nextRound());
    expect(result.current.game.round).toBe(2);
    expect(result.current.game.elapsedMs).toBe(0);
    expect(result.current.game.history).toHaveLength(1);
  });

  it('제출_다른단계와오답_단계유지및재시도', () => {
    // Given
    const { result } = renderHook(() => usePracticeGame(1));
    act(() => { result.current.submitCaptcha('x'); result.current.submitDate(null); result.current.submitPuzzle(0); result.current.submitSection(null); result.current.submitSeat(null); result.current.nextRound(); });
    expect(result.current.game.phase).toBe('READY');
    act(() => result.current.start({ venueId: 'kspo-dome', siteId: 'nol', mode: 'practice' }));
    // When / Then
    act(() => result.current.submitDate(null));
    expect(result.current.game.message).toContain('회차');
    act(() => result.current.submitDate(result.current.game.dateTarget));
    const previousCode = result.current.game.captcha;
    act(() => result.current.submitCaptcha('wrong'));
    expect(result.current.game.captcha).not.toBe(previousCode);
    expect(result.current.game.message).toContain('일치하지');
    act(() => result.current.submitCaptcha(result.current.game.captcha));
    act(() => result.current.submitPuzzle(0));
    expect(result.current.game.message).toContain('퍼즐');
    act(() => result.current.submitPuzzle(result.current.game.puzzleTarget));
    act(() => result.current.submitSection(null));
    expect(result.current.game.message).toContain('구역');
    const closedSection = result.current.game.sections.find((section) => section.openCount === 0);
    if (closedSection) { act(() => result.current.submitSection(closedSection.id)); expect(result.current.game.phase).toBe('SECTION_SELECT'); }
    act(() => result.current.submitSection(result.current.game.sections.find((section) => section.openCount > 0)!.id));
    act(() => result.current.submitSeat(null));
    expect(result.current.game.message).toBe('좌석을 선택해 주세요');
    act(() => result.current.submitSeat(-1));
    expect(result.current.game.message).toBe('예매 가능 좌석을 선택해 주세요');
    act(() => result.current.submitSeat(result.current.game.openSeats[0]));
    expect(result.current.game.phase).toBe('ROUND_CLEAR');
    act(() => result.current.chooseVenue());
    expect(result.current.game.phase).toBe('READY');
  });

  it.each(['DATE_SELECT', 'CAPTCHA', 'POSTER_PUZZLE', 'SECTION_SELECT', 'SEAT_SELECT'] as const)('시간초과_%s_제출즉시종료', (phase) => {
    // Given
    const { result } = renderHook(() => usePracticeGame(5));
    act(() => result.current.start({ venueId: 'kspo-dome', siteId: 'nol', mode: 'practice' }));
    for (const step of ['DATE_SELECT', 'CAPTCHA', 'POSTER_PUZZLE', 'SECTION_SELECT'] as const) {
      if (result.current.game.phase === phase) break;
      act(() => {
        if (step === 'DATE_SELECT') result.current.submitDate(result.current.game.dateTarget);
        if (step === 'CAPTCHA') result.current.submitCaptcha(result.current.game.captcha);
        if (step === 'POSTER_PUZZLE') result.current.submitPuzzle(result.current.game.puzzleTarget);
        if (step === 'SECTION_SELECT') result.current.submitSection(result.current.game.sections.find((section) => section.openCount > 0)!.id);
      });
    }
    // When
    now = 20001;
    act(() => {
      if (phase === 'DATE_SELECT') result.current.submitDate(1);
      if (phase === 'CAPTCHA') result.current.submitCaptcha('x');
      if (phase === 'POSTER_PUZZLE') result.current.submitPuzzle(0);
      if (phase === 'SECTION_SELECT') result.current.submitSection(null);
      if (phase === 'SEAT_SELECT') result.current.submitSeat(null);
    });
    // Then
    expect(result.current.game.phase).toBe('GAME_OVER');
    expect(result.current.game.history).toEqual([]);
  });

  it('타이머_제한시간경계_초과후종료및정리', () => {
    // Given
    const { result, unmount } = renderHook(() => usePracticeGame(undefined));
    act(() => result.current.start({ venueId: 'kspo-dome', siteId: 'basic', mode: 'practice' }));
    // When / Then
    now = 20000;
    act(() => vi.advanceTimersByTime(100));
    expect(result.current.game.phase).toBe('CAPTCHA');
    expect(result.current.game.elapsedMs).toBe(20000);
    now++;
    act(() => vi.advanceTimersByTime(100));
    expect(result.current.game.phase).toBe('GAME_OVER');
    expect(vi.getTimerCount()).toBe(0);
    unmount();
  });

  it('좌석제출_검사도중마감통과_최종판정에서시간초과', () => {
    // Given
    const { result } = renderHook(() => usePracticeGame(42));
    act(() => result.current.start({ venueId: 'kspo-dome', siteId: 'basic', mode: 'practice' }));
    act(() => result.current.submitCaptcha(result.current.game.captcha));
    act(() => result.current.submitPuzzle(result.current.game.puzzleTarget));
    vi.mocked(performance.now).mockReturnValueOnce(20000).mockReturnValueOnce(20001);
    // When
    act(() => result.current.submitSeat(result.current.game.openSeats[0]));
    // Then
    expect(result.current.game.phase).toBe('GAME_OVER');
    expect(result.current.game.elapsedMs).toBe(20001);
    expect(result.current.game.history).toEqual([]);
    expect(localStorage.getItem(BEST_RECORD_KEY)).toBeNull();
  });

  it('기록_재시작과조건변경_최고기록보존', () => {
    // Given
    const { result } = renderHook(() => usePracticeGame(42));
    const start = (siteId: SiteId = 'basic') => act(() => result.current.start({ venueId: 'kspo-dome', siteId, mode: 'practice' }));
    start(); clearRound(() => result.current);
    const best = result.current.game.best;
    localStorage.clear();
    // When
    start();
    expect(result.current.game.best).toEqual(best);
    now += 500;
    clearRound(() => result.current);
    // Then
    expect(result.current.game.newRecord).toBe(false);
    expect(result.current.game.best).toEqual(best);
    start('melon');
    expect(result.current.game.best).toBeUndefined();
  });

  it('콘텐츠_실제좌석과포스터_흐름별범위및챌린지전환', () => {
    // Given
    const seats = Array.from({ length: 4100 }, (_, id) => ({ id, section: 'A', row: '1', number: id + 1, grade: 'VIP' as const }));
    const content = { seats, posters: [{ imageUrl: '/poster.png', title: '포스터' }] };
    const { result } = renderHook(() => usePracticeGame(42));
    // When / Then
    act(() => result.current.start({ venueId: 'kspo-dome', siteId: 'basic', mode: 'practice', sourceContent: content }));
    expect(result.current.game.seats).toHaveLength(3000);
    expect(result.current.game.seats?.[2999].id).toBe(4099);
    expect(new Set(result.current.game.seats?.map((seat) => seat.id)).size).toBe(3000);
    expect(result.current.game.poster).toEqual(content.posters[0]);
    act(() => result.current.start({ venueId: 'kspo-dome', siteId: 'nol', mode: 'practice', sourceContent: content }));
    expect(result.current.game.seats).toHaveLength(3000);
    act(() => result.current.start({ venueId: 'olympic-hall', siteId: 'basic', mode: 'challenge', byVenue: { 'olympic-hall': content } }));
    expect(result.current.game.totalSeats).toBe(4100);
    clearRound(() => result.current);
    expect(JSON.parse(localStorage.getItem(BEST_RECORD_KEY)!)['challenge:basic'].round).toBe(1);
    act(() => result.current.nextRound()); clearRound(() => result.current);
    act(() => result.current.nextRound());
    expect(result.current.game.venueId).toBe('kspo-dome');
    expect(result.current.game.seats).toBeNull();
    expect(result.current.game.poster).toBeNull();
  });
});

it('PRAC-06 small concert maps never shrink rounds or previews', () => {
  const seats = Array.from({ length: 6 }, (_, id) => ({ id, section: 'A', row: '1', number: id + 1, grade: 'VIP' as const }));
  const sourceContent = { seats, posters: [{ imageUrl: '/poster.png', title: '포스터' }] };
  const { result } = renderHook(() => usePracticeGame(42));
  for (const { id } of SITE_PRESETS) {
    act(() => result.current.start({ venueId: 'kspo-dome', siteId: id, mode: 'practice', sourceContent }));
    for (const total of [3000, 4000, 5000, 6000, 6000]) {
      const { game, config } = result.current;
      expect(config.totalSeats).toBe(total);
      expect(game.seats).toBeNull();
      expect(game.poster).toEqual(sourceContent.posters[0]);
      expect(game.openSeats.length).toBeGreaterThanOrEqual(1);
      expect(game.openSeats.length).toBeLessThanOrEqual(4);
      expect(new Set(game.openSeats).size).toBe(game.openSeats.length);
      expect(game.openSeats.every((seat) => seat >= 0 && seat < total)).toBe(true);
      clearRound(() => result.current);
      expect(result.current.game.history[game.round - 1].details?.totalSeats).toBe(total);
      expect(result.current.game.nextRoundPreview?.totalSeats).toBe(Math.min(total + 1000, 6000));
      act(() => result.current.nextRound());
    }
  }
  act(() => result.current.start({ venueId: 'olympic-hall', siteId: 'basic', mode: 'challenge',
    byVenue: { 'olympic-hall': sourceContent, 'kspo-dome': sourceContent } }));
  for (const total of [3000, 3000, 15000]) {
    expect(result.current.game.totalSeats).toBe(total);
    clearRound(() => result.current);
    act(() => result.current.nextRound());
  }
});

function reachSeats(result: { current: Controller }) {
  if (result.current.game.phase === 'DATE_SELECT') act(() => result.current.submitDate(result.current.game.dateTarget));
  act(() => result.current.submitCaptcha(result.current.game.captcha));
  act(() => result.current.submitPuzzle(result.current.game.puzzleTarget));
}

function seatRound(seed: number, siteId: SiteId = 'nol', competition = true, mode: 'practice' | 'challenge' = 'practice') {
  const { result } = renderHook(() => usePracticeGame(seed));
  act(() => result.current.start({ venueId: 'kspo-dome', siteId, mode, competition }));
  reachSeats(result);
  return result;
}

it('GC-03 잔여 구역 탐색', () => {
  const result = seatRound(3, 'nol', false);
  act(() => result.current.backToSections());
  const original = result.current.game.openSeats;
  now = 100;
  act(() => result.current.submitSection('FLOOR'));
  now = 300;
  act(() => result.current.backToSections());
  expect(result.current.game).toMatchObject({ phase: 'SECTION_SELECT', selectedSection: null, openSeats: original });
  now = 600;
  act(() => result.current.submitSection('1F'));
  now = 1000;
  act(() => result.current.submitSeat(1165));
  expect(result.current.game.history[0]).toMatchObject({ sectionMs: 400, seatMs: 600, totalMs: 1000 });
});

it('GC-03 선점 후 재선택', () => {
  const result = seatRound(3);
  act(() => result.current.submitSection('FLOOR'));
  for (const seat of [null, -1, 1165]) {
    act(() => result.current.submitSeat(seat));
    expect(result.current.game).toMatchObject({ phase: 'SEAT_SELECT', openSeats: [101, 1165, 2262] });
  }
  now = 100;
  act(() => result.current.submitSeat(101));
  expect(result.current.game).toMatchObject({ phase: 'SECTION_SELECT', openSeats: [1165, 2262], selectedSection: null, history: [] });
  expect(result.current.game.sections[0].openCount).toBe(0);
  expect(result.current.game.message).toContain('선점');
  act(() => result.current.submitSection('1F'));
  now = 300;
  act(() => result.current.submitSeat(1165));
  act(() => result.current.submitSeat(1165));
  expect(result.current.game.history).toHaveLength(1);
  expect(result.current.game.history[0].seatMs).toBe(300);
  expect(JSON.parse(localStorage.getItem(BEST_RECORD_KEY)!)['nol:kspo-dome']).toEqual({ round: 1, totalMs: 300 });

  const source = renderHook(() => usePracticeGame(3)).result;
  const seats = Array.from({ length: 3000 }, (_, i) => ({
    id: i + 1, section: i === 101 ? 'A' : 'B', row: '1', number: i + 1, grade: 'R' as const,
  }));
  act(() => source.current.start({ venueId: 'kspo-dome', siteId: 'nol', mode: 'practice', competition: true,
    sourceContent: { seats, posters: [] } }));
  reachSeats(source);
  act(() => source.current.submitSection('A'));
  act(() => {
    source.current.submitSeat(101);
    source.current.submitSeat(101);
  });
  expect(source.current.game.phase).toBe('SECTION_SELECT');
  expect(source.current.game.sections).toEqual([
    { id: 'B', label: 'B', openCount: 2 }, { id: 'A', label: 'A', openCount: 0 },
  ]);

  const same = seatRound(1);
  act(() => same.current.submitSection('FLOOR'));
  act(() => same.current.submitSeat(49));
  expect(same.current.game).toMatchObject({ phase: 'SEAT_SELECT', selectedSection: 'FLOOR', openSeats: [751, 1668, 1918] });
  expect(same.current.game.sections[0].openCount).toBe(1);
  act(() => same.current.submitSeat(49));
  expect(same.current.game.history).toEqual([]);
  act(() => same.current.submitSeat(751));
  expect(same.current.game.phase).toBe('ROUND_CLEAR');

  const basic = seatRound(1, 'basic');
  const normal = seatRound(1, 'basic', false);
  for (const round of [1, 2]) {
    expect(basic.current.game.openSeats).toEqual(normal.current.game.openSeats);
    const [first, second] = basic.current.game.openSeats;
    act(() => basic.current.submitSeat(first));
    expect(basic.current.game.phase).toBe('SEAT_SELECT');
    expect(basic.current.game.openSeats).not.toContain(first);
    act(() => basic.current.submitSeat(second));
    act(() => normal.current.submitSeat(first));
    expect(basic.current.game.history).toHaveLength(round);
    act(() => { basic.current.nextRound(); normal.current.nextRound(); });
    reachSeats(basic);
    reachSeats(normal);
  }
});

it('GC-03 마지막 좌석과 챌린지', () => {
  const single = seatRound(2, 'basic');
  expect(single.current.game.openSeats).toHaveLength(1);
  act(() => single.current.backToSections());
  act(() => single.current.submitSeat(1417));
  expect(single.current.game.phase).toBe('ROUND_CLEAR');
  const challenge = seatRound(1, 'nol', true, 'challenge');
  act(() => challenge.current.submitSection(challenge.current.game.sections[0].id));
  act(() => challenge.current.backToSections());
  expect(challenge.current.game.phase).toBe('SEAT_SELECT');
  act(() => challenge.current.submitSeat(challenge.current.game.openSeats[0]));
  expect(challenge.current.game.phase).toBe('ROUND_CLEAR');
});

it('GC-03 재선택 제한 시간', () => {
  const result = seatRound(3);
  const other = seatRound(1, 'basic');
  act(() => result.current.submitSection('FLOOR'));
  now = 19999;
  act(() => other.current.submitSeat(49));
  now = 20001;
  act(() => result.current.backToSections());
  act(() => other.current.submitSeat(751));
  for (const { current } of [result, other]) {
    expect(current.game).toMatchObject({ phase: 'GAME_OVER', failedRound: { step: 'SEAT_SELECT' }, history: [] });
  }
});
