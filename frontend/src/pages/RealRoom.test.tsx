import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { AppRoutes } from '../AppRoutes';
import { createBooking } from '../api/booking';
import { getSeats } from '../api/concert';
import { enterQueue, getQueueStatus, getQueueToken } from '../api/queue';
import { getRealResult, getRealRoom } from '../api/real';
import { getServerTime } from '../api/time';
import { useQueueSSE } from '../hooks/useQueueSSE';
import { __resetServerOffsetForTests } from '../hooks/useServerOffset';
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
vi.mock('../hooks/usePetCollection', () => ({ usePetCollection: vi.fn() }));
vi.mock('../hooks/useQueueSSE', () => ({ useQueueSSE: vi.fn() }));

const testClock = new Date('2026-12-12T00:01:00Z');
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
  __resetServerOffsetForTests();
  vi.setSystemTime(testClock);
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
afterEach(() => { cleanup(); vi.useRealTimers(); vi.unstubAllGlobals(); useAuthStore.getState().clearAuth(); });

function show(page: 'queue' | 'booking' | 'result', state: unknown = null) {
  render(<MemoryRouter initialEntries={[{ pathname: `/real/42/${page}`, state }]}><AppRoutes /></MemoryRouter>);
}

function click(name: string | RegExp) {
  fireEvent.click(screen.getByRole('button', { name }));
}

async function start(flow: RealFlow = 'nol', round = 2) {
  vi.mocked(getRealRoom).mockResolvedValue({ ...room, briefing: { ...room.briefing, flow } });
  show('booking', { admission });
  fireEvent.click(await screen.findByRole('button', { name: `1월 ${14 + round}일` }));
  click(new RegExp(`^${round}회차`));
  click('다음 단계');
}

async function solveCaptcha() {
  const dialog = await screen.findByRole('dialog', { name: '보안문자 입력' });
  const code = within(dialog).getByLabelText('표시된 보안문자').textContent;
  fireEvent.change(within(dialog).getByRole('textbox', { name: '문자 입력' }), { target: { value: code } });
  click('입력 완료');
}

async function selectSeat() {
  await solveCaptcha();
  fireEvent.click(await screen.findByRole('button', { name: /A 구역/ }));
  click('A 구역 1행 1번');
  click('좌석 선택 완료');
}

