import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, renderHook, screen, waitFor, within } from '@testing-library/react';
import { StrictMode } from 'react';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import QueueWait from './QueueWait';
import RealQueue from './RealQueue';
import { checkAvailability, getConcertById } from '../api/concert';
import { enterQueue, getQueueStatus, getQueueToken, takeOverQueue, replaceQueue } from '../api/queue';
import { getRealResult, getRealRoom } from '../api/real';
import { useQueueSSE } from '../hooks/useQueueSSE';
import { useAuthStore } from '../store/authStore';
import { saveQueueTabSession } from '../utils/queueTab';
import type { QueueEnterResponse, QueueStatus } from '../types/queue';
vi.mock('../api/concert', () => ({ checkAvailability: vi.fn(), getConcertById: vi.fn() }));
vi.mock('../api/real', () => ({ getRealRoom: vi.fn(), getRealResult: vi.fn() }));
vi.mock('../api/queue', () => ({ enterQueue: vi.fn(), getQueueStatus: vi.fn(), getQueueToken: vi.fn(), replaceQueue: vi.fn(), takeOverQueue: vi.fn() }));
vi.mock('../hooks/useQueueSSE', () => ({ useQueueSSE: vi.fn() }));
const postMessage = vi.fn();
const channels: { onmessage: ((event: { data: unknown }) => void) | null }[] = [];
function Destination() { const location = useLocation(); return <div>{location.pathname}:{location.state?.queueToken}</div>; }
function show(state: unknown = { queueRequiredFor: 1 }, strict = false, pathname = '/queue/1') {
  const app = <MemoryRouter initialEntries={[{ pathname, state }]}><Routes><Route path="/queue/:concertId" element={<QueueWait />} /><Route path="*" element={<Destination />} /></Routes></MemoryRouter>;
  return render(strict ? <StrictMode>{app}</StrictMode> : app);
}
beforeEach(() => {
  localStorage.clear(); sessionStorage.clear();
  for (const mock of [enterQueue, getQueueStatus, getQueueToken, takeOverQueue, replaceQueue]) vi.mocked(mock).mockReset();
  sessionStorage.setItem('ticketvault-queue-client-id', 'owner');
  useAuthStore.setState({ user: { id: 1, name: 'Tester', email: 'test@example.com', createdAt: '', role: 'USER' } });
  channels.length = 0;
  vi.stubGlobal('BroadcastChannel', class { onmessage = null; constructor() { channels.push(this); } postMessage() {} close() {} });
  Object.defineProperty(window, 'opener', { value: { postMessage }, configurable: true });
  vi.spyOn(window, 'close').mockImplementation(() => {});
  vi.mocked(getConcertById).mockResolvedValue({ title: 'Queue concert' } as never);
});
afterEach(() => { cleanup(); vi.mocked(useQueueSSE).mockReset(); vi.unstubAllGlobals(); vi.useRealTimers(); });
describe('UX-07 대기열 입장과 재시도 / UX-08 세션 복구와 READY 소유권', () => {
  async function waiting(owner = true) {
    localStorage.clear();
    vi.mocked(checkAvailability).mockRejectedValue({ response: { status: 429 } });
    vi.mocked(enterQueue).mockResolvedValue({ uuid: 'queue', status: 'WAITING', owner, ownerClientId: owner ? 'owner' : 'another-tab', position: 1, totalWaiting: 1, estimatedWaitSeconds: 10 } as never);
    show(); await screen.findByText('현재 대기 순번');
  }
  async function update(status: string) {
    const callback = vi.mocked(useQueueSSE).mock.lastCall![1];
    await act(async () => { await callback({ uuid: 'queue', status, position: null, totalWaiting: null, estimatedWaitSeconds: null } as never); });
  }
  it('nonowner cannot claim a token and can take over or replace', async () => {
    await waiting(false); await update('READY');
    expect(getQueueToken).not.toHaveBeenCalled(); expect(screen.getByText('다른 탭에서 대기 중')).toBeTruthy();
    vi.mocked(takeOverQueue).mockRejectedValueOnce(new Error()); fireEvent.click(screen.getByRole('button', { name: '이 창에서 계속 진행' }));
    expect(await screen.findByText('예매 권한을 이 창으로 이전하지 못했습니다.')).toBeTruthy(); cleanup();
    await waiting(false); await update('READY');
    vi.spyOn(window, 'confirm').mockReturnValue(true);
    vi.mocked(replaceQueue).mockResolvedValue({ uuid: 'new', status: 'WAITING', owner: true, ownerClientId: 'owner' } as never);
    fireEvent.click(screen.getByRole('button', { name: '기존 권한을 포기하고 새 대기열로 이동' }));
    expect(await screen.findByText('현재 대기 순번')).toBeTruthy();
  });
  it('reports token failure and expiration reentry failure', async () => {
    await waiting(); vi.mocked(getQueueToken).mockRejectedValueOnce(new Error()); await update('READY');
    expect(screen.getByText('입장 토큰을 발급하지 못했습니다. 다시 시도해 주세요.')).toBeTruthy(); cleanup();
    await waiting(); vi.mocked(enterQueue).mockRejectedValueOnce(new Error()); await update('EXPIRED');
    expect(screen.getByText('만료된 대기열 세션을 다시 시작하지 못했습니다.')).toBeTruthy();
  });
  it('reenters expired sessions and handles null queue estimates', async () => {
    await waiting(); await update('WAITING'); expect(screen.getByText('00:00')).toBeTruthy();
    await update('EXPIRED'); expect(enterQueue).toHaveBeenCalledTimes(2);
  });
  it('never inherits another tab owner flag from a broadcast', async () => {
    await waiting(false);
    act(() => channels[0].onmessage?.({ data: { type: 'QUEUE_SESSION_UPDATED', entry: { uuid: 'queue', status: 'WAITING', owner: true, ownerClientId: 'another-tab' } } }));
    await update('READY');
    expect(getQueueToken).not.toHaveBeenCalled();
    expect(screen.getByText('다른 탭에서 대기 중')).toBeTruthy();
  });
  it('returns a takeover WAITING response to the waiting screen', async () => {
    await waiting(false); await update('READY');
    vi.mocked(takeOverQueue).mockResolvedValue({ uuid: 'queue', status: 'WAITING', owner: true, ownerClientId: 'owner', position: 1, totalWaiting: 2 } as never);
    fireEvent.click(screen.getByRole('button', { name: '이 창에서 계속 진행' }));
    expect(await screen.findByText('현재 대기 순번')).toBeTruthy();
  });
  it('issues the takeover READY token and reports replace failure', async () => {
    await waiting(false); await update('READY');
    vi.mocked(takeOverQueue).mockResolvedValue({ uuid: 'queue', status: 'READY', owner: true, ownerClientId: 'owner' } as never);
    vi.mocked(getQueueToken).mockResolvedValue({ token: 'takeover' } as never);
    fireEvent.click(screen.getByRole('button', { name: '이 창에서 계속 진행' }));
    expect(await screen.findByText('/booking-room/1:takeover')).toBeTruthy();
    cleanup(); await waiting(false); await update('READY');
    vi.spyOn(window, 'confirm').mockReturnValueOnce(false).mockReturnValue(true);
    const replace = screen.getByRole('button', { name: '기존 권한을 포기하고 새 대기열로 이동' });
    fireEvent.click(replace); expect(replaceQueue).not.toHaveBeenCalled();
    vi.mocked(replaceQueue).mockRejectedValueOnce(new Error()); fireEvent.click(replace);
    expect(await screen.findByText('새 대기열을 시작하지 못했습니다.')).toBeTruthy();
  });
  it('UX-08 direct access without a confirmed session returns to detail', async () => {
    show(null);
    expect(await screen.findByText('/concerts/1:')).toBeTruthy();
    expect(checkAvailability).not.toHaveBeenCalled(); expect(enterQueue).not.toHaveBeenCalled();
  });
  it('handles an immediately READY enter response', async () => {
    vi.mocked(checkAvailability).mockRejectedValue({ response: { status: 429 } });
    vi.mocked(enterQueue).mockResolvedValue({ uuid: 'queue', status: 'READY', owner: true, ownerClientId: 'owner' } as never);
    vi.mocked(getQueueToken).mockResolvedValue({ token: 'ready-token' } as never); show();
    await waitFor(() => expect(getQueueToken).toHaveBeenCalled());
    expect(await screen.findByText('/booking-room/1:ready-token')).toBeTruthy();
    expect(postMessage).not.toHaveBeenCalled(); expect(window.close).not.toHaveBeenCalled();
  });
  it('UX-07 shows entry failures and retries with the same client ID', async () => {
    vi.mocked(enterQueue).mockRejectedValue(new Error()); show();
    expect(await screen.findByText('대기열에 입장하지 못했습니다. 잠시 후 다시 시도해 주세요.')).toBeTruthy();
    const request = vi.mocked(enterQueue).mock.calls[0][0];
    vi.mocked(enterQueue).mockResolvedValue({ uuid: 'queue', status: 'WAITING', owner: true, ownerClientId: 'owner', position: 12 } as never);
    fireEvent.click(screen.getByRole('button', { name: '다시 시도' }));
    expect(await screen.findByText('12')).toBeTruthy();
    expect(vi.mocked(enterQueue).mock.calls[1][0]).toEqual(request);
    expect(checkAvailability).not.toHaveBeenCalled();
  });
  it('UX-07 immediately enters once under StrictMode without another availability request', async () => {
    let resolve!: (value: never) => void;
    vi.mocked(enterQueue).mockReturnValue(new Promise((done) => { resolve = done; }));
    show(undefined, true);
    expect(screen.getByText('대기열 입장 중')).toBeTruthy();
    await act(async () => {});
    expect(enterQueue).toHaveBeenCalledTimes(1); expect(checkAvailability).not.toHaveBeenCalled();
    await act(async () => { resolve({ uuid: 'queue', status: 'WAITING', owner: true, ownerClientId: 'owner', position: 7 } as never); });
    expect(screen.getByText('7')).toBeTruthy();
  });
  it('UX-07 bounds entry at ten seconds and ignores a late READY response', async () => {
    let resolve!: (value: never) => void;
    vi.mocked(enterQueue).mockReturnValue(new Promise((done) => { resolve = done; }));
    vi.useFakeTimers(); show();
    await act(async () => { await vi.advanceTimersByTimeAsync(10_000); });
    expect(screen.getByRole('button', { name: '다시 시도' })).toBeTruthy();
    await act(async () => { resolve({ uuid: 'queue', status: 'READY', owner: true, ownerClientId: 'owner' } as never); });
    expect(getQueueToken).not.toHaveBeenCalled();
  });
  it('UX-07 respects Retry-After before enabling a manual retry', async () => {
    vi.mocked(enterQueue).mockRejectedValue({ response: { status: 503, headers: { 'retry-after': '3' } } });
    vi.useFakeTimers(); show(); await act(async () => {});
    expect(screen.getByRole('button', { name: /3초 후/ })).toHaveProperty('disabled', true);
    await act(async () => { await vi.advanceTimersByTimeAsync(3000); });
    expect(screen.getByRole('button', { name: '다시 시도' })).toHaveProperty('disabled', false);
    expect(enterQueue).toHaveBeenCalledTimes(1);
  });
  it('UX-07 respects Retry-After as an HTTP date', async () => {
    vi.useFakeTimers(); vi.setSystemTime(new Date('2026-11-29T00:00:00Z'));
    vi.mocked(enterQueue).mockRejectedValue({ response: { status: 503, headers: { 'retry-after': 'Sun, 29 Nov 2026 00:00:03 GMT' } } });
    show(); await act(async () => {});
    expect(screen.getByRole('button', { name: /3초 후/ })).toHaveProperty('disabled', true);
    await act(async () => { await vi.advanceTimersByTimeAsync(1000); });
    expect(screen.getByRole('button', { name: /2초 후/ })).toHaveProperty('disabled', true);
    await act(async () => { await vi.advanceTimersByTimeAsync(2000); });
    expect(screen.getByRole('button', { name: '다시 시도' })).toHaveProperty('disabled', false);
    expect(enterQueue).toHaveBeenCalledTimes(1);
  });
  it.each(['WAITING', 'READY'])('UX-08 restores the stored UUID and owner on %s', async (status) => {
    saveQueueTabSession(1, { uuid: 'saved', ownerClientId: 'owner' });
    vi.mocked(getQueueStatus).mockResolvedValue({ uuid: 'saved', status, position: 8, totalWaiting: 20, estimatedWaitSeconds: 30 } as never);
    vi.mocked(getQueueToken).mockResolvedValue({ token: 'restored' } as never);
    show(null);
    if (status === 'WAITING') expect(await screen.findByText('8')).toBeTruthy();
    else expect(await screen.findByText('/booking-room/1:restored')).toBeTruthy();
    expect(getQueueStatus).toHaveBeenCalledWith('saved');
    expect(enterQueue).not.toHaveBeenCalled(); expect(checkAvailability).not.toHaveBeenCalled();
  });
  it('UX-08 restores another owner as read-only and ignores duplicate READY events', async () => {
    saveQueueTabSession(1, { uuid: 'saved', ownerClientId: 'other-tab' });
    vi.mocked(getQueueStatus).mockResolvedValue({ uuid: 'saved', status: 'READY' } as never);
    show(null); expect(await screen.findByText('다른 탭에서 대기 중')).toBeTruthy();
    expect(getQueueToken).not.toHaveBeenCalled(); cleanup();
    await waiting(); vi.mocked(getQueueToken).mockReturnValue(new Promise(() => {}));
    const callback = vi.mocked(useQueueSSE).mock.lastCall![1];
    act(() => { void callback({ uuid: 'queue', status: 'READY' } as never); void callback({ uuid: 'queue', status: 'READY' } as never); });
    expect(getQueueToken).toHaveBeenCalledTimes(1);
  });
  it.each([404, 403, 410, 'EXPIRED', 'mismatch'])('UX-08 rejects a stale stored session: %s', async (state) => {
    saveQueueTabSession(1, { uuid: 'saved', ownerClientId: 'owner' });
    if (typeof state === 'number') vi.mocked(getQueueStatus).mockRejectedValue({ response: { status: state } });
    else vi.mocked(getQueueStatus).mockResolvedValue({ uuid: state === 'mismatch' ? 'other' : 'saved', status: state === 'mismatch' ? 'WAITING' : 'EXPIRED' } as never);
    show(null); expect(await screen.findByText('/concerts/1:')).toBeTruthy();
    expect(enterQueue).not.toHaveBeenCalled(); expect(getQueueToken).not.toHaveBeenCalled();
  });
  it.each([new Error(), { response: { status: 503 } }])('UX-08 preserves a session when snapshot temporarily fails (%j)', async (failure) => {
    saveQueueTabSession(1, { uuid: 'saved', ownerClientId: 'owner' });
    vi.mocked(getQueueStatus).mockRejectedValueOnce(failure);
    show(null); expect(await screen.findByRole('button', { name: '다시 시도' })).toBeTruthy();
    expect(localStorage.getItem('ticketvault-queue-session:1')).toContain('saved');
    vi.mocked(getQueueStatus).mockResolvedValueOnce({ uuid: 'saved', status: 'WAITING', position: 8 } as never);
    fireEvent.click(screen.getByRole('button', { name: '다시 시도' }));
    expect(await screen.findByText('8')).toBeTruthy(); expect(enterQueue).not.toHaveBeenCalled();
  });
  it('UX-08 requires login before using a route decision', async () => {
    useAuthStore.setState({ user: null }); show();
    expect(await screen.findByText('/login:')).toBeTruthy(); expect(enterQueue).not.toHaveBeenCalled();
  });
  it.each(['/queue/not-a-number', '/queue/0'])('UX-08 rejects an invalid concert route: %s', async (pathname) => {
    show(null, false, pathname);
    expect(await screen.findByText('/:')).toBeTruthy();
    expect(enterQueue).not.toHaveBeenCalled(); expect(getQueueStatus).not.toHaveBeenCalled();
  });
  it('UX-08 ignores token and entry responses after unmount', async () => {
    let resolve!: (value: never) => void;
    vi.mocked(enterQueue).mockReturnValue(new Promise((done) => { resolve = done; }));
    const view = show(); view.unmount();
    await act(async () => { resolve({ uuid: 'queue', status: 'READY', owner: true, ownerClientId: 'owner' } as never); });
    expect(getQueueToken).not.toHaveBeenCalled();
  });
  it('UX-08 uses the latest stored owner after a delayed snapshot', async () => {
    let resolve!: (value: never) => void;
    saveQueueTabSession(1, { uuid: 'saved', ownerClientId: 'owner' });
    vi.mocked(getQueueStatus).mockReturnValue(new Promise((done) => { resolve = done; }));
    show(null); await act(async () => {});
    saveQueueTabSession(1, { uuid: 'saved', ownerClientId: 'other-tab' });
    await act(async () => { resolve({ uuid: 'saved', status: 'READY' } as never); });
    expect(screen.getByText('다른 탭에서 대기 중')).toBeTruthy();
    expect(getQueueToken).not.toHaveBeenCalled();
    expect(localStorage.getItem('ticketvault-queue-session:1')).toContain('other-tab');
  });
  it('UX-08 preserves a valid restored session on a token authorization failure', async () => {
    saveQueueTabSession(1, { uuid: 'saved', ownerClientId: 'owner' });
    vi.mocked(getQueueStatus).mockResolvedValue({ uuid: 'saved', status: 'READY' } as never);
    vi.mocked(getQueueToken).mockRejectedValue({ response: { status: 403 } });
    show(null); await screen.findByRole('button', { name: '다시 시도' });
    expect(screen.queryByText('/concerts/1:')).toBeNull();
    expect(localStorage.getItem('ticketvault-queue-session:1')).toContain('saved');
  });
  it('UX-08 fences a late token from a replaced session', async () => {
    let resolve!: (value: never) => void;
    await waiting();
    vi.mocked(getQueueToken).mockReturnValue(new Promise((done) => { resolve = done; }));
    const callback = vi.mocked(useQueueSSE).mock.lastCall![1];
    act(() => { callback({ uuid: 'queue', status: 'READY' } as never); });
    saveQueueTabSession(1, { uuid: 'replacement', ownerClientId: 'owner' });
    await act(async () => { resolve({ token: 'stale' } as never); });
    expect(screen.queryByText('/booking-room/1:stale')).toBeNull();
    expect(localStorage.getItem('ticketvault-queue-session:1')).toContain('replacement');
  });
  it('UX-08 preserves a replacement UUID arriving during snapshot restore', async () => {
    let resolve!: (value: never) => void;
    saveQueueTabSession(1, { uuid: 'saved', ownerClientId: 'owner' });
    vi.mocked(getQueueStatus).mockReturnValue(new Promise((done) => { resolve = done; }));
    show(null); await act(async () => {});
    saveQueueTabSession(1, { uuid: 'replacement', ownerClientId: 'other-tab' });
    await act(async () => { resolve({ uuid: 'saved', status: 'WAITING' } as never); });
    expect(screen.getByRole('button', { name: '다시 시도' })).toBeTruthy();
    expect(localStorage.getItem('ticketvault-queue-session:1')).toContain('replacement');
    expect(getQueueToken).not.toHaveBeenCalled();
  });
  it.each(['success', 'failure'])('UX-08 ignores a timed-out snapshot late %s', async (outcome) => {
    let resolve!: (value: never) => void;
    let reject!: (error: unknown) => void;
    saveQueueTabSession(1, { uuid: 'saved', ownerClientId: 'owner' });
    vi.mocked(getQueueStatus).mockReturnValue(new Promise((done, failed) => { resolve = done; reject = failed; }));
    vi.useFakeTimers(); show(null);
    await act(async () => { await vi.advanceTimersByTimeAsync(10_000); });
    expect(screen.getByRole('button', { name: '다시 시도' })).toBeTruthy();
    await act(async () => {
      if (outcome === 'success') resolve({ uuid: 'saved', status: 'READY' } as never);
      else reject({ response: { status: 404 } });
    });
    expect(screen.queryByText('/concerts/1:')).toBeNull(); expect(getQueueToken).not.toHaveBeenCalled();
    expect(localStorage.getItem('ticketvault-queue-session:1')).toContain('saved');
  });
  it('UX-08 observes ownership removal through storage events and ignores stale UUID events', async () => {
    await waiting();
    const callback = vi.mocked(useQueueSSE).mock.lastCall![1];
    await act(async () => { callback({ uuid: 'older-session', status: 'READY' } as never); });
    expect(getQueueToken).not.toHaveBeenCalled(); expect(screen.getByText('현재 대기 순번')).toBeTruthy();
    fireEvent(window, new StorageEvent('storage', { key: 'unrelated' }));
    localStorage.removeItem('ticketvault-queue-session:1');
    fireEvent(window, new StorageEvent('storage', { key: 'ticketvault-queue-session:1' }));
    await update('READY'); expect(screen.getByText('다른 탭에서 대기 중')).toBeTruthy();
    expect(getQueueToken).not.toHaveBeenCalled();
  });
  it('UX-08 ignores a late takeover response after leaving the queue', async () => {
    let resolve!: (value: never) => void;
    await waiting(false); await update('READY');
    vi.mocked(takeOverQueue).mockReturnValue(new Promise((done) => { resolve = done; }));
    fireEvent.click(screen.getByRole('button', { name: '이 창에서 계속 진행' })); cleanup();
    await act(async () => { resolve({ uuid: 'queue', status: 'READY', owner: true, ownerClientId: 'owner' } as never); });
    expect(getQueueToken).not.toHaveBeenCalled();
  });
  it('UX-08 retries the failed takeover action', async () => {
    await waiting(false); await update('READY');
    vi.mocked(takeOverQueue).mockRejectedValueOnce(new Error());
    fireEvent.click(screen.getByRole('button', { name: '이 창에서 계속 진행' }));
    const retry = await screen.findByRole('button', { name: '다시 시도' });
    vi.mocked(takeOverQueue).mockResolvedValueOnce({ uuid: 'queue', status: 'WAITING', owner: true, ownerClientId: 'owner', position: 4 } as never);
    fireEvent.click(retry);
    expect(await screen.findByText('4')).toBeTruthy();
    expect(takeOverQueue).toHaveBeenCalledTimes(2); expect(enterQueue).toHaveBeenCalledTimes(1);
  });
  it('UX-08 reconfirms replacement on retry', async () => {
    await waiting(false); await update('READY');
    const confirm = vi.spyOn(window, 'confirm').mockReturnValueOnce(true).mockReturnValueOnce(false).mockReturnValueOnce(true);
    vi.mocked(replaceQueue).mockRejectedValueOnce(new Error());
    fireEvent.click(screen.getByRole('button', { name: '기존 권한을 포기하고 새 대기열로 이동' }));
    const retry = await screen.findByRole('button', { name: '다시 시도' });
    fireEvent.click(retry); expect(replaceQueue).toHaveBeenCalledTimes(1);
    vi.mocked(replaceQueue).mockResolvedValueOnce({ uuid: 'replacement', status: 'WAITING', owner: true, ownerClientId: 'owner', position: 5 } as never);
    fireEvent.click(retry);
    expect(await screen.findByText('5')).toBeTruthy();
    expect(confirm).toHaveBeenCalledTimes(3); expect(replaceQueue).toHaveBeenCalledTimes(2); expect(enterQueue).toHaveBeenCalledTimes(1);
  });
});

