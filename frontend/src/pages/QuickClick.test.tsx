import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { postResult } from '../api/practice';
import { getServerTime } from '../api/time';
import { __resetServerOffsetForTests } from '../hooks/useServerOffset';
import { useAuthStore } from '../store/authStore';
import { available, seatName } from '../features/practice/competition';
import { venueSections } from '../features/practice/venueSeats';
import QuickClick from './QuickClick';

vi.mock('../api/practice', () => ({ postResult: vi.fn() }));
vi.mock('../api/time', () => ({ getServerTime: vi.fn() }));

const storageKey = 'igt.quickClick.v1';
const start = new Date(2026, 0, 15).getTime();
const sync = vi.mocked(getServerTime);
const upload = vi.mocked(postResult);

function signIn(id = 1) {
  useAuthStore.setState({
    accessToken: 'test-session',
    user: { id, email: 'player@example.test', name: 'Player', role: 'USER', createdAt: '' },
  });
}

async function renderGame(confirm = true, full = false) {
  await act(async () => { render(<MemoryRouter><QuickClick /></MemoryRouter>); });
  if (confirm) {
    press('공지 닫기');
    if (!full) fireEvent.click(screen.getByLabelText('클릭 기록만'));
  }
}

function press(name: string | RegExp) {
  fireEvent.click(screen.getByRole('button', { name }));
}

function advance(ms: number) {
  act(() => { vi.advanceTimersByTime(ms); });
}

function play(ms: number, startLabel = '연습 시작') {
  press(startLabel);
  advance(3000 + ms);
  press('예매하기');
}

async function playAndSettle(ms: number, startLabel?: string) {
  play(ms, startLabel);
  await act(async () => {});
}

function seats() {
  return Array.from(screen.getByRole('region', { name: '좌석 배치도' }).querySelectorAll<HTMLButtonElement>('button[aria-pressed]'));
}

function pickSeat() {
  const seat = seats().find((entry) => !entry.disabled)!;
  fireEvent.click(seat);
  return seat.getAttribute('aria-label')!;
}

function stored(ownerId?: number) {
  const key = ownerId === undefined ? storageKey : `${storageKey}:user:${ownerId}`;
  return JSON.parse(localStorage.getItem(key) ?? 'null');
}

beforeEach(() => {
  Object.defineProperties(HTMLDialogElement.prototype, {
    showModal: { configurable: true, value(this: HTMLDialogElement) { this.open = true; } },
    close: { configurable: true, value(this: HTMLDialogElement) { this.open = false; } },
  });
  __resetServerOffsetForTests();
  vi.useFakeTimers();
  vi.setSystemTime(start);
  localStorage.clear();
  useAuthStore.getState().clearAuth();
  sync.mockReset().mockImplementation(async () => Date.now() + 1234);
  upload.mockReset().mockResolvedValue({ id: 1, bestUpdated: true });
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.restoreAllMocks();
});

describe('UIR-CLICK-03', () => {
  it('enables the button at open and shows the click record and rank card', async () => {
    await renderGame();
    expect(sync).toHaveBeenCalledTimes(5);

    press('연습 시작');
    const booking = screen.getByRole('button', { name: '예매하기' });
    expect(booking.getAttribute('aria-disabled')).toBe('true');
    expect(screen.getByText('00:03')).toBeTruthy();
    advance(1000);
    expect(screen.getByText('00:03')).toBeTruthy();
    advance(1000);
    expect(screen.getByText('00:02')).toBeTruthy();
    advance(999);
    expect(screen.getByText('00:01')).toBeTruthy();
    expect(booking.getAttribute('aria-disabled')).toBe('true');

    advance(1);
    expect(booking.getAttribute('aria-disabled')).not.toBe('true');
    expect((booking as HTMLButtonElement).disabled).toBe(false);
    advance(3512);
    press('예매하기');

    expect(screen.getByText('3.512s', { selector: 'p' })).toBeTruthy();
    expect(screen.getByText('RANK #2,962')).toBeTruthy();
    expect(screen.getByText('TOP 30%')).toBeTruthy();
    expect(screen.getByText('전체 10,000명 (실제 1명, 가상 9,999명)')).toBeTruthy();
  });

  it('fails the round when clicked before open', async () => {
    signIn();
    await renderGame();
    press('연습 시작');
    advance(2999);
    press('예매하기');
    advance(120001);

    expect(screen.getByText('아직 열리지 않았습니다')).toBeTruthy();
    expect(screen.getByRole('button', { name: '다시 하기' })).toBeTruthy();
    expect(stored(1)).toEqual({ records: [{ type: 'EARLY', at: start + 1234 + 2999 }], best: null });
    expect(stored()).toBeNull();
    expect(upload).not.toHaveBeenCalled();
  });

  it('starts a new round from the retry button', async () => {
    await renderGame();
    play(500);
    expect(screen.getByText('RANK #488')).toBeTruthy();
    press('다시 하기');

    expect(screen.queryByText('RANK #488')).toBeNull();
    expect(screen.getByText('00:03')).toBeTruthy();
    advance(3000);
    press('예매하기');
    expect(screen.getByText('RANK #1')).toBeTruthy();
  });

  it('waits for the sync attempt to finish before starting', async () => {
    let resolveSample: (serverMs: number) => void = () => {};
    sync.mockImplementationOnce(() => new Promise((resolve) => { resolveSample = resolve; }));
    await renderGame();
    const startButton = screen.getByRole<HTMLButtonElement>('button', { name: '연습 시작' });
    expect(startButton.disabled).toBe(true);

    await act(async () => { resolveSample(start + 1234); });
    expect(startButton.disabled).toBe(false);
    play(214);
    expect(screen.getByText('RANK #212')).toBeTruthy();
  });

  it('uses device time and shows a notice when all sync samples fail', async () => {
    sync.mockRejectedValue(new Error('Time unavailable'));
    await renderGame();

    expect(screen.getByText('서버 시간 확인 실패')).toBeTruthy();
    expect(screen.getByText(/기기 시간/)).toBeTruthy();
    play(214);
    expect(screen.getByText('RANK #212')).toBeTruthy();
  });

  it('ranks an untouched round last after the inclusive deadline without uploading it', async () => {
    signIn();
    await renderGame();
    press('연습 시작');
    advance(123000);
    expect(screen.getByRole('button', { name: '예매하기' })).toBeTruthy();
    advance(1);

    expect(screen.getByText('120.001s', { selector: 'p' })).toBeTruthy();
    expect(screen.getByText('RANK #10,000')).toBeTruthy();
    expect(stored(1).records).toEqual([{ ms: 120001, at: start + 1234 + 123001 }]);
    expect(upload).not.toHaveBeenCalled();
  });

  it('uses the click timestamp when the countdown timer has not run', async () => {
    await renderGame();
    press('연습 시작');
    vi.setSystemTime(start + 3214);
    press('예매하기');

    expect(screen.getByText('RANK #212')).toBeTruthy();
  });

  it('uses the timeout result when a click arrives after the deadline before the timer runs', async () => {
    signIn();
    await renderGame();
    press('연습 시작');
    advance(3000);
    vi.setSystemTime(start + 123500);
    press('예매하기');

    expect(screen.getByText('RANK #10,000')).toBeTruthy();
    expect(upload).not.toHaveBeenCalled();
  });
});

