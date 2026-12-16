import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { enterQueue } from '../api/queue';
import { POINTS_BALANCE_UPDATED } from '../api/points';
import RealDetail from './RealDetail';
import { room } from '../features/real/fixtures';
import { useAuthStore } from '../store/authStore';
import type { RealPublicDetail, RealRoom } from '../types/real';
import { readQueueTabSession } from '../utils/queueTab';

const { getRealRoom, useServerOffset, get, post } = vi.hoisted(() => ({
  getRealRoom: vi.fn(), useServerOffset: vi.fn(), get: vi.fn(), post: vi.fn(),
}));
vi.mock('../api/axios', () => ({ apiClient: { get, post } }));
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
  get.mockReset().mockRejectedValue({ response: { status: 404 } });
  post.mockReset();
  vi.mocked(enterQueue).mockReset().mockResolvedValue(entry);
  sessionStorage.setItem('ticketvault-queue-client-id', entry.ownerClientId);
});
afterEach(() => {
  cleanup();
  useAuthStore.getState().clearAuth();
  vi.useRealTimers();
  sessionStorage.clear();
  localStorage.clear();
});

it('UIR-MK-26 shows exclusive sale and intermission rows only when present', async () => {
  const cases = [
    { exclusiveSale: true, intermissionMinutes: null },
    { exclusiveSale: false, intermissionMinutes: 20 },
    { exclusiveSale: false, intermissionMinutes: null },
    { exclusiveSale: null, intermissionMinutes: null },
    {},
  ];

  for (const attributes of cases) {
    getRealRoom.mockResolvedValue({ ...room, briefing: { ...room.briefing, ...attributes } });
    await showDetail();

    const table = within(screen.getByRole('table'));
    if (attributes.exclusiveSale) {
      expect(table.getByRole('row', { name: /단독판매/ })).toBeTruthy();
    } else {
      expect(table.queryByRole('row', { name: /단독판매/ })).toBeNull();
    }
    if (attributes.intermissionMinutes != null) {
      expect(table.getByRole('row', { name: '인터미션 20분' })).toBeTruthy();
    } else {
      expect(table.queryByRole('row', { name: /인터미션/ })).toBeNull();
    }
    cleanup();
  }
});

it('UIR-MK-08 renders personal room metadata and the briefing poster without placeholder values', async () => {
  const briefing: RealRoom['briefing'] = {
    ...room.briefing, title: '달빛 현악단 정기 연주회', artist: '달빛 현악단', venue: '시민회관',
    seats: 1000, competitors: 3001,
    rounds: [{ round: 1, startsAt: '2028-04-08T15:30:00+09:00' }],
  };
  getRealRoom.mockResolvedValue({ ...room, roomId: 71, briefing });
  await showDetail();

  const bar = within(screen.getByRole('region', { name: '방 정보' }));
  expect(bar.getByText('실전 개인 모드')).toBeTruthy();
  expect(bar.getByText('방 #71')).toBeTruthy();
  expect(bar.getByText('봇 3,000명')).toBeTruthy();
  expect(bar.queryByText('공연 정보는 예매창에서 다시 보이지 않습니다')).toBeNull();
  expect(bar.getByRole('timer', { name: '남은 방 시간' }).textContent).toBe('30:01');
  expect(bar.getByRole('link', { name: '로비로 나가기' }).getAttribute('href')).toBe('/real');
  const breadcrumb = within(screen.getByRole('navigation', { name: '현재 위치' }));
  expect(breadcrumb.getByRole('link', { name: '티켓팅 연습' }).getAttribute('href')).toBe('/');
  expect(breadcrumb.getByRole('link', { name: '실전 모의 티켓팅' }).getAttribute('href')).toBe('/real');

  const poster = screen.getByRole('figure', { name: briefing.title });
  expect(within(poster).getByRole('img', { name: briefing.title })).toBeTruthy();
  expect(poster.querySelector('figcaption')?.textContent).toContain(briefing.artist);
  expect(poster.querySelector('figcaption')?.textContent).toContain('2028.04.08');
  expect(poster.querySelector('figcaption')?.textContent).toContain(briefing.venue);

  const table = within(screen.getByRole('table'));
  expect(table.getByText('1,000석 / 3,001명')).toBeTruthy();
  expect(table.getByText('나 + 봇 3,000명')).toBeTruthy();
  expect(table.getByText(briefing.venue)).toBeTruthy();
  expect(table.getByText('2028.04.08')).toBeTruthy();
  expect(table.getByText('보안문자 → 구역 미니맵')).toBeTruthy();
  expect(screen.queryByText(room.briefing.title)).toBeNull();
  expect(screen.queryByText('단독판매')).toBeNull();
});