describe('UIR-10 queue theme', () => {
  it('defaults to light and toggles dark mode', () => {
    const { container } = show();
    const toggle = screen.getByRole('button', { name: '다크 모드' });
    expect(container.firstElementChild?.getAttribute('data-theme')).toBe('light');
    expect(toggle.getAttribute('aria-pressed')).toBe('false');

    fireEvent.click(toggle);
    expect(container.firstElementChild?.getAttribute('data-theme')).toBe('dark');
    expect(toggle.getAttribute('aria-pressed')).toBe('true');

    fireEvent.click(toggle);
    expect(container.firstElementChild?.getAttribute('data-theme')).toBe('light');
  });
});

it('UIR-REAL-14 leaves the regular queue on its site theme', async () => {
  vi.mocked(enterQueue).mockResolvedValue({
    uuid: 'queue', status: 'WAITING', owner: true, ownerClientId: 'owner', reused: false,
    position: 9, totalWaiting: 12, estimatedWaitSeconds: 40,
  });
  show();
  expect(await screen.findByText('9')).toBeTruthy();
  expect(document.querySelector('[data-real-theme]')).toBeNull();
});

describe('UIR-11 live queue status', () => {
  it('updates position, progress, people behind and estimated wait on WAITING events', async () => {
    vi.mocked(enterQueue).mockResolvedValue({
      uuid: 'queue', status: 'WAITING', owner: true, ownerClientId: 'owner', reused: false,
      position: 9, totalWaiting: 12, estimatedWaitSeconds: 40,
    });
    show();
    expect(await screen.findByText('9')).toBeTruthy();
    expect(screen.getByText('00:40')).toBeTruthy();
    const progress = screen.getByRole('progressbar');
    expect(progress.getAttribute('aria-valuenow')).toBe('25');

    const callback = vi.mocked(useQueueSSE).mock.lastCall![1];
    await act(async () => callback({ uuid: 'queue', status: 'WAITING', position: 4, totalWaiting: 10, estimatedWaitSeconds: 7 }));
    expect(screen.getByText('4')).toBeTruthy();
    expect(progress.getAttribute('aria-valuenow')).toBe('60');
    expect(screen.getByText('앞 3명')).toBeTruthy();
    expect(screen.getByText('뒤 6명')).toBeTruthy();
    expect(screen.getByText('00:07')).toBeTruthy();
    expect(screen.getByText('새로고침해도 대기순서는 유지됩니다. 연결이 끊기거나 대기 시간이 초과되면 세션이 만료될 수 있습니다.')).toBeTruthy();
    expect(screen.getByText('순서가 되면 예매창이 자동으로 열립니다.')).toBeTruthy();
  });
});