describe('UIR-CLICK-04', () => {
  it('stores each record and the best in localStorage', async () => {
    await renderGame();
    const best = { ms: 50, at: start + 1234 + 3050 };
    play(best.ms);
    const records = [best];

    for (let round = 1; round <= 21; round++) {
      const ms = 100 + round;
      press('다시 하기');
      vi.setSystemTime(Date.now() + 3000 + ms);
      press('예매하기');
      records.push({ ms, at: Date.now() + 1234 });
      expect(stored()).toEqual({ records: records.slice(-20), best });
    }

    cleanup();
    await renderGame();
    play(-1);
    expect(screen.getByRole('group', { name: '내 최고 기록' })).toBeTruthy();
    expect(within(screen.getByRole('group', { name: '내 최고 기록' })).getByText('0.050s')).toBeTruthy();

    play(25, '다시 하기');
    expect(stored().best).toEqual({ ms: 25, at: Date.now() + 1234 });
  });

  it('uploads the record for logged-in users only', async () => {
    await renderGame();
    play(4000);
    expect(upload).not.toHaveBeenCalled();

    act(() => signIn());
    press('다시 하기');
    advance(6512);
    const booking = screen.getByRole('button', { name: '예매하기' });
    act(() => {
      fireEvent.click(booking);
      fireEvent.click(booking);
    });
    expect(upload).toHaveBeenCalledExactlyOnceWith({
      mode: 'quick-click',
      siteId: 'basic',
      venueId: null,
      reachedRound: 0,
      totalMs: 3512,
    });
  });

  it('uploads only when the round beats the local best', async () => {
    signIn();
    await renderGame();

    play(214);
    expect(upload).toHaveBeenCalledTimes(1);
    expect(upload).toHaveBeenLastCalledWith(expect.objectContaining({ totalMs: 214 }));

    play(3512, '다시 하기');
    expect(upload).toHaveBeenCalledTimes(1);

    play(214, '다시 하기');
    expect(upload).toHaveBeenCalledTimes(1);

    play(100, '다시 하기');
    expect(upload).toHaveBeenCalledTimes(2);
    expect(upload).toHaveBeenLastCalledWith(expect.objectContaining({ totalMs: 100 }));
  });

  it('keeps the result visible when the upload fails', async () => {
    signIn();
    upload.mockRejectedValueOnce(new Error('Upload unavailable'));
    await renderGame();
    press('연습 시작');
    advance(6512);
    await act(async () => { press('예매하기'); });

    expect(screen.getByText('기록 업로드 실패')).toBeTruthy();
    expect(screen.getByText('RANK #2,962')).toBeTruthy();
    expect(stored(1).best.ms).toBe(3512);
  });

  it('keeps the result and session best visible when storage is unavailable', async () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => { throw new Error('Blocked'); });
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('Blocked'); });
    await renderGame();
    play(214);
    play(3512, '다시 하기');

    expect(within(screen.getByRole('group', { name: '내 최고 기록' })).getByText('0.214s')).toBeTruthy();
    expect(screen.getByText('RANK #2,962')).toBeTruthy();
  });

  it('starts fresh when the stored record data is malformed', async () => {
    localStorage.setItem(storageKey, '{');
    await renderGame();
    play(214);

    expect(stored().best.ms).toBe(214);
  });

  it('ignores an upload failure from the previous round after retry', async () => {
    signIn();
    let rejectUpload: (error: Error) => void = () => {};
    upload.mockImplementationOnce(() => new Promise((_, reject) => { rejectUpload = reject; }));
    await renderGame();
    play(214);
    play(3512, '다시 하기');
    await act(async () => { rejectUpload(new Error('Upload unavailable')); });

    expect(screen.queryByText('기록 업로드 실패')).toBeNull();
    expect(screen.getByText('RANK #2,962')).toBeTruthy();
  });
});

describe('UIR-CLICK-05 timing boundaries', () => {
  it('accepts and uploads a click at exactly 120000 ms', async () => {
    signIn();
    await renderGame();

    play(120000);

    expect(screen.getByText('120.000s', { selector: 'p' })).toBeTruthy();
    expect(upload).toHaveBeenCalledExactlyOnceWith(expect.objectContaining({ totalMs: 120000 }));
  });

  it('keeps the starting offset for an active round after resync', async () => {
    await renderGame();
    press('연습 시작');
    const visibility = vi.spyOn(document, 'visibilityState', 'get').mockReturnValue('hidden');
    document.dispatchEvent(new Event('visibilitychange'));
    visibility.mockReturnValue('visible');
    sync.mockImplementation(async () => Date.now() + 4234);
    await act(async () => { document.dispatchEvent(new Event('visibilitychange')); });

    advance(3214);
    press('예매하기');

    expect(sync).toHaveBeenCalledTimes(10);
    expect(screen.getByText('0.214s', { selector: 'p' })).toBeTruthy();
  });
});

