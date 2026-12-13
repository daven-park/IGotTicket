import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { AppRoutes } from '../AppRoutes';
import { createBooking } from '../api/booking';
import { getSeats } from '../api/concert';
import { enterQueue, getQueueStatus, getQueueToken } from '../api/queue';
import { getRealResult, getRealRoom } from '../api/real';
import { useQueueSSE } from '../hooks/useQueueSSE';
import { useAuthStore } from '../store/authStore';
import { saveQueueTabSession } from '../utils/queueTab';
import type { Booking } from '../types/booking';
import type { Seat } from '../types/concert';
import type { QueueEnterResponse } from '../types/queue';
import type { RealFlow, RealResult, RealRoom } from '../types/real';

vi.mock('../api/booking', () => ({ createBooking: vi.fn() }));
vi.mock('../api/concert', () => ({ getSeats: vi.fn(), getConcertById: vi.fn() }));
vi.mock('../api/queue', () => ({
  enterQueue: vi.fn(), getQueueStatus: vi.fn(), getQueueToken: vi.fn(), replaceQueue: vi.fn(), takeOverQueue: vi.fn(),
}));
vi.mock(import('../api/real'), async (importOriginal) => ({
  ...await importOriginal(), getRealRoom: vi.fn(), getRealResult: vi.fn(),
}));
vi.mock('../api/time', () => ({ getServerTime: vi.fn(async () => Date.now()) }));
vi.mock('../hooks/useQueueSSE', () => ({ useQueueSSE: vi.fn() }));

const room: RealRoom = {
  roomId: 42, concertId: 71, status: 'OPEN', openAt: '2026-12-12T00:00:00Z', expiresAt: '2026-12-12T00:30:00Z',
  briefing: {
    templateId: 'last-train', artist: '노을빛 소년단', title: 'LAST TRAIN', venue: 'KSPO DOME', flow: 'nol', imageUrl: null,
    rounds: [
      { round: 1, startsAt: '2027-01-15T19:00:00+09:00' },
      { round: 2, startsAt: '2027-01-16T18:00:00+09:00' },
      { round: 3, startsAt: '2027-01-17T17:00:00+09:00' },
    ],
    targetRound: 2, targetZone: 'A', fallbackZone: 'B', seats: 300, competitors: 1001,
  },
};
const seat: Seat = { id: 501, concertId: 71, section: 'A', row: '1', number: 1, grade: 'R', status: 'AVAILABLE', price: 143000 };
const sold: Seat = { ...seat, id: 502, number: 2, status: 'SOLD' };
const openVip: Seat = { ...seat, id: 503, section: 'VIP', grade: 'VIP', price: 165000 };
const pending: RealResult = { outcome: 'NOT_FINISHED', clickMs: null, queuePosition: null, queueTotal: null, realCount: 1, botCount: 1000, seat: null, totalMs: null };
const success: RealResult = { ...pending, outcome: 'SUCCESS', clickMs: 214, queuePosition: 31, queueTotal: 1001, seat: { section: 'A', row: '1', number: 1, grade: 'R' }, totalMs: 12430 };
const entry: QueueEnterResponse = { uuid: 'real-queue', status: 'WAITING', position: 9, totalWaiting: 20, estimatedWaitSeconds: 8, owner: true, ownerClientId: 'owner', reused: false };
let admission: { token: string; concertId: number; expiresAt: string };

beforeEach(() => {
  vi.resetAllMocks();
  localStorage.clear();
  sessionStorage.clear();
  sessionStorage.setItem('ticketvault-queue-client-id', 'owner');
  vi.stubGlobal('BroadcastChannel', class { postMessage() {} close() {} });
  useAuthStore.setState({ user: { id: 1, name: 'Tester', email: 'tester@example.com', createdAt: '', role: 'USER' } });
  admission = { token: 'test-admission', concertId: 71, expiresAt: new Date(Date.now() + 120_000).toISOString() };
  vi.mocked(getRealRoom).mockResolvedValue(room);
  vi.mocked(getRealResult).mockResolvedValue(pending);
  vi.mocked(getSeats).mockResolvedValue([seat, sold, openVip]);
  vi.mocked(getQueueToken).mockResolvedValue(admission);
});
afterEach(() => { cleanup(); vi.unstubAllGlobals(); useAuthStore.getState().clearAuth(); });

function show(page: 'queue' | 'booking' | 'result', state: unknown = null) {
  render(<MemoryRouter initialEntries={[{ pathname: `/real/42/${page}`, state }]}><AppRoutes /></MemoryRouter>);
}