it('UIR-MK-10 shows queue transport state and formats the real click without changing recovery', async () => {
  const actual = await vi.importActual<typeof import('../hooks/useQueueSSE')>('../hooks/useQueueSSE');
  vi.mocked(useQueueSSE).mockImplementation(actual.useQueueSSE);
  vi.useFakeTimers({ now: new Date('2026-12-12T00:05:00Z') });

  const sources: FakeEventSource[] = [];
  class FakeEventSource {
    onmessage?: (message: { data: string }) => void;
    onerror?: () => void;
    close = vi.fn();
    constructor() { sources.push(this); }
  }
  vi.stubGlobal('EventSource', FakeEventSource);

  const entry: QueueEnterResponse = {
    uuid: 'real-queue', status: 'WAITING', owner: true, ownerClientId: 'owner', reused: false,
    position: 18, totalWaiting: 50, estimatedWaitSeconds: 9,
  };
  vi.mocked(getRealRoom).mockResolvedValue({
    roomId: 42, concertId: 71, status: 'OPEN', openAt: '2026-12-12T00:00:00Z', expiresAt: '2026-12-12T00:30:00Z',
    briefing: {
      templateId: 'night', artist: '테스트 아티스트', title: '테스트 공연', venue: '테스트 공연장', flow: 'nol', imageUrl: null,
      rounds: [], targetRound: 1, targetZone: 'A', fallbackZone: 'B', seats: 500, competitors: 1001,
    },
  });
  vi.mocked(getRealResult).mockResolvedValue({
    outcome: 'NOT_FINISHED', clickMs: 1285, queuePosition: null, queueTotal: null,
    realCount: 1, botCount: 1000, seat: null, totalMs: null,
  });
  vi.mocked(getQueueStatus).mockResolvedValue(entry);
  const admission = { token: 'real-admission', concertId: 71, expiresAt: '2026-12-12T00:07:00Z' };
  vi.mocked(getQueueToken).mockResolvedValue(admission);
  function Booking() {
    const { pathname, state } = useLocation();
    return <p>{pathname}:{state?.admission?.token}</p>;
  }
  const mount = async (state: unknown) => {
    await act(async () => {
      render(
        <MemoryRouter initialEntries={[{ pathname: '/real/42/queue', state }]}>
          <Routes>
            <Route path="/real/:roomId/queue" element={<RealQueue />} />
            <Route path="/real/:roomId/booking" element={<Booking />} />
          </Routes>
        </MemoryRouter>,
      );
    });
    return within(screen.getByRole('dialog', { name: '접속 대기 중' }));
  };

  const popup = await mount({ entry });
  expect(popup.getByText('1.29초')).toBeTruthy();
  expect(popup.getByText('약 9초')).toBeTruthy();
  expect(popup.getByText('실제 참여자 1명, 봇 1,000명')).toBeTruthy();
  expect(popup.queryByText('입장 속도')).toBeNull();
  const themeToggle = popup.getByRole('button', { name: '다크 모드' });
  fireEvent.click(themeToggle);
  expect(themeToggle.getAttribute('aria-pressed')).toBe('true');
  expect(popup.getByRole('status').textContent).toBe('실시간 연결 중');
  act(() => {
    sources[0].onmessage?.({ data: 'invalid JSON' });
    sources[0].onmessage?.({ data: JSON.stringify({ ...entry, uuid: 'another-queue' }) });
  });
  expect(popup.getByRole('status').textContent).toBe('실시간 연결 중');
  act(() => sources[0].onmessage?.({ data: JSON.stringify({ ...entry, position: 15 }) }));
  expect(popup.getByRole('status').textContent).toBe('실시간 연결');
  expect(popup.getByText('15')).toBeTruthy();
  expect(popup.getByText(/새로고침해도 대기순서는 유지됩니다.*세션이 만료될 수 있습니다/)).toBeTruthy();

  cleanup();
  expect(sources[0].close).toHaveBeenCalled();
  const restored = await mount(null);
  expect(getQueueStatus).toHaveBeenCalledWith(entry.uuid);
  expect(restored.getByText('18')).toBeTruthy();
  expect(restored.getByRole('status').textContent).toBe('실시간 연결 중');
  expect(enterQueue).not.toHaveBeenCalled();

  act(() => {
    sources[1].onerror?.();
    sources[1].onerror?.();
    sources[1].onmessage?.({ data: JSON.stringify({ ...entry, position: 1 }) });
  });
  expect(sources[1].close).toHaveBeenCalledTimes(1);
  expect(restored.getByText('18')).toBeTruthy();
  expect(restored.getByRole('status').textContent).toBe('대체 조회 중');
  vi.mocked(getQueueStatus).mockResolvedValueOnce({ ...entry, position: 3 });
  await act(async () => vi.advanceTimersByTimeAsync(3000));
  expect(restored.getByText('3')).toBeTruthy();
  expect(restored.getByRole('status').textContent).toBe('대체 조회 중');

  vi.mocked(getQueueStatus).mockResolvedValueOnce({ ...entry, status: 'READY' });
  await act(async () => vi.advanceTimersByTimeAsync(3000));
  expect(getQueueToken).toHaveBeenCalledExactlyOnceWith(entry.uuid, 'owner');
  expect(screen.getByText('/real/42/booking:real-admission')).toBeTruthy();
  expect(enterQueue).not.toHaveBeenCalled();
});