describe('UIR-CLICK-06 account bests and pending uploads', () => {
  it('isolates quick-click bests across guests and signed-in accounts', async () => {
    await renderGame();
    play(100);
    act(() => signIn(1));
    await playAndSettle(214, '다시 하기');
    act(() => signIn(2));
    await playAndSettle(3512, '다시 하기');
    act(() => signIn(1));
    play(500, '다시 하기');

    expect(upload.mock.calls.map(([submission]) => submission.totalMs)).toEqual([214, 3512]);
    expect(stored().best.ms).toBe(100);
    expect(stored(1).records.map((record: { ms: number }) => record.ms)).toEqual([214, 500]);
    expect(stored(1).best.ms).toBe(214);
    expect(stored(2).best.ms).toBe(3512);
    expect(within(screen.getByRole('group', { name: '내 최고 기록' })).getByText('0.214s')).toBeTruthy();
  });

  it('retries the failed best on the next valid click and stops after success', async () => {
    signIn();
    upload.mockRejectedValueOnce(new Error('Upload unavailable'));
    await renderGame();
    await playAndSettle(214);
    expect(upload).toHaveBeenCalledTimes(1);

    await playAndSettle(500, '다시 하기');
    await playAndSettle(600, '다시 하기');

    expect(upload.mock.calls.map(([submission]) => submission.totalMs)).toEqual([214, 214]);
    expect(within(screen.getByRole('group', { name: '내 최고 기록' })).getByText('0.214s')).toBeTruthy();
  });

  it('does not show an upload failure on the current round when retrying a previous best fails', async () => {
    signIn();
    upload.mockRejectedValue(new Error('Upload unavailable'));
    await renderGame();
    await playAndSettle(214);
    expect(screen.getByText('기록 업로드 실패')).toBeTruthy();

    await playAndSettle(500, '다시 하기');

    expect(upload.mock.calls.map(([submission]) => submission.totalMs)).toEqual([214, 214]);
    expect(stored(1).pending.ms).toBe(214);
    expect(screen.getByText('0.500s', { selector: 'p' })).toBeTruthy();
    expect(screen.queryByText('기록 업로드 실패')).toBeNull();
  });

  it('retries a persisted pending best only for its owner on reentry', async () => {
    signIn();
    upload.mockRejectedValueOnce(new Error('Upload unavailable'));
    await renderGame();
    await playAndSettle(214);
    cleanup();
    signIn(2);
    await renderGame();
    expect(upload).toHaveBeenCalledTimes(1);

    await act(async () => { signIn(1); });
    expect(upload.mock.calls.map(([submission]) => submission.totalMs)).toEqual([214, 214]);
    cleanup();
    await renderGame();
    expect(upload).toHaveBeenCalledTimes(2);
  });

  it('replaces a failed pending best with a faster click', async () => {
    signIn();
    upload.mockRejectedValueOnce(new Error('Upload unavailable'));
    await renderGame();
    await playAndSettle(214);
    expect(stored(1)?.pending?.ms).toBe(214);
    await playAndSettle(100, '다시 하기');
    await playAndSettle(500, '다시 하기');

    expect(upload.mock.calls.map(([submission]) => submission.totalMs)).toEqual([214, 100]);
    expect(stored(1).best.ms).toBe(100);
  });
});

it('UIR-MK-04 renders countdown open elapsed and early delta on the existing boundaries', async () => {
  await renderGame();
  const best = () => screen.getByRole('group', { name: '내 최고 기록' });

  press('연습 시작');
  expect(screen.getByText('티켓오픈까지')).toBeTruthy();
  expect(screen.getByText('00:03')).toBeTruthy();
  advance(2970);
  expect(screen.getByText('00:01')).toBeTruthy();
  advance(29);
  press('예매하기');
  expect(screen.getByText('TOO EARLY')).toBeTruthy();
  expect(best().textContent).toContain('—');
  expect(screen.getByText('오픈 0.001초 전에 눌렀습니다')).toBeTruthy();
  expect(stored()).toEqual({ records: [{ type: 'EARLY', at: start + 1234 + 2999 }], best: null });

  press('다시 하기');
  advance(3000);
  expect(screen.getByText('예매 진행 중')).toBeTruthy();
  expect(screen.getByText('+00:00')).toBeTruthy();
  advance(150);
  expect(screen.getByText('+00:00')).toBeTruthy();
  advance(7);
  press('예매하기');
  const result = screen.getByRole('status', { name: '클릭 결과' });
  expect(within(result).getByText('TIME')).toBeTruthy();
  expect(within(result).getByText('0.157s')).toBeTruthy();
  expect(within(result).getByText('RANK #156')).toBeTruthy();
  expect(within(result).getByText('TOP 2%')).toBeTruthy();
  expect(best().textContent).toContain('0.157s');
});

it('UIR-MK-04 ignores a repeated start input instead of failing the round early', async () => {
  await renderGame();
  const startButton = screen.getByRole('button', { name: '연습 시작' });
  startButton.focus();
  fireEvent.click(startButton, { detail: 1 });
  const firstBooking = screen.getByRole('button', { name: '예매하기' });
  vi.setSystemTime(start + 299);
  fireEvent.click(firstBooking, { detail: 2 });

  expect(screen.queryByText('TOO EARLY')).toBeNull();
  expect(startButton.isConnected).toBe(false);
  expect(document.activeElement).toBe(document.body);

  vi.setSystemTime(start + 3000);
  press('예매하기');
  expect(screen.getByText('RANK #1')).toBeTruthy();
  expect(firstBooking.isConnected).toBe(false);

  const retry = screen.getByRole('button', { name: '다시 하기' });
  retry.focus();
  fireEvent.click(retry, { detail: 0 });
  const secondBooking = screen.getByRole('button', { name: '예매하기' });
  expect(retry.isConnected).toBe(false);
  expect(document.activeElement).toBe(document.body);
  fireEvent.click(secondBooking, { detail: 0 });
  expect(screen.queryByText('TOO EARLY')).toBeNull();

  vi.setSystemTime(start + 3300);
  press('예매하기');
  expect(screen.getByText('TOO EARLY')).toBeTruthy();
});

