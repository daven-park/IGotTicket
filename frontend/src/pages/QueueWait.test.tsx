import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import QueueWait from './QueueWait';
import { checkAvailability, getConcertById } from '../api/concert';
import { enterQueue, getQueueToken, takeOverQueue, replaceQueue } from '../api/queue';
import { useQueueSSE } from '../hooks/useQueueSSE';
vi.mock('../api/concert', () => ({ checkAvailability: vi.fn(), getConcertById: vi.fn() }));
vi.mock('../api/queue', () => ({ enterQueue: vi.fn(), getQueueToken: vi.fn(), replaceQueue: vi.fn(), takeOverQueue: vi.fn() }));
vi.mock('../hooks/useQueueSSE', () => ({ useQueueSSE: vi.fn() }));
const postMessage = vi.fn();
const channels: { onmessage: ((event: { data: unknown }) => void) | null }[] = [];
function show() { render(<MemoryRouter initialEntries={['/queue/1']}><Routes><Route path="/queue/:concertId" element={<QueueWait />} /></Routes></MemoryRouter>); }
beforeEach(() => {
  localStorage.clear(); sessionStorage.clear();
  channels.length = 0;
  vi.stubGlobal('BroadcastChannel', class { onmessage = null; constructor() { channels.push(this); } postMessage() {} close() {} });
  Object.defineProperty(window, 'opener', { value: { postMessage }, configurable: true });
  vi.spyOn(window, 'close').mockImplementation(() => {});
  vi.mocked(getConcertById).mockResolvedValue({ title: 'Queue concert' } as never);
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });
describe('UX-02 queue admission', () => {
  async function waiting(owner = true) {
    vi.mocked(checkAvailability).mockRejectedValue({ response: { status: 429 } });
    vi.mocked(enterQueue).mockResolvedValue({ uuid: 'queue', status: 'WAITING', owner, ownerClientId: 'owner', position: 1, totalWaiting: 1, estimatedWaitSeconds: 10 } as never);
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
    await waitFor(() => expect(postMessage).toHaveBeenCalledWith({ type: 'QUEUE_ADMITTED', token: 'takeover', concertId: 1 }, window.location.origin));
    cleanup(); await waiting(false); await update('READY');
    vi.spyOn(window, 'confirm').mockReturnValueOnce(false).mockReturnValue(true);
    const replace = screen.getByRole('button', { name: '기존 권한을 포기하고 새 대기열로 이동' });
    fireEvent.click(replace); expect(replaceQueue).not.toHaveBeenCalled();
    vi.mocked(replaceQueue).mockRejectedValueOnce(new Error()); fireEvent.click(replace);
    expect(await screen.findByText('새 대기열을 시작하지 못했습니다.')).toBeTruthy();
  });
  it('bypasses queue when capacity is available', async () => {
    vi.mocked(checkAvailability).mockResolvedValue({} as never); show();
    await waitFor(() => expect(postMessage).toHaveBeenCalledWith({ type: 'QUEUE_ADMITTED', token: null, concertId: 1 }, window.location.origin));
    expect(window.close).toHaveBeenCalled();
  });
  it('handles an immediately READY enter response', async () => {
    vi.mocked(checkAvailability).mockRejectedValue({ response: { status: 429 } });
    vi.mocked(enterQueue).mockResolvedValue({ uuid: 'queue', status: 'READY', owner: true, ownerClientId: 'owner' } as never);
    vi.mocked(getQueueToken).mockResolvedValue({ token: 'ready-token' } as never); show();
    await waitFor(() => expect(getQueueToken).toHaveBeenCalled());
    expect(postMessage).toHaveBeenCalledWith({ type: 'QUEUE_ADMITTED', token: 'ready-token', concertId: 1 }, window.location.origin);
  });
  it('shows availability and entry failures', async () => {
    vi.mocked(checkAvailability).mockRejectedValue({ response: { status: 503 } }); show();
    expect(await screen.findByText('입장 가능 여부를 확인하지 못했습니다. 잠시 후 다시 시도해 주세요.')).toBeTruthy(); cleanup();
    vi.mocked(checkAvailability).mockRejectedValue({ response: { status: 429 } });
    vi.mocked(enterQueue).mockRejectedValue(new Error()); show();
    expect(await screen.findByText('대기열에 입장하지 못했습니다. 잠시 후 다시 시도해 주세요.')).toBeTruthy();
  });
});