function click(name: string | RegExp) {
  fireEvent.click(screen.getByRole('button', { name }));
}

async function start(flow: RealFlow = 'nol', round = 2) {
  vi.mocked(getRealRoom).mockResolvedValue({ ...room, briefing: { ...room.briefing, flow } });
  show('booking', { admission });
  fireEvent.click(await screen.findByRole('button', { name: new RegExp(`^${round}회차`) }));
  click('다음');
}

async function solveCaptcha() {
  const dialog = await screen.findByRole('dialog', { name: '보안문자' });
  const code = within(dialog).getByLabelText('표시된 보안문자').textContent;
  fireEvent.change(within(dialog).getByRole('textbox', { name: '보안문자 입력' }), { target: { value: code } });
  click('입력 완료');
}

async function selectSeat() {
  await solveCaptcha();
  fireEvent.click(await screen.findByRole('button', { name: /A 구역/ }));
  click('A 구역 1행 1번');
  click('다음');
}

describe('UIR-REAL-07 real booking window', () => {
  it('opens the booking window on READY and follows the preset without the mission', async () => {
    vi.mocked(getRealResult).mockResolvedValue({ ...pending, clickMs: 214 });
    show('queue', { entry });
    const popup = await screen.findByRole('dialog', { name: '접속 대기 중' });
    expect(await within(popup).findByText('고객님의 대기순서')).toBeTruthy();
    expect(await within(popup).findByText('214 ms')).toBeTruthy();
    expect(within(popup).getByText('실제 참여자 1명, 봇 1,000명')).toBeTruthy();
    expect(enterQueue).not.toHaveBeenCalled();

    const update = vi.mocked(useQueueSSE).mock.lastCall![1];
    await act(async () => update({ ...entry, status: 'READY' }));

    expect(await screen.findByRole('navigation', { name: '예매 단계' })).toBeTruthy();
    expect(screen.getByRole('complementary', { name: '예매 정보' })).toBeTruthy();
    expect(screen.getByText('예매 가능 시간')).toBeTruthy();
    expect(screen.getByText('2027년 1월')).toBeTruthy();
    expect(screen.queryByText(/미션|목표 회차|대체 구역/)).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: /^2회차/ }));
    click('다음');
    expect(await screen.findByRole('dialog', { name: '보안문자' })).toBeTruthy();
    expect(screen.queryByRole('region', { name: '구역 미니맵' })).toBeNull();
    expect(getQueueToken).toHaveBeenCalledWith('real-queue', 'owner');
  });

  it('moves only the captcha between the two positions in the seat step', async () => {
    await start('yes24');
    const dialog = await screen.findByRole('dialog', { name: '보안문자' });
    click('입력 완료');
    expect(within(dialog).getByRole('alert').textContent).toContain('보안문자');
    expect(screen.queryByRole('region', { name: '구역 미니맵' })).toBeNull();
    await solveCaptcha();
    expect(await screen.findByRole('region', { name: '구역 미니맵' })).toBeTruthy();
    cleanup();

    await start('melon');
    fireEvent.click(await screen.findByRole('button', { name: /A 구역/ }));
    expect(screen.queryByRole('region', { name: '좌석 배치도' })).toBeNull();
    await solveCaptcha();
    expect(await screen.findByRole('region', { name: '좌석 배치도' })).toBeTruthy();
  });

  it('shows the zone minimap within the seat step for melon', async () => {
    await start('melon');
    const map = await screen.findByRole('region', { name: '구역 미니맵' });
    expect(within(map).getByText('STAGE')).toBeTruthy();
    expect((within(map).getByRole('button', { name: /F 구역/ }) as HTMLButtonElement).disabled).toBe(true);
    expect(screen.queryByRole('dialog', { name: '보안문자' })).toBeNull();
    const bar = screen.getByRole('navigation', { name: '예매 단계' });
    expect(within(bar).getAllByRole('listitem')).toHaveLength(4);
    expect(within(bar).getByText('좌석 선택').closest('li')?.getAttribute('aria-current')).toBe('step');
  });

  it('shows the price without a payment step before confirmation', async () => {
    await start();
    await selectSeat();
    expect(screen.getByText('일반 1매')).toBeTruthy();
    expect(screen.getByText('143,000원')).toBeTruthy();
    expect(screen.getByText('결제는 없습니다')).toBeTruthy();
    click('다음');
    expect(screen.getByRole('heading', { name: '예매 확인' })).toBeTruthy();
    expect(screen.queryByRole('button', { name: /결제/ })).toBeNull();
    expect(createBooking).not.toHaveBeenCalled();
  });

  it('shows the no-seats message for a different round and lets the user go back', async () => {
    await start('nol', 1);
    expect(screen.getByRole('alert').textContent).toBe('선택한 회차의 좌석이 없습니다');
    expect(getSeats).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole('button', { name: /^2회차/ }));
    click('다음');
    expect(await screen.findByRole('dialog', { name: '보안문자' })).toBeTruthy();
  });

  it('loads live seats for the target round and confirms with the queue token', async () => {
    vi.mocked(createBooking).mockResolvedValue({ id: 890 } as Booking);
    vi.mocked(getRealResult).mockResolvedValue(success);
    await start();
    await solveCaptcha();
    fireEvent.click(await screen.findByRole('button', { name: /A 구역/ }));
    expect(getSeats).toHaveBeenCalledWith(71);
    expect((screen.getByRole('button', { name: 'A 구역 1행 2번' }) as HTMLButtonElement).disabled).toBe(true);
    const available = screen.getByRole('button', { name: 'A 구역 1행 1번' });
    fireEvent.click(available);
    expect(available.getAttribute('aria-pressed')).toBe('true');
    click('다음');
    click('다음');
    click('예매 확정');

    expect(await screen.findByRole('heading', { name: '예매 성공' })).toBeTruthy();
    expect(screen.getByText('890')).toBeTruthy();
    expect(createBooking).toHaveBeenCalledWith({ concertId: 71, seatId: 501 }, admission.token);
  });

  it('shows the sold-out result when no seats remain', async () => {
    vi.mocked(getSeats).mockResolvedValue([sold]);
    vi.mocked(getRealResult).mockResolvedValue({ ...pending, outcome: 'SOLD_OUT' });
    await start();
    expect(await screen.findByRole('heading', { name: '좌석 매진' })).toBeTruthy();
    expect(createBooking).not.toHaveBeenCalled();
  });
});