it('UIR-MK-05 renders the click distribution and account-scoped recent history', async () => {
  localStorage.setItem(storageKey, JSON.stringify({ records: [{ ms: 806, at: start }] }));
  localStorage.setItem(`${storageKey}:user:1`, JSON.stringify({
    records: [{ ms: 412, at: start }, { ms: 120001, at: start + 1 }],
  }));
  await renderGame();

  play(-1);
  const chart = () => screen.getByRole('img', { name: /^가상 클릭 분포/ });
  const bars = () => Array.from(chart().children) as HTMLElement[];
  expect(bars()).toHaveLength(20);
  expect(parseFloat(bars()[0].style.height)).toBe(100);
  expect(parseFloat(bars()[1].style.height)).toBeCloseTo(90.484);
  expect(parseFloat(bars()[19].style.height)).toBeCloseTo(14.957);
  expect(screen.getByRole('link', { name: '좌석 게임으로' }).getAttribute('href')).toBe('/practice');
  expect(screen.getByText(/유효한 최고 기록만 서버에/)).toBeTruthy();
  expect(screen.getByText(/공개 랭킹은 없습니다/)).toBeTruthy();

  const recent = () => within(screen.getByRole('region', { name: 'RECENT' }));
  expect(recent().getByText('0.806s')).toBeTruthy();
  act(() => signIn());
  expect(recent().queryByText('0.806s')).toBeNull();
  expect(recent().getAllByRole('listitem').map((row) => row.textContent)).toEqual(['시간 초과#10,000', '0.412s#404']);

  play(19999, '다시 하기');
  expect(chart().getAttribute('aria-label')).toContain('내 기록 19–20초 구간');
  expect(bars()[19].classList.contains('bg-[#ffd23f]')).toBe(true);
  expect(recent().getAllByRole('listitem')[0].textContent).toContain('19.999s');

  play(20000, '다시 하기');
  expect(chart().getAttribute('aria-label')).toBe('가상 클릭 분포');
  expect(bars().every((bar) => !bar.classList.contains('bg-[#ffd23f]'))).toBe(true);
  expect(recent().getByText('20.000s')).toBeTruthy();

  act(() => signIn(2));
  expect(recent().queryAllByRole('listitem')).toHaveLength(0);
  expect(recent().getByText('아직 기록이 없습니다.')).toBeTruthy();
});

it('UIR-MK-25 keeps early rounds in recent history without uploading them or changing the best', async () => {
  signIn();
  await renderGame();
  await playAndSettle(214);
  const before = stored(1);
  upload.mockClear();

  await playAndSettle(-1, '다시 하기');

  const recent = within(screen.getByRole('region', { name: 'RECENT' }));
  expect(recent.getAllByRole('listitem').map((row) => row.textContent)).toEqual(['EARLY-', '0.214s#212']);
  expect(stored(1)).toEqual({
    ...before,
    records: [...before.records, { type: 'EARLY', at: Date.now() + 1234 }],
  });
  expect(within(screen.getByRole('group', { name: '내 최고 기록' })).getByText('0.214s')).toBeTruthy();
  expect(screen.queryByRole('status', { name: '클릭 결과' })).toBeNull();
  expect(screen.getByRole('img', { name: '가상 클릭 분포' })).toBeTruthy();
  expect(upload).not.toHaveBeenCalled();
});

it('UIR-MK-25 restores early rounds with existing records per account and keeps guests separate', async () => {
  localStorage.setItem(storageKey, JSON.stringify({ records: [{ ms: 806, at: start - 1 }] }));
  localStorage.setItem(`${storageKey}:user:1`, JSON.stringify({ records: [{ ms: 412, at: start - 1 }] }));
  await renderGame();
  await playAndSettle(-1);
  act(() => signIn(1));
  await playAndSettle(-1, '다시 하기');

  cleanup();
  await renderGame();
  // 계정 1과 비회원의 저장 기록을 그대로 두고 다른 계정에서 결과 화면만 연다.
  act(() => signIn(3));
  play(-1);
  act(() => signIn(1));
  const recent = within(screen.getByRole('region', { name: 'RECENT' }));
  const rows = () => recent.queryAllByRole('listitem').map((row) => row.textContent);
  expect(rows()).toEqual(['EARLY-', '0.412s#404']);
  act(() => signIn(2));
  expect(rows()).toEqual([]);
  act(() => useAuthStore.getState().clearAuth());
  expect(rows()).toEqual(['EARLY-', '0.806s#775']);
  expect(upload).not.toHaveBeenCalled();
});

it('UIR-MK-25 sends nothing on an early round and retries the pending best only on re-entry or the next valid click', async () => {
  signIn();
  upload.mockRejectedValueOnce(new Error('Upload unavailable'))
    .mockRejectedValueOnce(new Error('Upload still unavailable'));
  await renderGame();
  await playAndSettle(214);
  const pending = stored(1).pending;

  await playAndSettle(-1, '다시 하기');
  expect(stored(1).records).toContainEqual({ type: 'EARLY', at: Date.now() + 1234 });
  expect(stored(1).pending).toEqual(pending);
  expect(upload).toHaveBeenCalledTimes(1);

  cleanup();
  await renderGame();
  expect(upload).toHaveBeenCalledTimes(2);
  expect(stored(1).pending).toEqual(pending);

  await playAndSettle(-1);
  expect(upload).toHaveBeenCalledTimes(2);
  await playAndSettle(500, '다시 하기');
  expect(upload.mock.calls.map(([submission]) => submission.totalMs)).toEqual([214, 214, 214]);
  expect(stored(1).pending).toBeUndefined();
  expect(stored(1).best).toEqual(pending);
});

