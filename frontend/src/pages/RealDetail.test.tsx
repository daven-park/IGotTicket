import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { enterQueue } from '../api/queue';
import RealDetail from './RealDetail';
import { room } from '../features/real/fixtures';
import { readQueueTabSession } from '../utils/queueTab';

const { getRealRoom, useServerOffset } = vi.hoisted(() => ({ getRealRoom: vi.fn(), useServerOffset: vi.fn() }));
vi.mock('../api/real', async (importOriginal) => ({
  ...await importOriginal<typeof import('../api/real')>(),
  getRealRoom,
}));
vi.mock('../api/queue', () => ({ enterQueue: vi.fn() }));
vi.mock('../hooks/useServerOffset', () => ({ useServerOffset }));

const entry = {
  uuid: 'queue-session', position: 40, totalWaiting: 100, estimatedWaitSeconds: 1,
  status: 'WAITING', owner: true, reused: false, ownerClientId: 'browser-client',
} as const;

async function showDetail() {
  await act(async () => {
    render(
      <MemoryRouter initialEntries={['/real/42']}>
        <Routes>
          <Route path="/real/:roomId" element={<RealDetail />} />
          <Route path="/real/:roomId/queue" element={<h1>대기열 목적지</h1>} />
        </Routes>
      </MemoryRouter>,
    );
  });
}

beforeEach(() => {
  vi.useFakeTimers();
  vi.setSystemTime(Date.parse(room.openAt) - 60_000);
  useServerOffset.mockReset().mockReturnValue({ offset: 59_900, failed: false });
  getRealRoom.mockReset().mockResolvedValue(room);
  vi.mocked(enterQueue).mockReset().mockResolvedValue(entry);
  sessionStorage.setItem('ticketvault-queue-client-id', entry.ownerClientId);
});
afterEach(() => {
  cleanup();
  vi.useRealTimers();
  sessionStorage.clear();
  localStorage.clear();
});