describe('UIR-REAL-08 results', () => {
  it('shows click time, queue position, participant counts, seat and total time', async () => {
    vi.mocked(getRealResult).mockResolvedValue(success);
    show('result');
    expect(await screen.findByRole('heading', { name: '예매 성공' })).toBeTruthy();
    expect(screen.getByText('214 ms')).toBeTruthy();
    expect(screen.getByText('1,001명 중 31번째 (실제 1, 봇 1,000)')).toBeTruthy();
    expect(screen.getByText('R석 A 구역 1행 1번')).toBeTruthy();
    expect(screen.getByText('12.430초')).toBeTruthy();
    expect(screen.getByRole('link', { name: '로비로' }).getAttribute('href')).toBe('/real');
    expect(screen.getByRole('link', { name: '다시 도전' }).getAttribute('href')).toBe('/real');
  });

  it('shows an unfinished result without a seat or total time', async () => {
    show('result');
    expect(await screen.findByRole('heading', { name: '예매 미완료' })).toBeTruthy();
    expect(screen.getByText('클릭 기록').nextElementSibling?.textContent).toBe('—');
    expect(screen.getByText('대기열 순번').nextElementSibling?.textContent).toBe('—');
    expect(screen.getByText('확보 좌석').nextElementSibling?.textContent).toBe('—');
    expect(screen.getByText('총 소요 시간').nextElementSibling?.textContent).toBe('—');
  });
});

describe('UIR-REAL-11 queue admission and booking conflicts', () => {
  it('requires the queue admission before showing the booking form', async () => {
    show('booking');
    expect(await screen.findByRole('link', { name: '공연 상세로' })).toBeTruthy();
    expect(screen.queryByRole('navigation', { name: '예매 단계' })).toBeNull();
    expect(getSeats).not.toHaveBeenCalled();
    expect(createBooking).not.toHaveBeenCalled();
  });

  it('refreshes the same zone after a seat conflict and lets the user pick again', async () => {
    vi.mocked(createBooking).mockRejectedValueOnce({ response: { status: 409, data: { message: '이미 판매된 좌석입니다.' } } });
    vi.mocked(getSeats).mockResolvedValueOnce([seat, sold, openVip])
      .mockResolvedValueOnce([{ ...seat, status: 'SOLD' }, { ...sold, status: 'AVAILABLE' }, openVip]);
    await start();
    await selectSeat();
    click('다음');
    click('예매 확정');

    expect(await screen.findByText('이미 판매된 좌석입니다.')).toBeTruthy();
    expect(await screen.findByRole('region', { name: '좌석 배치도' })).toBeTruthy();
    expect((screen.getByRole('button', { name: 'A 구역 1행 1번' }) as HTMLButtonElement).disabled).toBe(true);
    expect((screen.getByRole('button', { name: 'A 구역 1행 2번' }) as HTMLButtonElement).disabled).toBe(false);
  });

  it('shows the sold-out result after a conflict exhausts all seats', async () => {
    vi.mocked(createBooking).mockRejectedValueOnce({ response: { status: 409 } });
    vi.mocked(getSeats).mockResolvedValueOnce([seat]).mockResolvedValueOnce([{ ...seat, status: 'SOLD' }]);
    vi.mocked(getRealResult).mockResolvedValue({ ...pending, outcome: 'SOLD_OUT' });
    await start();
    await selectSeat();
    click('다음');
    click('예매 확정');
    expect(await screen.findByRole('heading', { name: '좌석 매진' })).toBeTruthy();
  });
});