describe('QC-01', () => {
  it('switches concert notices and sessions before booking', async () => {
    await renderGame(false);
    const concert = screen.getByLabelText<HTMLSelectElement>('연습 공연');
    const target = () => screen.getByLabelText('예매 대상').textContent;
    expect(screen.getByText(/선예매 입장 게이트/)).toBeTruthy();
    expect(screen.getByText(/165,000원/)).toBeTruthy();
    expect(screen.getByText(/총 4매/)).toBeTruthy();
    expect(screen.getByText(/로그인/, { selector: 'li' })).toBeTruthy();
    press('공지 닫기');
    fireEvent.click(screen.getByRole('radio', { name: '06.14 (일)' }));
    fireEvent.change(concert, { target: { value: 'melon' } });
    expect(target()).toContain('01.15');
    expect(within(screen.getByRole('group', { name: '날짜/시간 선택' })).getAllByRole('radio')).toHaveLength(2);
    expect(screen.getByText(/220,000원/)).toBeTruthy();
    expect(screen.getByText(/총 2매/)).toBeTruthy();
    expect(screen.getByText(/인증한 페이지/)).toBeTruthy();
    expect(screen.getByText(/출차/)).toBeTruthy();
    expect(screen.queryByText(/선예매 입장 게이트/)).toBeNull();
    press('확인했어요');
    expect(screen.getByRole('link', { name: '공연 공지 원문' }).getAttribute('href')).toContain('/40039');
    press('공지 닫기');
    fireEvent.click(screen.getByLabelText('클릭 기록만'));
    const second = screen.getByRole<HTMLInputElement>('radio', { name: '01.16 (토) 17:00' });
    fireEvent.click(second);
    press('연습 시작');
    expect(concert.disabled && second.disabled).toBe(true);
    advance(3000);
    press('예매하기');
    expect(concert.disabled || second.disabled).toBe(false);
    press('다시 하기');
    expect(target()).toContain('01.16');
  });

  it('tracks KST across midnight and locks the opening instant', async () => {
    vi.setSystemTime(Date.parse('2026-12-17T14:59:57Z'));
    await renderGame();
    const clock = screen.getByRole('timer');
    expect(clock.textContent).toBe('23:59:58');
    advance(300);
    expect(clock.textContent).toBe('23:59:58');
    advance(500);
    expect(clock.textContent).toBe('23:59:59');
    press('연습 시작');
    expect(screen.getByText(/12\.18 00:00:02$/)).toBeTruthy();
    advance(3000);
    expect(clock.textContent).toBe('00:00:02');
    press('예매하기');
    expect(screen.getByText('RANK #1')).toBeTruthy();
  });

  it('labels the offline clock', async () => {
    sync.mockRejectedValue(new Error());
    await renderGame();
    press('연습 시작');
    expect(screen.getByRole('timer').getAttribute('aria-label')).toContain('기기 기준');
  });
});

describe('QC-02', () => {
  it('coordinates site tabs, date choices and timed booking', async () => {
    await renderGame();
    const nar = screen.getByRole<HTMLInputElement>('radio', { name: 'nar티켓' });
    const meron = screen.getByRole<HTMLInputElement>('radio', { name: 'meron' });
    const concert = screen.getByLabelText<HTMLSelectElement>('연습 공연');
    expect(nar.checked).toBe(true);
    fireEvent.click(screen.getByRole('radio', { name: '06.14 (일)' }));
    expect(screen.getByLabelText('예매 대상').textContent).toContain('06.14');
    fireEvent.click(meron);
    press('공지 닫기');
    expect(concert.value).toBe('melon');
    expect(screen.getByLabelText('예매 대상').textContent).toContain('01.15');
    const row = screen.getByRole<HTMLInputElement>('radio', { name: '01.16 (토) 17:00' });
    fireEvent.click(row);
    expect(screen.getByLabelText('예매 대상').textContent).toContain('01.16 (토) 17:00');
    press('연습 시작');
    expect(nar.disabled && row.disabled).toBe(true);
    advance(3000);
    press('예매하기');
    expect(screen.getByText('RANK #1')).toBeTruthy();
    fireEvent.change(concert, { target: { value: 'nol' } });
    expect(nar.checked).toBe(true);
    expect(screen.getByLabelText('예매 대상').textContent).toContain('06.12');
  });

  it('shows preparation guidance and official examples', async () => {
    await renderGame(false);
    const guide = within(screen.getByRole('dialog'));
    expect(guide.getByRole('heading', { name: /본인인증/ })).toBeTruthy();
    press('확인했어요');
    expect(guide.getByRole('heading', { name: /선예매 인증/ })).toBeTruthy();
    press('확인했어요');
    expect(guide.getByText(/실물 배송/)).toBeTruthy();
    expect(screen.getByRole('link', { name: '인증과 배송 사례' }).getAttribute('href')).toContain('25012592');
    press('확인했어요');
    expect(guide.getByText(/팝업이 차단/)).toBeTruthy();
    press('공지 닫기');
    fireEvent.click(screen.getByRole('radio', { name: 'meron' }));
    expect(screen.getByText('1 / 5')).toBeTruthy();
    for (let step = 1; step < 5; step++) press('확인했어요');
    expect(screen.getByText(/5분 전/)).toBeTruthy();
    expect(screen.getByText(/대기번호가 뜨면/)).toBeTruthy();
    expect(screen.getByRole('link', { name: '새로고침 공지 사례' }).getAttribute('href')).toContain('noticeNo=5');
    expect(screen.getByRole('link', { name: '이용 후기' }).getAttribute('href')).toContain('melon-ticketing');
    press('공지 닫기');
    press('연습 시작');
    expect(screen.getByText('티켓오픈까지')).toBeTruthy();
  });
});

describe('QC-03', () => {
  it('opens the site notice before practice and allows review', async () => {
    await renderGame(false);
    const notice = () => screen.getByRole('dialog', { name: '예매 전 확인 사항' });
    expect(notice().textContent).toContain('nar티켓');
    press('확인했어요');
    press('공지 닫기');
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(screen.queryByRole('checkbox')).toBeNull();
    press('공지 다시 보기');
    expect(within(notice()).getByText('1 / 5')).toBeTruthy();
    press('공지 닫기');
    fireEvent.click(screen.getByRole('radio', { name: 'meron' }));
    expect(notice().textContent).toContain('meron');
    expect(within(notice()).getByText('1 / 5')).toBeTruthy();
    press('공지 닫기');
    press('연습 시작');
    expect(screen.getByRole<HTMLButtonElement>('button', { name: '공지 다시 보기' }).disabled).toBe(true);
    advance(300);
    press('예매하기');
    expect(screen.getByRole('region', { name: 'RECENT' })).toBeTruthy();
    press('다시 하기');
    expect(screen.queryByRole('dialog')).toBeNull();
    advance(123001);
    expect(screen.getByRole('region', { name: 'RECENT' }).textContent).toContain('시간 초과');
  });

  it('shows analysis only after a round and clears it on retry', async () => {
    await renderGame();
    function hidden() {
      expect(screen.queryByRole('group', { name: '내 최고 기록' })).toBeNull();
      expect(screen.queryByRole('img', { name: /가상 클릭 분포/ })).toBeNull();
      expect(screen.queryByRole('region', { name: 'RECENT' })).toBeNull();
    }
    hidden();
    press('연습 시작');
    hidden();
    advance(3000);
    hidden();
    press('예매하기');
    expect(screen.getByRole('group', { name: '내 최고 기록' }).textContent).toContain('0.000s');
    expect(screen.getByRole('img', { name: /가상 클릭 분포/ })).toBeTruthy();
    expect(screen.getByRole('region', { name: 'RECENT' })).toBeTruthy();
    press('다시 하기');
    hidden();
    advance(3000);
    press('예매하기');
    fireEvent.click(screen.getByRole('radio', { name: 'meron' }));
    press('공지 닫기');
    hidden();
  });
});

