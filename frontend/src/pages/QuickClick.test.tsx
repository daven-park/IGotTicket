import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { postResult } from '../api/practice';
import { getServerTime } from '../api/time';
import { __resetServerOffsetForTests } from '../hooks/useServerOffset';
import { useAuthStore } from '../store/authStore';
import QuickClick from './QuickClick';

vi.mock('../api/practice', () => ({ postResult: vi.fn() }));
vi.mock('../api/time', () => ({ getServerTime: vi.fn() }));

const storageKey = 'igt.quickClick.v1';
const start = new Date(2026, 0, 15).getTime();
const sync = vi.mocked(getServerTime);
const upload = vi.mocked(postResult);

function signIn() {
  useAuthStore.setState({
    user: { id: 1, email: 'player@example.test', name: 'Player', role: 'USER', createdAt: '' },
  });
}

async function renderGame() {
  await act(async () => { render(<QuickClick />); });
}

function press(name: string) {
  fireEvent.click(screen.getByRole('button', { name }));
}

function advance(ms: number) {
  act(() => { vi.advanceTimersByTime(ms); });
}

function play(ms: number, startLabel = '시작') {
  press(startLabel);
  advance(3000 + ms);
  press('예매하기');
}

function stored() {
  return JSON.parse(localStorage.getItem(storageKey) ?? 'null');
}

beforeEach(() => {
  __resetServerOffsetForTests();
  vi.useFakeTimers();
  vi.setSystemTime(start);
  localStorage.clear();
  useAuthStore.setState({ user: null });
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

    press('시작');
    const booking = screen.getByRole('button', { name: '예매하기' });
    expect(booking.getAttribute('aria-disabled')).toBe('true');
    expect(screen.getByText('3')).toBeTruthy();
    advance(1000);
    expect(screen.getByText('2')).toBeTruthy();
    advance(1999);
    expect(screen.getByText('1')).toBeTruthy();
    expect(booking.getAttribute('aria-disabled')).toBe('true');

    advance(1);
    expect(booking.getAttribute('aria-disabled')).not.toBe('true');
    expect((booking as HTMLButtonElement).disabled).toBe(false);
    advance(3512);
    press('예매하기');

    expect(screen.getByText('3.512초', { selector: 'p' })).toBeTruthy();
    expect(screen.getByText('10,000명 중 2,962위')).toBeTruthy();
    expect(screen.getByText('상위 30%')).toBeTruthy();
    expect(screen.getByText('실제 1명 · 가상 9,999명')).toBeTruthy();
  });

  it('fails the round when clicked before open', async () => {
    signIn();
    await renderGame();
    press('시작');
    advance(2999);
    press('예매하기');
    advance(120001);

    expect(screen.getByText('아직 열리지 않았습니다')).toBeTruthy();
    expect(screen.getByRole('button', { name: '다시 하기' })).toBeTruthy();
    expect(stored()).toBeNull();
    expect(upload).not.toHaveBeenCalled();
  });

  it('starts a new round from the retry button', async () => {
    await renderGame();
    play(500);
    expect(screen.getByText('10,000명 중 488위')).toBeTruthy();
    press('다시 하기');

    expect(screen.queryByText('10,000명 중 488위')).toBeNull();
    expect(screen.getByText('3')).toBeTruthy();
    advance(3000);
    press('예매하기');
    expect(screen.getByText('10,000명 중 1위')).toBeTruthy();
  });

  it('waits for the sync attempt to finish before starting', async () => {
    let resolveSample: (serverMs: number) => void = () => {};
    sync.mockImplementationOnce(() => new Promise((resolve) => { resolveSample = resolve; }));
    await renderGame();
    const startButton = screen.getByRole<HTMLButtonElement>('button', { name: '시작' });
    expect(startButton.disabled).toBe(true);

    await act(async () => { resolveSample(start + 1234); });
    expect(startButton.disabled).toBe(false);
    play(214);
    expect(screen.getByText('10,000명 중 212위')).toBeTruthy();
  });

  it('uses device time and shows a notice when all sync samples fail', async () => {
    sync.mockRejectedValue(new Error('Time unavailable'));
    await renderGame();

    expect(screen.getByText('서버 시간 확인 실패')).toBeTruthy();
    expect(screen.getByText(/기기 시간/)).toBeTruthy();
    play(214);
    expect(screen.getByText('10,000명 중 212위')).toBeTruthy();
  });

  it('ranks an untouched round last after 120 seconds without uploading it', async () => {
    signIn();
    await renderGame();
    press('시작');
    advance(122999);
    expect(screen.getByRole('button', { name: '예매하기' })).toBeTruthy();
    advance(1);

    expect(screen.getByText('120.001초', { selector: 'p' })).toBeTruthy();
    expect(screen.getByText('10,000명 중 10,000위')).toBeTruthy();
    expect(stored().records).toEqual([{ ms: 120001, at: start + 1234 + 123000 }]);
    expect(upload).not.toHaveBeenCalled();
  });

  it('uses the click timestamp when the countdown timer has not run', async () => {
    await renderGame();
    press('시작');
    vi.setSystemTime(start + 3214);
    press('예매하기');

    expect(screen.getByText('10,000명 중 212위')).toBeTruthy();
  });

  it('uses the timeout result when a click arrives after the deadline before the timer runs', async () => {
    signIn();
    await renderGame();
    press('시작');
    advance(3000);
    vi.setSystemTime(start + 123500);
    press('예매하기');

    expect(screen.getByText('10,000명 중 10,000위')).toBeTruthy();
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
      play(ms, '다시 하기');
      records.push({ ms, at: Date.now() + 1234 });
      expect(stored()).toEqual({ records: records.slice(-20), best });
    }

    cleanup();
    await renderGame();
    expect(screen.getByText('내 최고 기록')).toBeTruthy();
    expect(screen.getByText('0.050초')).toBeTruthy();

    play(25);
    expect(stored().best).toEqual({ ms: 25, at: Date.now() + 1234 });
  });

  it('uploads the record for logged-in users only', async () => {
    await renderGame();
    play(4000);
    expect(upload).not.toHaveBeenCalled();

    act(signIn);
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
    press('시작');
    advance(6512);
    await act(async () => { press('예매하기'); });

    expect(screen.getByText('기록 업로드 실패')).toBeTruthy();
    expect(screen.getByText('10,000명 중 2,962위')).toBeTruthy();
    expect(stored().best.ms).toBe(3512);
  });

  it('keeps the result and session best visible when storage is unavailable', async () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => { throw new Error('Blocked'); });
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new Error('Blocked'); });
    await renderGame();
    play(214);
    play(3512, '다시 하기');

    expect(screen.getByText('0.214초')).toBeTruthy();
    expect(screen.getByText('10,000명 중 2,962위')).toBeTruthy();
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
    expect(screen.getByText('10,000명 중 2,962위')).toBeTruthy();
  });
});