describe('UIR-REAL-07 recovery and navigation', () => {
  it('restores a saved real-mode session without entering again', async () => {
    saveQueueTabSession(71, { uuid: entry.uuid, ownerClientId: entry.ownerClientId });
    vi.mocked(getQueueStatus).mockResolvedValue(entry);
    show('queue');

    const popup = await screen.findByRole('dialog', { name: '접속 대기 중' });
    expect(await within(popup).findByText('9')).toBeTruthy();
    expect(within(popup).getByText('내 클릭 기록').nextElementSibling?.textContent).toBe('—');
    expect(getQueueStatus).toHaveBeenCalledWith(entry.uuid);
    expect(enterQueue).not.toHaveBeenCalled();
  });

  it('retries seat loading and returns through the previous booking steps', async () => {
    vi.mocked(getSeats).mockRejectedValueOnce(new Error('mock network failure'));
    await start();
    await solveCaptcha();
    expect(await screen.findByText('좌석을 불러오지 못했습니다.')).toBeTruthy();
    click('다시 시도');
    fireEvent.click(await screen.findByRole('button', { name: /A 구역/ }));
    click('구역 다시 선택');
    click(/VIP 구역/);
    click('VIP 구역 1행 1번');
    click('다음');
    click('다음');
    click('이전');
    expect(screen.getByText('165,000원')).toBeTruthy();
    click('이전');
    const vipSeat = await screen.findByRole('button', { name: 'VIP 구역 1행 1번' });
    expect(vipSeat.getAttribute('aria-pressed')).toBe('false');
    click('이전');
    expect(screen.getByRole('heading', { name: '관람일 및 회차 선택' })).toBeTruthy();
  });

  it('keeps the seat step open when all seats are temporarily held', async () => {
    vi.mocked(getSeats).mockResolvedValueOnce([{ ...seat, status: 'HOLD' }] as unknown as Seat[]);
    await start();
    await solveCaptcha();
    const zone = await screen.findByRole('button', { name: 'A 구역, 잔여 0석' });
    expect((zone as HTMLButtonElement).disabled).toBe(true);
    expect(getRealResult).toHaveBeenCalledWith(42);
    click('잔여석 새로고침');
    expect((await screen.findByRole('button', { name: 'A 구역, 잔여 1석' }) as HTMLButtonElement).disabled).toBe(false);
  });

  it('returns from the captcha to the previous choice for either preset', async () => {
    await start('nol');
    click('닫기');
    expect(screen.getByRole('heading', { name: '관람일 및 회차 선택' })).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: '1월 15일' }));
    click('다음');
    expect(screen.getByRole('alert').textContent).toBe('선택한 회차의 좌석이 없습니다');
    cleanup();

    await start('melon');
    fireEvent.click(await screen.findByRole('button', { name: /A 구역/ }));
    fireEvent.keyDown(screen.getByRole('textbox', { name: '보안문자 입력' }), { key: 'Escape' });
    expect(screen.getByRole('region', { name: '구역 미니맵' })).toBeTruthy();
  });

  it('shows a return link when the room request fails', async () => {
    vi.mocked(getRealRoom).mockRejectedValue(new Error());
    show('queue');
    expect(await screen.findByRole('alert')).toBeTruthy();
    expect(screen.getByRole('link', { name: '로비로' }).getAttribute('href')).toBe('/real');
    cleanup();

    show('booking', { admission });
    expect(await screen.findByRole('alert')).toBeTruthy();
    expect(screen.getByRole('link', { name: '공연 상세로' }).getAttribute('href')).toBe('/real/42');
  });
});