it('UIR-MK-09 switches show tabs and shows elapsed time after opening', async () => {
  const briefing: RealRoom['briefing'] = {
    ...room.briefing, flow: 'melon', targetZone: 'E',
    rounds: [
      { round: 1, startsAt: '2028-02-29T15:00:00Z' },
      { round: 2, startsAt: '2028-02-29T15:30:00Z' },
      { round: 3, startsAt: '2028-02-29T14:59:00Z' },
    ],
  };
  getRealRoom.mockResolvedValue({ ...room, briefing });
  await showDetail();

  const info = screen.getByRole('tabpanel', { name: '공연정보' });
  expect(within(info).getByText('20:00:00.000')).toBeTruthy();
  expect(within(info).getByText('1인 1매')).toBeTruthy();
  expect(within(info).getByRole('list', { name: '예매 단계' }).textContent).toMatch(/관람일 및 회차.*구역 미니맵.*보안문자.*좌석 선택.*가격.*예매 확인/);
  expect(within(info).getByRole('list', { name: '공연 회차' }).children).toHaveLength(3);

  const infoTab = screen.getByRole('tab', { name: '공연정보' });
  infoTab.focus();
  fireEvent.keyDown(infoTab, { key: 'ArrowRight' });
  const mapTab = screen.getByRole('tab', { name: '좌석배치도', selected: true });
  expect(document.activeElement).toBe(mapTab);
  const map = within(screen.getByRole('tabpanel', { name: '좌석배치도' }));
  expect(map.getByRole('img', { name: '공연장 구역 배치도' }).textContent).toContain('무대');
  expect(map.getByRole('list', { name: '좌석 등급 범례' }).textContent).toMatch(/VIP석.*R석.*A.*D.*S석.*E.*F/);
  fireEvent.click(screen.getByRole('tab', { name: '예매안내' }));
  const guide = within(screen.getByRole('tabpanel', { name: '예매안내' }));
  for (const notice of [/대기열/, /구역.*보안문자/, /봇.*경쟁/, /결제는 없습니다.*확정/]) {
    expect(guide.getByText(notice)).toBeTruthy();
  }

  const booking = within(screen.getByRole('region', { name: '예매' }));
  expect(booking.getByText('오차 보정 +59.900초')).toBeTruthy();
  expect(booking.getByRole('timer', { name: '오픈까지' }).textContent).toBe('00:00.100');
  expect(booking.getByText('판매 전')).toBeTruthy();
  const february = within(booking.getByRole('group', { name: '2028년 2월' }));
  expect(february.getAllByRole('button').map((day) => day.getAttribute('aria-label'))).toEqual(['2월 29일 화요일']);
  const march = within(booking.getByRole('group', { name: '2028년 3월' }));
  expect(march.getAllByRole('button').map((day) => day.getAttribute('aria-label'))).toEqual(['3월 1일 수요일']);
  const roundSelect = booking.getByRole<HTMLSelectElement>('combobox', { name: '회차' });
  expect(within(roundSelect).getAllByRole<HTMLOptionElement>('option').map((option) => option.value)).toEqual(['1', '2']);
  fireEvent.change(roundSelect, { target: { value: '2' } });
  expect(roundSelect.value).toBe('2');
  expect(march.getByRole('button', { name: '3월 1일 수요일', pressed: true })).toBeTruthy();
  fireEvent.click(february.getByRole('button', { name: '2월 29일 화요일' }));
  expect(booking.getByText('3회차 2월 29일 화요일 23:59')).toBeTruthy();
  expect(booking.queryByRole('combobox', { name: '회차' })).toBeNull();

  const mission = within(screen.getByRole('region', { name: '이번 미션' }));
  expect(mission.getByText('2회차 3월 1일 수요일 00:30')).toBeTruthy();
  expect(mission.getByText('S석 E 구역')).toBeTruthy();
  expect(mission.getByText('R석 B 구역')).toBeTruthy();
  expect(mission.getByText('예매창에서는 미션이 보이지 않습니다')).toBeTruthy();

  act(() => vi.advanceTimersByTime(1900));
  expect(booking.getByText('예매 진행 중')).toBeTruthy();
  expect(booking.getByRole('timer', { name: '오픈 후 경과 시간' }).textContent).toBe('+00:01.800');
  expect(booking.queryByText('판매 전')).toBeNull();
  expect(booking.getByRole<HTMLButtonElement>('button', { name: '예매하기' }).disabled).toBe(false);
});