it('QC-04 walks through one question at a time and returns without starting', async () => {
  await renderGame(false);
  const guide = within(screen.getByRole('dialog'));
  expect(guide.getByRole('img', { name: /NOL 공개 마이페이지/ })).toBeTruthy();
  expect(guide.getByRole('link', { name: 'NOL 본인인증 안내' }).getAttribute('href')).toContain('id=675');
  expect(guide.getByText(/1년/)).toBeTruthy();
  expect(guide.queryByRole('checkbox')).toBeNull();
  expect(guide.queryByText('0 / 4')).toBeNull();
  expect(guide.queryByRole('button', { name: '이전' })).toBeNull();
  press('확인했어요');
  expect(guide.getByRole('heading', { name: /선예매/ })).toBeTruthy();
  expect(guide.queryByRole('img', { name: /NOL 공개/ })).toBeNull();
  press('이전');
  expect(guide.getByRole('heading', { name: /본인인증/ })).toBeTruthy();
  for (let step = 2; step <= 5; step++) {
    press('확인했어요');
    expect(guide.queryByRole('checkbox')).toBeNull();
    expect(guide.getByRole('progressbar').getAttribute('value')).toBe(String(step));
  }
  expect(guide.queryByRole('button', { name: '다음' })).toBeNull();
  expect(guide.getByText(/대기번호가 뜨면/)).toBeTruthy();
  press('확인했어요');
  expect(screen.queryByRole('dialog')).toBeNull();
  expect(screen.getByRole('button', { name: '연습 시작' })).toBeTruthy();
});

it('QC-04 restarts review and changes the guide with the site', async () => {
  await renderGame(false);
  press('확인했어요');
  press('공지 닫기');
  press('공지 다시 보기');
  expect(screen.getByRole('heading', { name: /본인인증/ })).toBeTruthy();
  press('공지 닫기');
  fireEvent.click(screen.getByRole('radio', { name: 'meron' }));
  expect(screen.queryByRole('checkbox')).toBeNull();
  expect(screen.queryByRole('img', { name: /NOL 공개/ })).toBeNull();
  expect(screen.getByRole('link', { name: '멜론티켓 회원 정보 안내' }).getAttribute('href')).toContain('6936');
  press('확인했어요');
  expect(within(screen.getByRole('dialog')).getByText(/국문/)).toBeTruthy();
  press('확인했어요');
  expect(screen.getByRole('link', { name: '티켓 수령 안내' }).getAttribute('href')).toContain('210858');
});

it('QC-04 distinguishes account examples from the public menu', async () => {
  await renderGame(false);
  const toggle = screen.getByText('로그인 후 화면 예시 보기');
  fireEvent.click(toggle);
  expect(screen.getByRole('img', { name: '내 정보의 인증 정보 메뉴' })).toBeTruthy();
  expect(screen.getByRole('img', { name: '기본 정보의 본인인증으로 정보수정 버튼' })).toBeTruthy();
  expect(screen.getByRole('link', { name: '별따러가세 이용 후기' }).getAttribute('href')).toBe('https://azure-star.tistory.com/2481');
  fireEvent.click(toggle);
  expect(toggle.closest('details')?.open).toBe(false);
  press('공지 닫기');
  fireEvent.click(screen.getByRole('radio', { name: 'meron' }));
  expect(screen.queryByText('로그인 후 화면 예시 보기')).toBeNull();
});