it('polls without EventSource and discards an in-flight snapshot after the queue changes', async () => {
  const { useQueueSSE: useActualQueueSSE } = await vi.importActual<typeof import('../hooks/useQueueSSE')>('../hooks/useQueueSSE');
  vi.useFakeTimers({ now: new Date('2026-12-12T00:05:00Z') });
  vi.stubGlobal('EventSource', undefined);
  const onUpdate = vi.fn();
  let resolveSnapshot!: (status: QueueStatus) => void;
  vi.mocked(getQueueStatus).mockReturnValueOnce(new Promise((resolve) => { resolveSnapshot = resolve; }));
  const { result, rerender } = renderHook(({ uuid }) => useActualQueueSSE(uuid, onUpdate), { initialProps: { uuid: 'old-queue' } });
  expect(result.current).toBe('polling');
  await act(async () => vi.advanceTimersByTimeAsync(6000));
  expect(getQueueStatus).toHaveBeenCalledExactlyOnceWith('old-queue');

  const snapshot: QueueStatus = { uuid: 'old-queue', status: 'READY', position: null, totalWaiting: null, estimatedWaitSeconds: null };
  rerender({ uuid: 'new-queue' });
  await act(async () => resolveSnapshot(snapshot));
  expect(onUpdate).not.toHaveBeenCalled();

  const newSnapshot: QueueStatus = { ...snapshot, uuid: 'new-queue', status: 'WAITING', position: 1, totalWaiting: 1 };
  vi.mocked(getQueueStatus).mockResolvedValueOnce(newSnapshot);
  await act(async () => vi.advanceTimersByTimeAsync(3000));
  expect(getQueueStatus).toHaveBeenLastCalledWith('new-queue');
  expect(onUpdate).toHaveBeenCalledExactlyOnceWith(newSnapshot);
});