describe('UIR-REAL-08 result recovery', () => {
  it('retries the result lookup and preserves zero-valued records', async () => {
    vi.mocked(getRealResult).mockRejectedValueOnce(new Error()).mockResolvedValue({
      ...success, clickMs: 0, totalMs: 0,
    });
    show('result');
    expect(await screen.findByRole('alert')).toBeTruthy();
    click('다시 시도');
    expect(await screen.findByText('0 ms')).toBeTruthy();
    expect(screen.getByText('0.000초')).toBeTruthy();
    expect(getRealResult).toHaveBeenCalledTimes(2);
  });
});

describe('UIR-REAL-01 room lookup', () => {
  it('returns to the lobby for invalid room IDs without requesting room data', async () => {
    for (const page of ['', '/queue', '/booking', '/result']) {
      render(
        <MemoryRouter initialEntries={[{ pathname: `/real/invalid${page}`, state: { admission } }]}>
          <AppRoutes />
        </MemoryRouter>,
      );

      expect((await screen.findByRole('alert')).textContent).toBe(
        page === '/result' ? '예매 결과를 불러오지 못했습니다.' : '공연 정보를 불러오지 못했습니다.',
      );
      expect(screen.getByRole('link', { name: /실전 모의 티켓팅|공연 상세로|로비로/ }).getAttribute('href')).toBe('/real');
      cleanup();
    }
    expect(getRealRoom).not.toHaveBeenCalled();
    expect(getRealResult).not.toHaveBeenCalled();
    expect(enterQueue).not.toHaveBeenCalled();
  });
});

describe('UIR-REAL-11 booking expiry and retry', () => {
  it('shows the result when booking opens for an already closed room', async () => {
    vi.mocked(getRealRoom).mockResolvedValue({ ...room, status: 'CLOSED' });
    show('booking', { admission });

    expect(await screen.findByRole('heading', { name: '예매 미완료' })).toBeTruthy();
    expect(getRealResult).toHaveBeenCalledWith(42);
    expect(getSeats).not.toHaveBeenCalled();
    expect(createBooking).not.toHaveBeenCalled();
  });

  it('disables booking after the admission expires', async () => {
    show('booking', { admission: { ...admission, expiresAt: new Date(Date.now() - 1000).toISOString() } });
    expect(await screen.findByText('예매 가능 시간이 지났습니다.')).toBeTruthy();
    expect(screen.getByRole('timer', { name: '예매 가능 시간' }).textContent).toBe('00:00');
    expect((screen.getByRole('button', { name: '다음' }) as HTMLButtonElement).disabled).toBe(true);
    expect(screen.getByRole('link', { name: '결과 보기' }).getAttribute('href')).toBe('/real/42/result');
    expect(createBooking).not.toHaveBeenCalled();
  });

  it('rejects admission from a different concert', async () => {
    show('booking', { admission: { ...admission, concertId: 99 } });
    expect(await screen.findByText('이 공연의 대기열 입장 권한이 필요합니다.')).toBeTruthy();
    expect(getSeats).not.toHaveBeenCalled();
  });

  it('opens the result when the server closes the room during confirmation', async () => {
    vi.mocked(createBooking).mockRejectedValueOnce({ response: { status: 410, data: { code: 'REAL_ROOM_CLOSED' } } });
    await start();
    await selectSeat();
    click('다음');
    click('예매 확정');
    expect(await screen.findByRole('heading', { name: '예매 미완료' })).toBeTruthy();
  });

  it('keeps confirmation available after a transient booking error', async () => {
    vi.mocked(createBooking).mockRejectedValueOnce(new Error()).mockResolvedValueOnce({ id: 890 } as Booking);
    vi.mocked(getRealResult).mockResolvedValue(success);
    await start();
    await selectSeat();
    click('다음');
    click('예매 확정');
    expect(await screen.findByText('예매를 확정하지 못했습니다. 다시 시도해 주세요.')).toBeTruthy();
    click('예매 확정');
    expect(await screen.findByRole('heading', { name: '예매 성공' })).toBeTruthy();
    expect(createBooking).toHaveBeenCalledTimes(2);
  });
});

describe('UIR-REAL-09 archived room queue', () => {
  it('links to the result without connecting to the queue for an archived room', async () => {
    vi.mocked(getRealRoom).mockResolvedValue({ ...room, concertId: null, status: 'CLOSED' });
    show('queue', { entry });

    const result = await screen.findByRole('link', { name: '결과 보기' });
    expect(result.getAttribute('href')).toBe('/real/42/result');
    expect(getQueueStatus).not.toHaveBeenCalled();
    expect(useQueueSSE).not.toHaveBeenCalled();
  });
});