describe('QC-05', () => {
  function enterCode(value = screen.getByLabelText('표시된 보안문자').textContent) {
    fireEvent.change(screen.getByRole('textbox', { name: '문자 입력' }), { target: { value } });
    press('입력 완료');
  }

  it('uses the click rank and opens nar booking automatically', async () => {
    await renderGame(true, true);
    play(214);
    const waiting = within(screen.getByRole('dialog', { name: '모의 예매' }));
    expect(waiting.getByText('고객님의 대기순서')).toBeTruthy();
    expect(waiting.getByText('212')).toBeTruthy();
    expect(waiting.getByText(/기기나 브라우저/)).toBeTruthy();
    expect(screen.queryByRole('region', { name: '연습 기록' })).toBeNull();
    const bar = waiting.getByRole('progressbar', { name: '진행률' });
    expect(bar.getAttribute('aria-valuenow')).toBe('0');
    advance(1500);
    expect(Number(bar.getAttribute('aria-valuenow'))).toBeGreaterThan(0);
    expect(waiting.queryByText('212')).toBeNull();
    advance(6500);
    expect(screen.getByLabelText('표시된 보안문자')).toBeTruthy();
    enterCode();
    press(/^F1구역, VIP석/);
    const seat = pickSeat();
    press('좌석 선택 완료');
    press('다음 단계');
    press('모의 결제 완료');
    expect(waiting.getByText(`플로어 ${seat}`)).toBeTruthy();
    expect(waiting.getByText('nar티켓 예매 확인서')).toBeTruthy();
    expect(waiting.getByText('165,000원')).toBeTruthy();
    press('클릭 기록 보기');
    expect(screen.getByText('RANK #212')).toBeTruthy();
  });

  it('practices meron zone first and completes a mock checkout', async () => {
    await renderGame(true, true);
    fireEvent.click(screen.getByRole('radio', { name: 'meron' }));
    for (let i = 0; i < 4; i++) press('확인했어요');
    expect(within(screen.getByRole('dialog')).getByText('내 대기 순서')).toBeTruthy();
    press('확인했어요');
    fireEvent.click(screen.getByRole('radio', { name: '01.16 (토) 17:00' }));
    play(0);
    const popup = within(screen.getByRole('dialog', { name: '모의 예매' }));
    expect(popup.getByText('내 대기 순서')).toBeTruthy();
    expect(popup.getByText('뒤에 9,999명')).toBeTruthy();
    expect(popup.getByText(/자동 연결/)).toBeTruthy();
    advance(3000);
    expect(screen.queryByRole('textbox')).toBeNull();
    press(/^101구역, 일반석/);
    press('닫기');
    press(/^101구역, 일반석/);
    enterCode();
    const zone = venueSections('고척스카이돔').find(({ id }) => id === '101')!;
    const free = available(zone, 1, 0);
    expect(seats().map((seat) => [seat.getAttribute('aria-label'), seat.disabled])).toEqual(
      Array.from({ length: zone.seats }, (_, index) => [seatName(zone, index + 1), !free.includes(index + 1)]));
    pickSeat();
    press('좌석 선택 완료');
    press('다음 단계');
    fireEvent.click(screen.getByLabelText('현장 수령'));
    fireEvent.click(screen.getByLabelText('간편결제'));
    press('모의 결제 완료');
    expect(popup.getByText('meron 예매 내역')).toBeTruthy();
    expect(popup.getByText(/현장 수령.*간편결제/)).toBeTruthy();
    expect(popup.getByText('2027.01.16 (토) 17:00')).toBeTruthy();
    expect(popup.getByText('165,000원')).toBeTruthy();
    expect(upload).not.toHaveBeenCalled();
  });

  it('returns to records without duplicating a result', async () => {
    signIn();
    await renderGame(true, true);
    await playAndSettle(100);
    press('클릭 기록 보기');
    advance(10000);
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(screen.getByText('RANK #100')).toBeTruthy();
    press('모의 예매 이어가기');
    fireEvent(screen.getByRole('dialog'), new Event('cancel', { cancelable: true }));
    expect(upload).toHaveBeenCalledTimes(1);
    expect(stored(1).records).toHaveLength(1);
    play(-1, '다시 하기');
    expect(screen.queryByRole('dialog')).toBeNull();
    press('다시 하기');
    advance(123001);
    expect(screen.queryByRole('dialog')).toBeNull();
    expect(screen.queryByRole('button', { name: '모의 예매 이어가기' })).toBeNull();
  });

  it('supports correction and backtracking', async () => {
    await renderGame();
    play(150);
    press('모의 예매 이어가기');
    advance(8000);
    expect(fireEvent.keyDown(screen.getByRole('textbox', { name: '문자 입력' }), { key: 'Escape' })).toBe(false);
    press('보안문자 입력하기');
    enterCode('!');
    expect(screen.getByRole('alert')).toBeTruthy();
    press('닫기');
    press('보안문자 입력하기');
    enterCode();
    press(/^5구역/);
    press('구역 다시 선택');
    press(/^F1구역/);
    expect(pickSeat()).toBe(pickSeat());
    expect(screen.getByRole<HTMLButtonElement>('button', { name: '좌석 선택 완료' }).disabled).toBe(true);
    pickSeat();
    press('좌석 선택 완료');
    press('이전');
    press('좌석 선택 완료');
    press('다음 단계');
    press('이전');
    press('다음 단계');
    press('클릭 기록 보기');
    expect(screen.getByRole('region', { name: '연습 기록' })).toBeTruthy();
  });
});

describe('QC-06', () => {
  function verify() {
    const code = screen.getByLabelText('표시된 보안문자').textContent;
    fireEvent.change(screen.getByLabelText('문자 입력'), { target: { value: code } });
    press('입력 완료');
  }

  it.each([
    ['day25', 'ANNIE', '입장 번호', '308', '168,000원'],
    ['티켓웨이', 'CNBLUE', '접속 순번', '23', '121,000원'],
  ])('completes %s with its own venue and review', async (site, notice, queue, zone, amount) => {
    await renderGame(true, true);
    fireEvent.click(screen.getByRole('radio', { name: site }));
    press('확인했어요');
    expect(within(screen.getByRole('dialog')).getByText(new RegExp(notice + ' 멤버십'))).toBeTruthy();
    for (let i = 0; i < 4; i++) press('확인했어요');
    play(0);
    expect(within(screen.getByRole('dialog')).getByText(queue)).toBeTruthy();
    advance(3000);
    if (site === 'day25') verify();
    press(new RegExp(`^${zone}구역`));
    if (site === '티켓웨이') verify();
    advance(1000);
    pickSeat();
    press('좌석 선택 완료');
    press('다음 단계');
    fireEvent.click(screen.getByLabelText('간편결제'));
    press('클릭 기록 보기');
    advance(2000);
    press('모의 예매 이어가기');
    expect(screen.getByLabelText<HTMLInputElement>('간편결제').checked).toBe(true);
    expect(screen.getByText('선점 잔여 58초')).toBeTruthy();
    press('모의 결제 완료');
    const popup = within(screen.getByRole('dialog'));
    expect(popup.getByText(amount)).toBeTruthy();
    const report = popup.getByRole('region', { name: '단계별 기록' });
    expect(report.textContent).toContain('좌석 선택1.00초');
    expect(report.textContent).toContain('결제2.00초');
    press('결과로 돌아가기');
    expect(screen.getByRole('region', { name: '단계별 기록' })).toBeTruthy();
    expect(upload).not.toHaveBeenCalled();
  });

  it('pauses the queue, handles a lost seat and expires a hidden hold', async () => {
    await renderGame(true, true);
    play(0);
    advance(2000);
    press('클릭 기록 보기');
    advance(9000);
    press('모의 예매 이어가기');
    expect(screen.getByText('고객님의 대기순서')).toBeTruthy();
    advance(1000);
    verify();
    press(/^F1구역/);
    const floor = venueSections('KSPO DOME')[0];
    press(seatName(floor, available(floor, 1, 0)[0]));
    advance(4000);
    press('좌석 선택 완료');
    expect(screen.getByRole('alert').textContent).toContain('이미 선택');
    pickSeat();
    press('좌석 선택 완료');
    press('클릭 기록 보기');
    advance(60000);
    press('모의 예매 이어가기');
    expect(screen.getByRole('alert').textContent).toContain('만료');
    expect(screen.getByRole<HTMLButtonElement>('button', { name: '좌석 선택 완료' }).disabled).toBe(true);
    pickSeat();
    press('좌석 선택 완료');
    press('다음 단계');
    press('모의 결제 완료');
    expect(screen.getByText(/대안 구역/)).toBeTruthy();
  });
});