describe('UIR-REAL-06', () => {
  it('shows the concert briefing, all rounds and the mission', async () => {
    await showDetail();

    expect(getRealRoom).toHaveBeenCalledWith(42);
    expect(screen.getByRole('heading', { name: room.briefing.title, level: 1 })).toBeTruthy();
    expect(screen.getByText(room.briefing.artist)).toBeTruthy();
    expect(within(screen.getByRole('table')).getByText(room.briefing.venue)).toBeTruthy();
    expect(screen.getByText('300석 / 1,001명')).toBeTruthy();
    expect(screen.getByText('티켓오픈 20:00')).toBeTruthy();
    expect(screen.getByRole('timer', { name: '남은 방 시간' }).textContent).toBe('30:01');

    const calendar = screen.getByRole('group', { name: '2027년 1월' });
    expect(within(calendar).getAllByRole('button').map((button) => button.getAttribute('aria-label'))).toEqual([
      '1월 15일 금요일', '1월 16일 토요일', '1월 17일 일요일',
    ]);
    fireEvent.click(within(calendar).getByRole('button', { name: '1월 17일 일요일' }));
    expect(within(screen.getByRole('region', { name: '예매' })).getByText('3회차 1월 17일 일요일 17:00')).toBeTruthy();
    const mission = within(screen.getByRole('region', { name: '이번 미션' }));
    expect(mission.getByText('2회차 1월 16일 토요일 18:00')).toBeTruthy();
    expect(mission.getByText('VIP석 VIP 구역')).toBeTruthy();
    expect(mission.getByText('R석 B 구역')).toBeTruthy();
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
    const priceRow = within(screen.getByRole('row', { name: /^가격/ }));
    for (const [grade, price] of [['VIP석', '165,000원'], ['R석', '143,000원'], ['S석', '121,000원']]) {
      const entry = priceRow.getByText(grade).closest('li');
      expect(entry?.textContent).toContain(price);
    }
    const poster = screen.getByRole('img', { name: room.briefing.title });
    expect(poster.textContent).toBe(room.briefing.title);
    expect(poster.tagName).not.toBe('IMG');
    expect(screen.getByRole('figure', { name: room.briefing.title }).style.getPropertyValue('--poster-hue')).not.toBe('');

    fireEvent.click(screen.getByRole('tab', { name: '좌석배치도' }));
    expect(screen.getByRole('img', { name: '공연장 구역 배치도' })).toBeTruthy();
    fireEvent.click(screen.getByRole('tab', { name: '예매안내' }));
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

describe('UIR-ROUND-03 public round detail', () => {
  it('labels a public round detail as public mode', async () => {
    const publicRoom: RealPublicDetail = {
      ...room,
      mode: 'PUBLIC',
      briefing: { ...room.briefing, seats: 500, competitors: 10_000 },
    };
    getRealRoom.mockResolvedValue(publicRoom);

    await showDetail();

    expect(screen.getByText('공용 모드')).toBeTruthy();
    expect(screen.queryByText(/봇 [\d,]+명/)).toBeNull();
  });
});

const betPath = '/api/real/rooms/42/bet';
const pointsPath = '/api/points/me';
const placedBet = {
  id: 18, roomId: 42, target: 'TOP30', stake: 100, multiplier: 2, status: 'PLACED',
  createdAt: '2026-12-12T03:00:00Z', settledAt: null,
};

function setupBet(balance = 750, bet: typeof placedBet | null = null, betsPlaced = 0) {
  get.mockImplementation(async (url: string) => {
    if (url === betPath) return bet
      ? { status: 200, data: { success: true, data: bet, message: null } }
      : { status: 204, data: '' };
    if (url === pointsPath) {
      return {
        status: 200,
        data: {
          success: true,
          data: {
            balance,
            today: { challengeGranted: 0, challengeCap: 300, personalPaidRounds: 0, personalCap: 5, betsPlaced, betCap: 5 },
          },
          message: null,
        },
      };
    }
    throw new Error(`Unexpected URL ${url}`);
  });
}

function betBox() {
  return screen.getByRole('region', { name: '배수 도전' });
}

function placeButton() {
  return within(betBox()).getByRole<HTMLButtonElement>('button', { name: '도전 등록' });
}

describe('UIR-BET-01 pre-open bet placement', () => {
  it('shows the bet box below the mission with eligible stake chips and points terms', async () => {
    setupBet();
    await showDetail();

    expect(betBox().previousElementSibling).toBe(screen.getByRole('region', { name: '이번 미션' }));
    const box = within(betBox());
    expect(box.getByText('오픈 전까지만')).toBeTruthy();
    expect(box.getByText('포인트는 구매, 양도, 환전할 수 없습니다.')).toBeTruthy();
    expect(box.getByRole('spinbutton', { name: '도전 금액 (P)' })).toBeTruthy();
    expect(box.getByRole('button', { name: '50P' })).toBeTruthy();
    expect(box.getByRole('button', { name: '100P' })).toBeTruthy();
    expect(box.queryByRole('button', { name: '200P' })).toBeNull();
  });

  it('submits the selected target and integer stake and refreshes the balance', async () => {
    useAuthStore.setState({ user: { id: 7, email: 'fixture@example.test', name: 'Tester', role: 'USER', createdAt: room.openAt } });
    setupBet();
    post.mockImplementationOnce(async () => {
      setupBet(650, placedBet, 1);
      return { status: 201, data: { success: true, data: placedBet, message: null } };
    });
    await showDetail();
    const box = within(betBox());
    fireEvent.click(box.getByRole('button', { name: '100P' }));
    fireEvent.click(box.getByRole('radio', { name: '상위 30% 이내 좌석 확보 ×2' }));
    const balanceUpdated = vi.fn();
    window.addEventListener(POINTS_BALANCE_UPDATED, balanceUpdated, { once: true });
    try {
      await act(async () => fireEvent.click(placeButton()));
    } finally {
      window.removeEventListener(POINTS_BALANCE_UPDATED, balanceUpdated);
    }

    expect(post).toHaveBeenCalledExactlyOnceWith(betPath, { target: 'TOP30', stake: 100 });
    expect(box.getByText('내 도전')).toBeTruthy();
    expect(box.getByText('상위 30% 이내 좌석 확보 ×2, 100 P')).toBeTruthy();
    expect(box.getByText('잔액 650 P')).toBeTruthy();
    expect(balanceUpdated).toHaveBeenCalledWith(expect.objectContaining({ detail: { userId: 7, balance: 650 } }));
    expect(get.mock.calls.filter(([url]) => url === pointsPath)).toHaveLength(2);
  });

  it('hides the bet box when the bet endpoint returns 404', async () => {
    await showDetail();

    expect(get).toHaveBeenCalledWith(betPath);
    expect(screen.queryByRole('region', { name: '배수 도전' })).toBeNull();
    expect(screen.getByRole('region', { name: '이번 미션' })).toBeTruthy();
  });

  it('disables placement with a reason when open, already placed, or below the minimum balance', async () => {
    setupBet();
    await showDetail();
    act(() => vi.advanceTimersByTime(100));
    expect(placeButton().disabled).toBe(true);
    expect(within(betBox()).getByText('예매가 이미 열렸거나 방이 종료되었습니다.')).toBeTruthy();
    cleanup();

    vi.setSystemTime(Date.parse(room.openAt) - 60_000);
    setupBet(750, placedBet);
    await showDetail();
    expect(placeButton().disabled).toBe(true);
    expect(within(betBox()).getByText('이미 이 방에 도전했습니다.')).toBeTruthy();
    cleanup();

    setupBet(49);
    await showDetail();
    expect(placeButton().disabled).toBe(true);
    expect(within(betBox()).getByText('도전에 필요한 포인트가 부족합니다.')).toBeTruthy();
  });

  it('shows the daily limit reason after a 429 response', async () => {
    setupBet();
    const message = '오늘 배수 도전 한도를 모두 사용했습니다.';
    post.mockRejectedValueOnce({
      response: { status: 429, data: { success: false, data: null, message, code: 'REAL_BET_DAILY_LIMIT' } },
    });
    await showDetail();
    await act(async () => fireEvent.click(placeButton()));

    expect(post).toHaveBeenCalledTimes(1);
    expect(placeButton().disabled).toBe(true);
    expect(within(betBox()).getByText(message)).toBeTruthy();
  });

  it('disables placement when my points summary already reports the daily cap', async () => {
    setupBet(750, null, 5);
    await showDetail();

    expect(placeButton().disabled).toBe(true);
    expect(within(betBox()).getByText('오늘 배수 도전 한도를 모두 사용했습니다.')).toBeTruthy();
    expect(post).not.toHaveBeenCalled();
  });

  it('rejects fractional stakes and amounts outside the balance and absolute caps', async () => {
    setupBet(10_000);
    await showDetail();
    const input = within(betBox()).getByRole('spinbutton', { name: '도전 금액 (P)' });

    for (const value of ['9', '10.5', '501']) {
      fireEvent.change(input, { target: { value } });
      expect(placeButton().disabled).toBe(true);
    }
    fireEvent.change(input, { target: { value: '500' } });
    expect(placeButton().disabled).toBe(false);
    cleanup();

    setupBet(249);
    await showDetail();
    const limitedInput = within(betBox()).getByRole('spinbutton', { name: '도전 금액 (P)' });
    fireEvent.change(limitedInput, { target: { value: '50' } });
    expect(placeButton().disabled).toBe(true);
    fireEvent.change(limitedInput, { target: { value: '49' } });
    expect(placeButton().disabled).toBe(false);
    expect(post).not.toHaveBeenCalled();
  });

  it('shows lookup failures without enabling placement', async () => {
    get.mockRejectedValueOnce(new Error('Unavailable'));
    await showDetail();
    expect(within(betBox()).getByText('도전 정보를 불러오지 못했습니다.')).toBeTruthy();
    cleanup();

    get.mockResolvedValueOnce({ status: 204, data: '' }).mockRejectedValueOnce(new Error('Unavailable'));
    await showDetail();
    expect(within(betBox()).getByText('포인트 잔액을 불러오지 못했습니다.')).toBeTruthy();
    expect(placeButton().disabled).toBe(true);
    cleanup();

    setupBet();
    useServerOffset.mockReturnValue({ offset: null, failed: true });
    await showDetail();
    expect(within(betBox()).getByText('서버 시간을 확인할 수 없습니다.')).toBeTruthy();
    expect(placeButton().disabled).toBe(true);
  });

  it('responds to server conflicts and feature disablement after the bet box loads', async () => {
    for (const [status, code, message] of [
      [409, 'REAL_BET_CLOSED', '예매가 이미 열렸거나 방이 종료되었습니다.'],
      [409, 'REAL_BET_DUPLICATE', '이미 이 방에 도전했습니다.'],
      [400, 'REAL_BET_DIFFICULTY_LOCKED', '개인 방은 좌석 500석 이하, 봇 1,000명 이상이어야 합니다.'],
      [404, undefined, undefined],
    ] as const) {
      setupBet();
      post.mockRejectedValueOnce({ response: { status, data: { success: false, data: null, message, code } } });
      await showDetail();
      await act(async () => fireEvent.click(placeButton()));

      if (message) {
        expect(within(betBox()).getByText(message)).toBeTruthy();
        expect(placeButton().disabled).toBe(true);
      } else {
        expect(screen.queryByRole('region', { name: '배수 도전' })).toBeNull();
      }
      cleanup();
    }
  });

  it('preserves the successful placement if the refreshed balance lookup fails', async () => {
    setupBet();
    post.mockImplementationOnce(async () => {
      get.mockRejectedValueOnce(new Error('Unavailable'));
      return { status: 201, data: { success: true, data: placedBet, message: null } };
    });
    await showDetail();
    await act(async () => fireEvent.click(placeButton()));

    expect(within(betBox()).getByText('내 도전')).toBeTruthy();
    expect(within(betBox()).getByText('갱신된 잔액을 불러오지 못했습니다.')).toBeTruthy();
    expect(placeButton().disabled).toBe(true);
  });

  it('shows a submission error and allows another attempt', async () => {
    setupBet();
    post.mockRejectedValueOnce(new Error('Unavailable'));
    await showDetail();
    await act(async () => fireEvent.click(placeButton()));

    expect(within(betBox()).getByRole('alert').textContent).toMatch(/도전을 등록하지 못했습니다/);
    expect(placeButton().disabled).toBe(false);
  });
});

describe('UIR-BET-02 fixed bet targets', () => {
  it('previews the fixed target multipliers, floored payout and stake loss', async () => {
    setupBet();
    await showDetail();
    const box = within(betBox());
    fireEvent.change(box.getByRole('spinbutton', { name: '도전 금액 (P)' }), { target: { value: '11' } });

    for (const [target, payout] of [
      ['좌석 확보 ×1.5', 16],
      ['상위 30% 이내 좌석 확보 ×2', 22],
      ['상위 10% 이내 좌석 확보 ×3', 33],
    ] as const) {
      fireEvent.click(box.getByRole('radio', { name: target }));
      expect(box.getByText(`성공 시 +${payout} P · 실패 시 −11 P`)).toBeTruthy();
    }
  });
});

describe('UIR-BET-03 personal bet difficulty', () => {
  it('disables betting below the personal difficulty threshold', async () => {
    setupBet();
    for (const [seats, competitors] of [[501, 1001], [500, 1000]]) {
      getRealRoom.mockResolvedValue({ ...room, briefing: { ...room.briefing, seats, competitors } });
      await showDetail();
      expect(placeButton().disabled).toBe(true);
      expect(within(betBox()).getByText('개인 방은 좌석 500석 이하, 봇 1,000명 이상이어야 합니다.')).toBeTruthy();
      cleanup();
    }
  });

  it('allows eligible personal rooms and skips the personal difficulty check for public rounds', async () => {
    setupBet(1_000);
    getRealRoom.mockResolvedValue({ ...room, briefing: { ...room.briefing, seats: 500, competitors: 1001 } });
    await showDetail();
    expect(placeButton().disabled).toBe(false);
    expect(within(betBox()).getByRole('button', { name: '200P' })).toBeTruthy();
    cleanup();

    getRealRoom.mockResolvedValue({ ...room, mode: 'PUBLIC', briefing: { ...room.briefing, seats: 500, competitors: 1 } });
    await showDetail();
    expect(placeButton().disabled).toBe(false);
  });
});