describe('UIR-REAL-06', () => {
  it('shows the concert briefing, all rounds and the mission', async () => {
    await showDetail();

    expect(getRealRoom).toHaveBeenCalledWith(42);
    expect(screen.getByRole('heading', { name: room.briefing.title, level: 1 })).toBeTruthy();
    expect(screen.getByText(room.briefing.artist)).toBeTruthy();
    expect(screen.getByText(room.briefing.venue)).toBeTruthy();
    expect(screen.getByText('300석 / 1,001명')).toBeTruthy();
    expect(screen.getByText('티켓오픈 20:00')).toBeTruthy();
    expect(screen.getByRole('timer', { name: '남은 방 시간' }).textContent).toBe('30:01');
    expect(screen.getByText('공연 정보는 예매창에서 다시 보이지 않습니다')).toBeTruthy();

    const calendar = screen.getByRole('group', { name: '2027년 1월' });
    expect(within(calendar).getAllByRole('button').map((button) => button.getAttribute('aria-label'))).toEqual([
      '1월 15일 금요일', '1월 16일 토요일', '1월 17일 일요일',
    ]);
    fireEvent.click(within(calendar).getByRole('button', { name: '1월 17일 일요일' }));
    expect(within(screen.getByRole('region', { name: '예매' })).getByText('3회차 1월 17일 일요일 17:00')).toBeTruthy();
    const mission = within(screen.getByRole('region', { name: '이번 미션' }));
    expect(mission.getByText('2회차 1월 16일 토요일 18:00')).toBeTruthy();
    expect(mission.getByText('VIP 구역')).toBeTruthy();
    expect(mission.getByText('B 구역')).toBeTruthy();
  });

  it('shows server time and enables booking at openAt', async () => {
    await showDetail();

    expect(screen.getByRole('timer', { name: '서버 시간' }).textContent).toBe('19:59:59.900');
    expect(screen.getByRole('timer', { name: '오픈까지' }).textContent).toBe('00:00.100');
    const beforeOpen = screen.getByRole<HTMLButtonElement>('button', { name: '20:00 오픈 예정' });
    expect(beforeOpen.disabled).toBe(true);
    fireEvent.click(beforeOpen);
    expect(enterQueue).not.toHaveBeenCalled();

    act(() => vi.advanceTimersByTime(100));
    const book = screen.getByRole<HTMLButtonElement>('button', { name: '예매하기' });
    expect(book.disabled).toBe(false);
    await act(async () => fireEvent.click(book));
    expect(enterQueue).toHaveBeenCalledExactlyOnceWith({ concertId: room.concertId, clientId: entry.ownerClientId });
    expect(readQueueTabSession(room.concertId)).toEqual({ uuid: entry.uuid, ownerClientId: entry.ownerClientId });
    expect(screen.getByRole('heading', { name: '대기열 목적지' })).toBeTruthy();
  });

  it('shows the fixed running time, age rating and a CSS poster generated from the title', async () => {
    await showDetail();

    expect(screen.getByText('150분')).toBeTruthy();
    expect(screen.getByText('8세 이상')).toBeTruthy();
    expect(screen.getByText('VIP 165,000원')).toBeTruthy();
    expect(screen.getByText('R 143,000원')).toBeTruthy();
    expect(screen.getByText('S 121,000원')).toBeTruthy();
    const poster = screen.getByRole('img', { name: room.briefing.title });
    expect(poster.textContent).toBe(room.briefing.title);
    expect(poster.tagName).not.toBe('IMG');
    expect(poster.style.getPropertyValue('--poster-hue')).not.toBe('');

    fireEvent.click(screen.getByRole('button', { name: '좌석배치도' }));
    expect(screen.getByRole('img', { name: '공연장 구역 배치도' })).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: '예매안내' }));
    expect(screen.getByText('일반 1매를 예매할 수 있습니다.')).toBeTruthy();
  });

  it('keeps booking disabled when the server clock cannot synchronize', async () => {
    useServerOffset.mockReturnValue({ offset: null, failed: true });
    await showDetail();

    expect(screen.getByText('서버 시간 확인 실패')).toBeTruthy();
    expect(screen.getByRole<HTMLButtonElement>('button', { name: '20:00 오픈 예정' }).disabled).toBe(true);
  });

  it('keeps booking disabled after the room expires', async () => {
    vi.setSystemTime(Date.parse(room.expiresAt));
    await showDetail();

    expect(screen.getByRole<HTMLButtonElement>('button', { name: '방 종료' }).disabled).toBe(true);
    expect(enterQueue).not.toHaveBeenCalled();
  });

  it('allows another attempt when queue entry is rejected before open', async () => {
    vi.mocked(enterQueue).mockRejectedValueOnce({ response: { data: { code: 'TICKET_NOT_OPEN' } } });
    await showDetail();
    act(() => vi.advanceTimersByTime(100));

    await act(async () => fireEvent.click(screen.getByRole('button', { name: '예매하기' })));
    expect(screen.getByRole('alert').textContent).toBe('아직 예매가 열리지 않았습니다.');
    expect(readQueueTabSession(room.concertId)).toBeNull();

    await act(async () => fireEvent.click(screen.getByRole('button', { name: '예매하기' })));
    expect(screen.getByRole('heading', { name: '대기열 목적지' })).toBeTruthy();
  });

  it('shows a lobby link when the room cannot be loaded', async () => {
    getRealRoom.mockRejectedValueOnce(new Error('Unavailable'));
    await showDetail();

    expect(screen.getByRole('alert').textContent).toBe('공연 정보를 불러오지 못했습니다.');
    expect(screen.getByRole('link', { name: '실전 모의 티켓팅' }).getAttribute('href')).toBe('/real');
  });

  it('closes booking when the queue API reports that the room has ended', async () => {
    vi.mocked(enterQueue).mockRejectedValueOnce({ response: { data: { code: 'REAL_ROOM_CLOSED' } } });
    await showDetail();
    act(() => vi.advanceTimersByTime(100));

    await act(async () => fireEvent.click(screen.getByRole('button', { name: '예매하기' })));
    expect(screen.getByRole<HTMLButtonElement>('button', { name: '방 종료' }).disabled).toBe(true);
    expect(readQueueTabSession(room.concertId)).toBeNull();
  });

  it('offers a retry after a queue network error', async () => {
    useServerOffset.mockReturnValue({ offset: 60_000, failed: false });
    vi.mocked(enterQueue).mockRejectedValueOnce(new Error('Unavailable'));
    await showDetail();
    await act(async () => fireEvent.click(screen.getByRole('button', { name: '예매하기' })));
    expect(screen.getByRole('alert').textContent).toBe('대기열에 입장하지 못했습니다. 다시 시도해 주세요.');
    expect(screen.getByRole<HTMLButtonElement>('button', { name: '예매하기' }).disabled).toBe(false);
  });
});
