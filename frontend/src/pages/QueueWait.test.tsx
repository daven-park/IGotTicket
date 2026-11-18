import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import QueueWait from './QueueWait';
import { checkAvailability, getConcertById } from '../api/concert';
import { enterQueue, getQueueToken } from '../api/queue';
vi.mock('../api/concert', () => ({ checkAvailability: vi.fn(), getConcertById: vi.fn() }));
vi.mock('../api/queue', () => ({ enterQueue: vi.fn(), getQueueToken: vi.fn(), replaceQueue: vi.fn(), takeOverQueue: vi.fn() }));
vi.mock('../hooks/useQueueSSE', () => ({ useQueueSSE: vi.fn() }));
const postMessage = vi.fn();
function show() { render(<MemoryRouter initialEntries={['/queue/1']}><Routes><Route path="/queue/:concertId" element={<QueueWait />} /></Routes></MemoryRouter>); }
beforeEach(() => {
  localStorage.clear(); sessionStorage.clear();
  vi.stubGlobal('BroadcastChannel', class { onmessage = null; postMessage() {} close() {} });
  Object.defineProperty(window, 'opener', { value: { postMessage }, configurable: true });
  vi.spyOn(window, 'close').mockImplementation(() => {});
  vi.mocked(getConcertById).mockResolvedValue({ title: 'Queue concert' } as never);
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });
describe('UX-02 queue admission', () => {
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