describe('QC-07', () => {
  it('QC-07 lays out each store with its own schedule control', async () => {
    await renderGame();
    const target = () => screen.getByLabelText('예매 대상').textContent;
    const schedule = () => screen.getByRole('group', { name: '관람일' });
    expect(schedule().textContent).toContain('2026.06');
    expect(within(schedule()).getAllByRole('radio')).toHaveLength(3);
    expect(within(schedule()).getByText('15').closest('label')).toBeNull();
    fireEvent.click(within(schedule()).getByText('15'));
    expect(target()).toContain('06.12');
    fireEvent.click(screen.getByRole('radio', { name: '06.13 (토)' }));
    expect(target()).toContain('06.13');

    fireEvent.click(screen.getByRole('radio', { name: 'day25' }));
    press('공지 닫기');
    expect(schedule().textContent).toContain('2027.01');
    fireEvent.click(screen.getByRole('radio', { name: '01.10 (일)' }));
    expect(target()).toContain('01.10');

    fireEvent.click(screen.getByRole('radio', { name: 'meron' }));
    press('공지 닫기');
    fireEvent.click(screen.getByRole('radio', { name: '01.16 (토) 17:00' }));
    expect(target()).toContain('01.16');

    fireEvent.click(screen.getByRole('radio', { name: '티켓웨이' }));
    press('공지 닫기');
    expect(screen.queryByRole('group', { name: '관람일' })).toBeNull();
    fireEvent.change(screen.getByRole('combobox', { name: '관람 회차' }), { target: { value: '1' } });
    expect(target()).toContain('02.21');
  });

  it('QC-07 keeps game styling out until the round ends', async () => {
    await renderGame();
    const noGame = () => expect(screen.queryByText(/^(RANK|TOP|TIME|BEST|OPEN|TOO EARLY)/)).toBeNull();
    noGame();
    press('연습 시작');
    expect(screen.getByRole('status').textContent).toBe('티켓오픈까지');
    noGame();
    advance(3000);
    expect(screen.getByRole('status').textContent).toBe('예매 진행 중');
    noGame();
    press('예매하기');
    expect(screen.getByText('RANK #1')).toBeTruthy();
    expect(document.activeElement).toBe(screen.getByRole('region', { name: '연습 기록' }));
  });

  it('QC-07 hides the notice for the rest of the KST day', async () => {
    vi.setSystemTime(Date.parse('2026-12-30T14:00:00Z'));
    await renderGame(false);
    press('오늘 하루 열지 않기');
    expect(screen.queryByRole('dialog')).toBeNull();
    fireEvent.click(screen.getByRole('radio', { name: 'meron' }));
    expect(screen.getByRole('dialog')).toBeTruthy();
    press('공지 닫기');
    fireEvent.click(screen.getByRole('radio', { name: 'nar티켓' }));
    expect(screen.queryByRole('dialog')).toBeNull();
    press('공지 다시 보기');
    expect(screen.getByRole('dialog')).toBeTruthy();

    cleanup();
    vi.setSystemTime(Date.parse('2026-12-30T15:00:00Z'));
    await renderGame(false);
    expect(screen.getByRole('dialog')).toBeTruthy();

    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => { throw new Error('Blocked'); });
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('Blocked'); });
    press('오늘 하루 열지 않기');
    expect(screen.queryByRole('dialog')).toBeNull();
    cleanup();
    await renderGame(false);
    expect(screen.getByRole('dialog')).toBeTruthy();
  });

  it('QC-07 moves through the detail tabs with the keyboard', async () => {
    await renderGame();
    const tabs = screen.getAllByRole('tab');
    const selected = () => tabs.findIndex((tab) => tab.getAttribute('aria-selected') === 'true');
    expect(tabs).toHaveLength(3);
    fireEvent.click(tabs[1]);
    expect(selected()).toBe(1);
    expect(screen.getByRole('tabpanel').textContent).toContain('15,000석');
    fireEvent.keyDown(tabs[1], { key: 'ArrowRight' });
    expect(document.activeElement).toBe(tabs[2]);
    fireEvent.keyDown(tabs[2], { key: 'ArrowRight' });
    expect(selected()).toBe(0);
    fireEvent.keyDown(tabs[0], { key: 'ArrowLeft' });
    expect(selected()).toBe(2);
    fireEvent.keyDown(tabs[2], { key: 'Home' });
    expect(selected()).toBe(0);
    fireEvent.keyDown(tabs[0], { key: 'End' });
    fireEvent.keyDown(tabs[2], { key: 'a' });
    expect(selected()).toBe(2);
  });
});

it('QC-08 shows every seat of the chosen section', async () => {
  await renderGame(true, true);
  fireEvent.click(screen.getByRole('radio', { name: '티켓웨이' }));
  press('공지 닫기');
  play(0);
  advance(3000);
  const map = screen.getByRole('region', { name: '구역 배치도' });
  const zones = Array.from(map.querySelectorAll('[role="button"]'));
  expect(zones).toHaveLength(58);
  expect(map.textContent).toContain('전체 15,000석');

  const zone = zones.find((entry) => entry.getAttribute('aria-label')!.startsWith('5구역'))!;
  fireEvent.keyDown(zone, { key: 'a' });
  expect(screen.queryByLabelText('표시된 보안문자')).toBeNull();
  fireEvent.keyDown(zone, { key: ' ' });
  press('닫기');
  fireEvent.keyDown(screen.getByRole('button', { name: /^5구역/ }), { key: 'Enter' });
  fireEvent.change(screen.getByLabelText('문자 입력'), { target: { value: screen.getByLabelText('표시된 보안문자').textContent } });
  press('입력 완료');
  expect(seats()).toHaveLength(292);
  expect(screen.getByRole('region', { name: '좌석 배치도' }).textContent).toContain('전체 292석');

  const zoomIn = screen.getByRole<HTMLButtonElement>('button', { name: '좌석 확대' });
  const zoomOut = screen.getByRole<HTMLButtonElement>('button', { name: '좌석 축소' });
  expect(zoomOut.disabled).toBe(true);
  fireEvent.click(zoomIn);
  fireEvent.click(zoomIn);
  expect(zoomIn.disabled).toBe(true);
  fireEvent.click(zoomOut);
  expect(zoomIn.disabled || zoomOut.disabled).toBe(false);
});