describe('UIR-REAL-07 real booking window', () => {
  it('UIR-MK-11 separates date and round selection while preserving CAPTCHA order and expiry', async () => {
    vi.useRealTimers();
    vi.useFakeTimers();
    vi.setSystemTime(testClock);
    try {
      vi.mocked(getRealRoom).mockResolvedValue({
        ...room,
        briefing: {
          ...room.briefing,
          flow: 'melon',
          rounds: [
            { round: 1, startsAt: '2027-02-28T15:15:00Z' },
            { round: 2, startsAt: '2027-03-01T09:00:00Z' },
            { round: 3, startsAt: '2027-04-01T09:00:00Z' },
          ],
        },
      });
      await act(async () => show('booking', { admission: { ...admission, expiresAt: '2026-12-12T00:02:00Z' } }));
      const timer = screen.getByRole('timer');
      expect(timer.textContent).toBe('01:00');
      expect(screen.getByText('관람일을 먼저 선택하세요')).toBeTruthy();
      expect(screen.queryByRole('button', { name: /^2회차/ })).toBeNull();
      const next = screen.getByRole<HTMLButtonElement>('button', { name: '다음 단계' });
      expect(next.disabled).toBe(true);
      click('3월 1일');
      expect(next.disabled).toBe(true);
      expect(screen.getByRole('button', { name: '1회차 00:15' })).toBeTruthy();
      click('2회차 18:00');
      click('다음 달');
      expect(screen.queryByRole('button', { name: /^2회차/ })).toBeNull();
      click('4월 1일');
      expect(next.disabled).toBe(true);
      click('이전 달');
      click('3월 1일');
      click('2회차 18:00');
      await act(async () => click('다음 단계'));

      const steps = within(screen.getByRole('navigation', { name: '예매 단계' })).getAllByRole('listitem');
      expect(within(steps[0]).getByText('완료')).toBeTruthy();
      expect(steps[1].getAttribute('aria-current')).toBe('step');
      expect(within(steps[2]).getByText('예정')).toBeTruthy();
      expect(screen.queryByRole('dialog')).toBeNull();
      click(/A 구역, 잔여 1석/);
      const dialog = screen.getByRole('dialog');
      const field = within(dialog).getByRole('textbox');
      const submit = within(dialog).getByRole('button', { name: '입력 완료' });
      expect(document.activeElement).toBe(field);
      fireEvent.keyDown(field, { key: 'Tab', shiftKey: true });
      expect(document.activeElement).toBe(submit);
      fireEvent.keyDown(submit, { key: 'Tab' });
      expect(document.activeElement).toBe(field);
      click('입력 완료');
      expect(within(dialog).getByRole('alert')).toBeTruthy();
      expect(screen.queryByRole('region', { name: '좌석 배치도' })).toBeNull();
      const code = within(dialog).getByLabelText('표시된 보안문자').textContent!;
      fireEvent.change(field, { target: { value: code.toLowerCase() } });
      click('입력 완료');
      expect(screen.getByRole('region', { name: '좌석 배치도' })).toBeTruthy();

      vi.setSystemTime(new Date('2026-12-12T00:02:00Z'));
      act(() => vi.advanceTimersByTime(250));
      expect(screen.getByRole('timer').textContent).toBe('00:00');
      expect(screen.getByRole('alert').textContent).toBe('예매 가능 시간이 지났습니다.');
      expect(screen.queryByRole('button', { name: '좌석 선택 완료' })).toBeNull();
      expect(createBooking).not.toHaveBeenCalled();
    } finally {
      cleanup();
      vi.useRealTimers();
    }
  });

  it('UIR-MK-12 presents inventory prices and the selected seat through booking confirmation', async () => {
    const listedSeat = { ...seat, price: 87_500 };
    const unavailable = { ...sold, price: listedSeat.price };
    vi.mocked(getSeats).mockResolvedValue([
      listedSeat, unavailable, openVip, { ...unavailable, id: 504, section: 'F', grade: 'S', price: 62_000 },
    ]);
    vi.mocked(createBooking).mockResolvedValue({ id: 891 } as Booking);
    vi.mocked(getRealResult).mockResolvedValue(success);
    await act(async () => show('booking', { admission }));
    const summary = within(screen.getByRole('complementary', { name: '예매 정보' }));
    expect(summary.getByText('좌석 등급 / 잔여석')).toBeTruthy();
    expect(summary.queryByText('0석')).toBeNull();
    expect(summary.queryByText('87,500원')).toBeNull();
    click('1월 16일');
    click(/^2회차/);
    await act(async () => click('다음 단계'));
    await solveCaptcha();

    const zones = within(screen.getByRole('region', { name: '구역 미니맵' }));
    expect(zones.getByRole<HTMLButtonElement>('button', { name: /F 구역/ }).disabled).toBe(true);
    expect(zones.getByText('매진')).toBeTruthy();
    expect(summary.getByText('87,500원')).toBeTruthy();
    expect(summary.getByText('165,000원')).toBeTruthy();
    expect(summary.getByText('62,000원')).toBeTruthy();
    expect(summary.getByText('0석')).toBeTruthy();
    expect(summary.getAllByText('1석')).toHaveLength(2);
    click(/A 구역, 잔여 1석/);
    const map = within(screen.getByRole('region', { name: '좌석 배치도' }));
    expect(map.getByText('STAGE 방향')).toBeTruthy();
    expect(map.getByText('선택 가능')).toBeTruthy();
    expect(map.getByText('이미 선택됨')).toBeTruthy();
    expect(map.getByText('내 선택')).toBeTruthy();
    expect(map.getByRole<HTMLButtonElement>('button', { name: 'A 구역 1행 2번' }).disabled).toBe(true);
    const next = screen.getByRole<HTMLButtonElement>('button', { name: '좌석 선택 완료' });
    click('A 구역 1행 1번');
    expect(summary.getByText('R석 A 구역 1행 1번')).toBeTruthy();
    expect(next.disabled).toBe(false);
    click('A 구역 1행 1번');
    expect(next.disabled).toBe(true);
    click('A 구역 1행 1번');
    click('좌석 선택 완료');

    const prices = within(screen.getByRole('table'));
    expect(prices.getAllByRole('columnheader').map((cell) => cell.textContent)).toEqual(['권종', '가격', '매수']);
    expect(prices.getAllByRole('cell').map((cell) => cell.textContent)).toEqual(['일반, R석', '87,500원', '1매']);
    expect(screen.getByText('연습 서비스라 결제는 없습니다. 가격은 표시용입니다.')).toBeTruthy();
    click('다음 단계');
    const confirmation = within(screen.getByRole('region', { name: '예매 내용을 확인하세요' }));
    expect(confirmation.getByText(room.briefing.title)).toBeTruthy();
    expect(confirmation.getByText(/2회차 .*18:00/)).toBeTruthy();
    expect(confirmation.getByText('R석 A 구역 1행 1번')).toBeTruthy();
    expect(confirmation.getByText('일반 1매, 87,500원')).toBeTruthy();
    expect(confirmation.getByText('예매 확정을 누르면 좌석이 확정되고 결과가 나옵니다.')).toBeTruthy();
    expect(createBooking).not.toHaveBeenCalled();
    await act(async () => click('예매 확정'));
    expect(screen.getByText('예매 번호 891')).toBeTruthy();
    expect(createBooking).toHaveBeenCalledExactlyOnceWith({ concertId: 71, seatId: listedSeat.id }, admission.token);
  });

  it('keeps booking disabled when no rounds are available', async () => {
    vi.mocked(getRealRoom).mockResolvedValue({ ...room, briefing: { ...room.briefing, rounds: [] } });
    show('booking', { admission });
    expect(await screen.findByText('선택할 수 있는 관람일이 없습니다.')).toBeTruthy();
    expect(screen.getByRole<HTMLButtonElement>('button', { name: '다음 단계' }).disabled).toBe(true);
    expect(getSeats).not.toHaveBeenCalled();
  });

  it('opens the booking window on READY and follows the preset without the mission', async () => {
    vi.mocked(getRealResult).mockResolvedValue({ ...pending, clickMs: 214 });
    show('queue', { entry });
    const popup = await screen.findByRole('dialog', { name: '접속 대기 중' });
    expect(await within(popup).findByText('고객님의 대기순서')).toBeTruthy();
    expect(await within(popup).findByText('0.21초')).toBeTruthy();
    expect(within(popup).getByText('실제 참여자 1명, 봇 1,000명')).toBeTruthy();
    expect(enterQueue).not.toHaveBeenCalled();

    const update = vi.mocked(useQueueSSE).mock.lastCall![1];
    await act(async () => update({ ...entry, status: 'READY' }));

    expect(await screen.findByRole('navigation', { name: '예매 단계' })).toBeTruthy();
    expect(screen.getByRole('complementary', { name: '예매 정보' })).toBeTruthy();
    expect(screen.getByText('예매 가능 시간')).toBeTruthy();
    expect(screen.getByText('2027년 1월')).toBeTruthy();
    expect(screen.queryByText(/미션|목표 회차|대체 구역/)).toBeNull();
    click('1월 16일');
    click(/^2회차/);
    click('다음 단계');
    expect(await screen.findByRole('dialog', { name: '보안문자 입력' })).toBeTruthy();
    expect(screen.queryByRole('region', { name: '구역 미니맵' })).toBeNull();
    expect(getQueueToken).toHaveBeenCalledWith('real-queue', 'owner');
  });

  it('moves only the captcha between the two positions in the seat step', async () => {
    await start('yes24');
    const dialog = await screen.findByRole('dialog', { name: '보안문자 입력' });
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
    expect(screen.queryByRole('dialog', { name: '보안문자 입력' })).toBeNull();
    const bar = screen.getByRole('navigation', { name: '예매 단계' });
    expect(within(bar).getAllByRole('listitem')).toHaveLength(4);
    expect(within(bar).getByText('좌석 선택').closest('li')?.getAttribute('aria-current')).toBe('step');
  });

  it('shows the price without a payment step before confirmation', async () => {
    await start();
    await selectSeat();
    const prices = within(screen.getByRole('table'));
    expect(prices.getByRole('cell', { name: '일반, R석' })).toBeTruthy();
    expect(prices.getByRole('cell', { name: '1매' })).toBeTruthy();
    expect(prices.getByRole('cell', { name: '143,000원' })).toBeTruthy();
    expect(screen.getByText('연습 서비스라 결제는 없습니다. 가격은 표시용입니다.')).toBeTruthy();
    click('다음 단계');
    expect(screen.getByRole('heading', { name: '예매 내용을 확인하세요' })).toBeTruthy();
    expect(screen.queryByRole('button', { name: /결제/ })).toBeNull();
    expect(createBooking).not.toHaveBeenCalled();
  });

  it('shows the no-seats message for a different round and lets the user go back', async () => {
    await start('nol', 1);
    expect(screen.getByRole('alert').textContent).toBe('선택한 회차의 좌석이 없습니다');
    expect(getSeats).not.toHaveBeenCalled();
    click('1월 16일');
    click(/^2회차/);
    click('다음 단계');
    expect(await screen.findByRole('dialog', { name: '보안문자 입력' })).toBeTruthy();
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
    click('좌석 선택 완료');
    click('다음 단계');
    click('예매 확정');

    expect(await screen.findByRole('heading', { name: '예매 성공' })).toBeTruthy();
    expect(screen.getByText('예매 번호 890')).toBeTruthy();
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
  it.each([[81, '약 1분 21초'], [60, '약 1분'], [1, '약 1초']])(
    'UIR-REAL-13 shows people ahead and the first estimate in the result (%s seconds)', async (seconds, estimate) => {
      const queuePosition = seconds === 1 ? 1 : 31;
      const result = { ...success, queuePosition, estimatedQueueWaitSeconds: seconds };
      vi.mocked(getRealResult).mockResolvedValue(result);
      show('result');

      const summary = within(await screen.findByRole('region', { name: '예매 기록 요약' }));
      expect(summary.getByText(`입장 당시 내 앞에 ${queuePosition - 1}명`)).toBeTruthy();
      expect(summary.getByText('입장 당시 예상 대기')).toBeTruthy();
      expect(summary.getByText(estimate)).toBeTruthy();
      expect(summary.getByText('12.43초')).toBeTruthy();
    },
  );

  it('UIR-REAL-13 shows people ahead for older results without an estimate', async () => {
    vi.mocked(getRealResult).mockResolvedValue(success);
    show('result');

    const summary = within(await screen.findByRole('region', { name: '예매 기록 요약' }));
    expect(summary.getByText('입장 당시 내 앞에 30명')).toBeTruthy();
    expect(summary.queryByText('입장 당시 예상 대기')).toBeNull();
  });

  it('shows click time, queue position, participant counts, seat and total time', async () => {
    vi.mocked(getRealResult).mockResolvedValue(success);
    show('result');
    expect(await screen.findByRole('heading', { name: '예매 성공' })).toBeTruthy();
    const summary = within(screen.getByRole('region', { name: '예매 기록 요약' }));
    expect(summary.getByText('0.21초')).toBeTruthy();
    expect(summary.getByText('대기 순번').nextElementSibling?.textContent).toBe('31 / 1,001');
    expect(summary.getByText('실제 1명, 봇 1,000명')).toBeTruthy();
    expect(screen.getByText('R석 A 구역 1행 1번')).toBeTruthy();
    expect(summary.getByText('12.43초')).toBeTruthy();
    expect(screen.getByRole('link', { name: '실전 로비' }).getAttribute('href')).toBe('/real');
    expect(screen.getByRole('link', { name: '연습 홈' }).getAttribute('href')).toBe('/');
  });

  it('shows an unfinished result without a seat or total time', async () => {
    show('result');
    expect(await screen.findByRole('heading', { name: '예매 미완료' })).toBeTruthy();
    expect(screen.getByText('클릭 기록').nextElementSibling?.textContent).toBe('—');
    expect(screen.getByText('대기 순번').nextElementSibling?.textContent).toBe('—');
    expect(screen.queryByText(/입장 당시 내 앞에/)).toBeNull();
    expect(screen.queryByText('입장 당시 예상 대기')).toBeNull();
    expect(screen.getByText('좌석 미확보')).toBeTruthy();
    expect(screen.getByText('총 소요').nextElementSibling?.textContent).toBe('—');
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
    click('다음 단계');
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
    click('다음 단계');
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
    expect(within(popup).getByText('내 클릭').nextElementSibling?.textContent).toBe('—');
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
    click('좌석 선택 완료');
    click('다음 단계');
    click('이전');
    expect(within(screen.getByRole('table')).getByText('165,000원')).toBeTruthy();
    click('이전');
    const vipSeat = await screen.findByRole('button', { name: 'VIP 구역 1행 1번' });
    expect(vipSeat.getAttribute('aria-pressed')).toBe('false');
    click('이전');
    expect(screen.getByRole('heading', { name: '관람일과 회차를 선택하세요' })).toBeTruthy();
  });

  it('keeps the seat step open when all seats are temporarily held', async () => {
    vi.mocked(getSeats).mockResolvedValueOnce([{ ...seat, status: 'HOLD' }] as unknown as Seat[]);
    await start();
    await solveCaptcha();
    const zone = await screen.findByRole('button', { name: /^A 구역, 잔여 0석/ });
    expect((zone as HTMLButtonElement).disabled).toBe(true);
    expect(getRealResult).toHaveBeenCalledWith(42);
    click('잔여석 새로고침');
    expect((await screen.findByRole('button', { name: /^A 구역, 잔여 1석/ }) as HTMLButtonElement).disabled).toBe(false);
  });

  it('returns from the captcha to the previous choice for either preset', async () => {
    await start('nol');
    click('닫기');
    expect(screen.getByRole('heading', { name: '관람일과 회차를 선택하세요' })).toBeTruthy();
    click('1월 15일');
    click(/^1회차/);
    click('다음 단계');
    expect(screen.getByRole('alert').textContent).toBe('선택한 회차의 좌석이 없습니다');
    cleanup();

    await start('melon');
    fireEvent.click(await screen.findByRole('button', { name: /A 구역/ }));
    fireEvent.keyDown(screen.getByRole('textbox', { name: '문자 입력' }), { key: 'Escape' });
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
    const summary = within(await screen.findByRole('region', { name: '예매 기록 요약' }));
    expect(summary.getByText('클릭 기록').nextElementSibling?.textContent).toBe('0.00초');
    expect(summary.getByText('총 소요').nextElementSibling?.textContent).toBe('0.00초');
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
      const lobbyLink = page === '/result' ? '실전 로비' : /실전 모의 티켓팅|공연 상세로|로비로/;
      expect(screen.getByRole('link', { name: lobbyLink }).getAttribute('href')).toBe('/real');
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

  it.each(['결과 보기', '공연 상세로 돌아가기'])('UIR-REAL-12 focuses expiry guidance on entry and opens either destination (%s)', async (destination) => {
    show('booking', { admission: { ...admission, expiresAt: new Date(Date.now() - 1000).toISOString() } });
    const alert = await screen.findByRole('alert');
    expect(alert.textContent).toBe('예매 가능 시간이 지났습니다.');
    expect(document.activeElement).toBe(alert);
    expect(screen.getByRole('timer', { name: '예매 가능 시간' }).textContent).toBe('00:00');
    expect(screen.queryByRole('button', { name: '1월 16일' })).toBeNull();
    fireEvent.click(screen.getByRole('link', { name: destination }));
    expect(await screen.findByRole('heading', { name: destination === '결과 보기' ? '예매 미완료' : 'LAST TRAIN' })).toBeTruthy();
    expect(createBooking).not.toHaveBeenCalled();
  });

  it.each(['Z', ''])('UIR-REAL-12 uses the server clock for new and legacy admissions (%s)', async (zone) => {
    vi.setSystemTime(testClock.getTime() + 9 * 60 * 60 * 1000);
    let finishSync!: (time: number) => void;
    vi.mocked(getServerTime).mockImplementationOnce(() => new Promise((resolve) => { finishSync = resolve; }))
      .mockResolvedValue(testClock.getTime());
    await act(async () => show('booking', { admission: { ...admission, expiresAt: `2026-12-12T00:05:00${zone}` } }));
    expect(screen.getByText('서버 시각을 확인하는 중입니다.')).toBeTruthy();
    expect(screen.queryByRole('alert')).toBeNull();
    await act(async () => finishSync(testClock.getTime()));
    expect(screen.getByRole('timer', { name: '예매 가능 시간' }).textContent).toBe('04:00');
    expect(screen.getByText('남은 시간 안에 예매 확정까지 완료해 주세요.')).toBeTruthy();
    click('1월 16일');
    expect(screen.getByRole('button', { name: /^2회차/ })).toBeTruthy();
  });

  it('UIR-REAL-12 uses the earlier room deadline after clock sync fails', async () => {
    vi.mocked(getServerTime).mockRejectedValue(new Error());
    vi.mocked(getRealRoom).mockResolvedValue({ ...room, expiresAt: '2026-12-12T00:01:25Z' });
    await act(async () => show('booking', { admission }));
    expect(screen.getByRole('timer', { name: '예매 가능 시간' }).textContent).toBe('00:25');
    expect(screen.getByRole('button', { name: '1월 16일' })).toBeTruthy();
  });

  it('UIR-REAL-12 replaces an open CAPTCHA when time expires', async () => {
    await start();
    expect(screen.getByRole('dialog', { name: '보안문자 입력' })).toBeTruthy();
    vi.setSystemTime(Date.parse(admission.expiresAt));
    const alert = await screen.findByRole('alert');
    expect(document.activeElement).toBe(alert);
    expect(screen.queryByRole('dialog')).toBeNull();
  });

  it.each([true, false])('UIR-REAL-12 waits for in-flight confirmation at the deadline (success: %s)', async (secured) => {
    let finish!: () => void;
    vi.mocked(createBooking).mockImplementation(() => new Promise((resolve, reject) => {
      finish = () => secured ? resolve({ id: 890 } as Booking) : reject(new Error());
    }));
    vi.mocked(getRealResult).mockResolvedValue(secured ? success : pending);
    await start();
    await selectSeat();
    click('다음 단계');
    click('예매 확정');
    vi.setSystemTime(Date.parse(admission.expiresAt));
    expect(await screen.findByText('예매 확정 결과를 확인하는 중입니다.')).toBeTruthy();
    expect(screen.queryByRole('link', { name: '결과 보기' })).toBeNull();
    await act(async () => finish());
    if (secured) expect(await screen.findByRole('heading', { name: '예매 성공' })).toBeTruthy();
    else expect(screen.getByRole('link', { name: '결과 보기' })).toBeTruthy();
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
    click('다음 단계');
    click('예매 확정');
    expect(await screen.findByRole('heading', { name: '예매 미완료' })).toBeTruthy();
  });

  it('keeps confirmation available after a transient booking error', async () => {
    vi.mocked(createBooking).mockRejectedValueOnce(new Error()).mockResolvedValueOnce({ id: 890 } as Booking);
    vi.mocked(getRealResult).mockResolvedValue(success);
    await start();
    await selectSeat();
    click('다음 단계');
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

describe('QC-05', () => {
  it('uses the room flow for live waiting, booking and results', async () => {
    vi.mocked(getRealRoom).mockResolvedValue({ ...room, briefing: { ...room.briefing, flow: 'melon' } });
    show('queue', { entry });
    const popup = within(await screen.findByRole('dialog', { name: '접속 대기 중' }));
    expect(await popup.findByText('내 대기 순서')).toBeTruthy();
    expect(popup.getByText('뒤에 11명')).toBeTruthy();
    expect(popup.getByText('9')).toBeTruthy();
    await act(async () => vi.mocked(useQueueSSE).mock.lastCall![1]({ ...entry, status: 'READY' }));
    expect(await screen.findByText('meron')).toBeTruthy();
    expect(getQueueToken).toHaveBeenCalledWith('real-queue', 'owner');
    cleanup();
    vi.mocked(getRealResult).mockResolvedValue(success);
    show('result');
    expect(await screen.findByText('meron')).toBeTruthy();
    expect(screen.getByText('예매 성공')).toBeTruthy();
  });

  it('keeps mock payment local to confirmation', async () => {
    vi.mocked(createBooking).mockResolvedValue({ id: 890 } as Booking);
    await start();
    await selectSeat();
    click('다음 단계');
    fireEvent.click(screen.getByLabelText('현장 수령'));
    fireEvent.click(screen.getByLabelText('간편결제'));
    expect(screen.getByText('nar티켓')).toBeTruthy();
    await act(async () => click('예매 확정'));
    expect(createBooking).toHaveBeenCalledExactlyOnceWith({ concertId: 71, seatId: 501 }, admission.token);
  });
});

describe('UIR-REAL-14 real-only theme', () => {
  it.each(['nol', 'melon', 'yes24'] as const)('UIR-REAL-14 applies the real-only theme to the queue, booking window and result (%s)', async (flow) => {
    vi.mocked(getRealRoom).mockResolvedValue({ ...room, briefing: { ...room.briefing, flow } });
    show('queue', { entry });
    const popup = await screen.findByRole('dialog', { name: '접속 대기 중' });
    expect(popup.closest('[data-real-theme]')).not.toBeNull();
    cleanup();

    show('booking', { admission });
    const day = await screen.findByRole('button', { name: '1월 16일' });
    expect(day.closest('[data-real-theme][data-ticket]')?.getAttribute('data-ticket')).toBe(flow);
    expect(screen.getByRole('timer', { name: '예매 가능 시간' }).classList.contains('ticket-timer')).toBe(true);
    cleanup();

    vi.mocked(getRealResult).mockResolvedValue(success);
    show('result');
    const outcome = await screen.findByText('예매 성공');
    expect(outcome.closest('[data-real-theme][data-ticket]')?.getAttribute('data-ticket')).toBe(flow);
  });

  it.each(['SOLD_OUT', 'NOT_FINISHED'] as const)('UIR-REAL-14 keeps the real theme on results without a flow (%s)', async (outcome) => {
    vi.mocked(getRealResult).mockResolvedValue({ ...pending, outcome });
    show('result');
    const heading = await screen.findByRole('heading', { name: outcome === 'SOLD_OUT' ? '좌석 매진' : '예매 미완료' });
    const themed = heading.closest('[data-real-theme]');
    expect(themed).not.toBeNull();
    expect(themed?.hasAttribute('data-ticket')).toBe(false);
  });

  it('UIR-REAL-14 paints calendar days and rounds with theme variables', async () => {
    show('booking', { admission });
    const day = await screen.findByRole('button', { name: '1월 16일' });
    const picker = screen.getByRole('region', { name: '관람일 및 회차' });
    for (const token of ['border-[var(--ticket-line)]', 'bg-[var(--wash)]', 'text-[var(--ticket)]', 'aria-pressed:bg-[var(--ticket)]']) {
      expect(day.classList.contains(token), token).toBe(true);
    }
    expect(within(picker).getByText('일').classList.contains('text-[var(--ticket)]')).toBe(true);
    expect(within(picker).getByText('토').classList.contains('text-[var(--ticket-weekend)]')).toBe(true);

    fireEvent.click(day);
    const round = within(picker).getByRole('button', { name: /^2회차/ });
    expect(round.classList.contains('aria-pressed:border-[var(--ticket)]')).toBe(true);
    expect(round.classList.contains('aria-pressed:bg-[var(--wash)]')).toBe(true);
    for (const element of picker.querySelectorAll('[class]')) {
      expect(element.getAttribute('class')).not.toMatch(/#(e8003d|c20033|ffc2cf|fff0f3|1265a6)/i);
    }
  });
});

it('QC-05 applies theme colors to current and completed steps', async () => {
  await start('melon');
  const steps = within(screen.getByRole('navigation', { name: '예매 단계' })).getAllByRole('listitem');
  expect(steps[0].classList.contains('bg-[var(--wash)]')).toBe(true);
  expect(steps[0].classList.contains('text-[var(--ticket)]')).toBe(true);
  expect(steps[1].classList.contains('bg-[var(--ticket)]')).toBe(true);
});
