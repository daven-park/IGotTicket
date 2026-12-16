import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import RealLobby from './RealLobby';
import { room, templates } from '../features/real/fixtures';

const { getRealTemplates, getActiveRealRoom, createRealRoom, getPoints, get, post, useServerOffset } = vi.hoisted(() => ({
  getRealTemplates: vi.fn(),
  getActiveRealRoom: vi.fn(),
  createRealRoom: vi.fn(),
  getPoints: vi.fn(),
  get: vi.fn(),
  post: vi.fn(),
  useServerOffset: vi.fn(),
}));
vi.mock('../api/real', async (importOriginal) => ({
  ...await importOriginal<typeof import('../api/real')>(),
  getRealTemplates,
  getActiveRealRoom,
  createRealRoom,
}));

vi.mock('../api/axios', () => ({
  apiClient: { get: (url: string) => url === '/api/points/me' ? getPoints(url) : get(url), post },
}));
vi.mock('../hooks/useServerOffset', () => ({ useServerOffset }));

const nextRound = {
  roundId: 41,
  status: 'WAITING',
  openAt: '2027-01-01T11:00:00Z',
  briefing: { ...room.briefing, seats: 500, competitors: 10_000 },
  joinedCount: 214,
  joined: false,
} as const;

function showRound(changes: Partial<{ status: 'WAITING' | 'OPEN'; joined: boolean }> = {}) {
  get.mockResolvedValueOnce({ status: 200, data: { success: true, data: { ...nextRound, ...changes }, message: null } });
}

function showLobby() {
  render(
    <MemoryRouter initialEntries={['/real']}>
      <Routes>
        <Route path="/real" element={<RealLobby />} />
        <Route path="/real/41" element={<h1>공용 공연 상세 목적지</h1>} />
        <Route path="/real/42" element={<h1>공연 상세 목적지</h1>} />
      </Routes>
    </MemoryRouter>,
  );
}

beforeEach(() => {
  get.mockReset().mockResolvedValue({ status: 204, data: '' });
  getPoints.mockReset().mockResolvedValue({
    data: {
      success: true,
      data: { balance: 240, today: { challengeGranted: 20, challengeCap: 300, personalPaidRounds: 3, personalCap: 7 } },
    },
  });
  post.mockReset();
  useServerOffset.mockReset().mockReturnValue({
    offset: Date.parse('2027-01-01T10:58:55Z') - Date.now(), failed: false,
  });
  getRealTemplates.mockReset().mockResolvedValue(templates);
  getActiveRealRoom.mockReset().mockResolvedValue(null);
  createRealRoom.mockReset().mockResolvedValue(room);
});
afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

it('UIR-MK-07 shows personal cap and server-equivalent difficulty with locked seat options', async () => {
  await act(async () => { showLobby(); });

  expect(screen.getByRole('link', { name: '티켓팅 연습' }).getAttribute('href')).toBe('/');
  expect(screen.getByText('3 / 7판')).toBeTruthy();
  expect(getPoints).toHaveBeenCalledExactlyOnceWith('/api/points/me');
  const personal = within(screen.getByRole('region', { name: '개인 모드' }));
  expect(personal.getByText(/오픈 30분 뒤 닫힘/)).toBeTruthy();
  expect(personal.getByLabelText<HTMLInputElement>('KSPO DOME').checked).toBe(true);
  expect(personal.getByLabelText<HTMLInputElement>('5분').checked).toBe(true);
  const locked = personal.getByRole<HTMLInputElement>('radio', { name: '3,000석 추후 예정' });
  expect(locked.disabled).toBe(true);
  expect(locked.closest('label')?.title).toBe('부하 테스트 후 열립니다');
  expect(personal.getByRole('status', { name: '경쟁률' }).textContent).toBe('약 3 : 1');
  expect(personal.getByRole('status', { name: '난이도 배수' }).textContent).toBe('×1.16');

  fireEvent.click(personal.getByLabelText('500석'));
  expect(personal.getByRole('status', { name: '경쟁률' }).textContent).toBe('약 2 : 1');
  expect(personal.getByRole('status', { name: '난이도 배수' }).textContent).toBe('×1.1');

  fireEvent.click(personal.getByLabelText('3,000명'));
  expect(personal.getByRole('status', { name: '경쟁률' }).textContent).toBe('약 6 : 1');
  expect(personal.getByRole('status', { name: '난이도 배수' }).textContent).toBe('×1.3');
});

it('keeps personal room setup available when the points summary fails', async () => {
  getPoints.mockRejectedValueOnce(new Error('Unavailable'));
  showLobby();

  expect(await screen.findByText('오늘 포인트 받는 개인 모드 정보를 불러오지 못했습니다.')).toBeTruthy();
  expect(screen.getByRole<HTMLButtonElement>('button', { name: '방 만들고 공연 정보 보기' }).disabled).toBe(false);
});

describe('UIR-REAL-10', () => {
  it('disables unavailable seat options and labels them as coming soon', async () => {
    showLobby();

    await screen.findByRole('radio', { name: '300석' });
    for (const seats of ['300', '500', '1,000']) {
      expect(screen.getByRole<HTMLInputElement>('radio', { name: `${seats}석` }).disabled).toBe(false);
    }
    for (const seats of ['3,000', '5,000', '10,000']) {
      expect(screen.getByRole<HTMLInputElement>('radio', { name: `${seats}석 추후 예정` }).disabled).toBe(true);
    }
    expect(screen.getByText('3,000석 이상은 부하 테스트로 확인한 뒤 엽니다')).toBeTruthy();

    fireEvent.click(screen.getByRole('button', { name: '방 만들고 공연 정보 보기' }));
    expect(await screen.findByRole('heading', { name: '공연 상세 목적지' })).toBeTruthy();
    expect(createRealRoom).toHaveBeenCalledWith({ templateId: 'last-train', seatCount: 300, botCount: 1000, waitMinutes: 5 });
  });

  it('uses server availability and submits the chosen difficulty and template', async () => {
    getRealTemplates.mockResolvedValue({
      ...templates,
      seatOptions: templates.seatOptions.map((option) => ({ ...option, available: option.seatCount <= 3000 })),
    });
    showLobby();

    fireEvent.click(await screen.findByRole('radio', { name: '올림픽홀' }));
    fireEvent.click(screen.getByRole('radio', { name: '3,000석' }));
    fireEvent.click(screen.getByRole('radio', { name: '3,000명' }));
    fireEvent.click(screen.getByRole('radio', { name: '1분' }));
    expect(screen.getByRole('status', { name: '경쟁률' }).textContent).toBe('약 1 : 1');

    fireEvent.click(screen.getByRole('button', { name: '방 만들고 공연 정보 보기' }));
    expect(await screen.findByRole('heading', { name: '공연 상세 목적지' })).toBeTruthy();
    expect(createRealRoom).toHaveBeenCalledWith({ templateId: 'wave-band', seatCount: 3000, botCount: 3000, waitMinutes: 1 });
  });

  it('links to an active room without creating another one', async () => {
    getActiveRealRoom.mockResolvedValue(room);
    showLobby();

    fireEvent.click(await screen.findByRole('link', { name: '진행 중인 방으로 이동' }));
    expect(screen.getByRole('heading', { name: '공연 상세 목적지' })).toBeTruthy();
    expect(createRealRoom).not.toHaveBeenCalled();
  });

  it('recovers the active room after another tab creates it', async () => {
    getActiveRealRoom.mockResolvedValueOnce(null).mockResolvedValueOnce(room);
    createRealRoom.mockRejectedValueOnce({ response: { data: { code: 'REAL_ROOM_ACTIVE' } } });
    showLobby();

    fireEvent.click(await screen.findByRole('button', { name: '방 만들고 공연 정보 보기' }));
    expect((await screen.findByRole('link', { name: '진행 중인 방으로 이동' })).getAttribute('href')).toBe('/real/42');
    expect(getActiveRealRoom).toHaveBeenCalledTimes(2);
  });

  it('allows retrying lobby setup after the active room lookup fails', async () => {
    getActiveRealRoom.mockRejectedValueOnce(new Error('Unavailable'));
    showLobby();

    expect((await screen.findByRole('alert')).textContent).toBe('방 설정을 불러오지 못했습니다.');
    fireEvent.click(screen.getByRole('button', { name: '다시 불러오기' }));
    expect(await screen.findByRole('button', { name: '방 만들고 공연 정보 보기' })).toBeTruthy();
  });

  it('reports a server-side seat lock without leaving the lobby', async () => {
    createRealRoom.mockRejectedValueOnce({ response: { data: { code: 'REAL_SEATS_LOCKED' } } });
    showLobby();

    fireEvent.click(await screen.findByRole('button', { name: '방 만들고 공연 정보 보기' }));
    expect((await screen.findByRole('alert')).textContent).toBe('선택한 좌석 수는 아직 열리지 않았습니다.');
    expect(screen.getByRole<HTMLButtonElement>('button', { name: '방 만들고 공연 정보 보기' }).disabled).toBe(false);
  });

  it('disables creation when the server has locked every seat option', async () => {
    getRealTemplates.mockResolvedValue({
      ...templates,
      seatOptions: templates.seatOptions.map((option) => ({ ...option, available: false })),
    });
    showLobby();

    const create = await screen.findByRole<HTMLButtonElement>('button', { name: '방 만들고 공연 정보 보기' });
    expect(create.disabled).toBe(true);
    fireEvent.click(create);
    expect(createRealRoom).not.toHaveBeenCalled();
  });

  it('lets the user try again when a conflicting room can no longer be recovered', async () => {
    createRealRoom.mockRejectedValueOnce({ response: { data: { code: 'REAL_ROOM_ACTIVE' } } });
    getActiveRealRoom.mockResolvedValueOnce(null).mockRejectedValueOnce(new Error('Unavailable'));
    showLobby();

    const create = await screen.findByRole<HTMLButtonElement>('button', { name: '방 만들고 공연 정보 보기' });
    fireEvent.click(create);
    expect((await screen.findByRole('alert')).textContent).toBe('방을 만들지 못했습니다. 다시 시도해 주세요.');
    expect(create.disabled).toBe(false);
  });
});

describe('UIR-ROUND-03 public lobby', () => {
  it('shows the next public round briefing, joined count and server countdown', async () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date('2027-01-01T10:00:00Z'));
    useServerOffset.mockReturnValue({ offset: 3_535_000, failed: false });
    showRound();
    await act(async () => { showLobby(); });

    const card = within(screen.getByRole('region', { name: /다음 회차.*20:00 오픈/ }));
    expect(get).toHaveBeenCalledExactlyOnceWith('/api/real/rounds/next');
    expect(card.getByRole('heading', { name: room.briefing.title })).toBeTruthy();
    expect(card.getByText(/KSPO DOME.*NOL.*500석.*참여 10,000명/)).toBeTruthy();
    expect(card.getByText(/실제 참여자 214명.*나머지는 봇/)).toBeTruthy();
    const timer = card.getByRole('timer', { name: '오픈까지' });
    expect(timer.textContent).toBe('01:05');
    act(() => vi.advanceTimersByTime(1000));
    expect(timer.textContent).toBe('01:04');
    act(() => vi.advanceTimersByTime(64_000));
    expect(card.queryByRole('button', { name: '참여하고 대기하기' })).toBeNull();
    expect(timer.textContent).toBe('00:00');
  });

  it('joins the waiting public round and opens its detail', async () => {
    showRound();
    post.mockResolvedValueOnce({ status: 200, data: { success: true, data: { ...nextRound, joined: true }, message: null } });
    showLobby();

    fireEvent.click(await screen.findByRole('button', { name: '참여하고 대기하기' }));
    expect(await screen.findByRole('heading', { name: '공용 공연 상세 목적지' })).toBeTruthy();
    expect(post).toHaveBeenCalledExactlyOnceWith('/api/real/rounds/41/join');
  });

  it('opens the public round detail without joining again', async () => {
    for (const status of ['WAITING', 'OPEN'] as const) {
      showRound({ status, joined: true });
      showLobby();

      fireEvent.click(await screen.findByRole('link', { name: '공연 정보로 이동' }));
      expect(screen.getByRole('heading', { name: '공용 공연 상세 목적지' })).toBeTruthy();
      expect(post).not.toHaveBeenCalled();
      cleanup();
    }
  });

  it('hides the public card when public rounds are disabled or unavailable', async () => {
    get.mockRejectedValueOnce({ response: { status: 404 } });
    for (let request = 1; request <= 2; request++) {
      await act(async () => { showLobby(); });

      expect(get).toHaveBeenNthCalledWith(request, '/api/real/rounds/next');
      expect(screen.queryByRole('region', { name: /다음 회차|진행 중 회차/ })).toBeNull();
      expect(screen.getByRole('button', { name: '방 만들고 공연 정보 보기' })).toBeTruthy();
      cleanup();
    }
  });

  it('keeps the public card usable after a join request fails', async () => {
    showRound();
    post.mockRejectedValueOnce(new Error('Unavailable'));
    showLobby();

    const join = await screen.findByRole<HTMLButtonElement>('button', { name: '참여하고 대기하기' });
    fireEvent.click(join);
    expect(await screen.findByRole('alert')).toBeTruthy();
    expect(join.disabled).toBe(false);
  });

  it('shows an open round to a nonparticipant without offering to join', async () => {
    showRound({ status: 'OPEN' });
    showLobby();

    const card = within(await screen.findByRole('region', { name: /진행 중 회차/ }));
    expect(card.queryByRole('button', { name: '참여하고 대기하기' })).toBeNull();
    expect(card.queryByRole('link', { name: '공연 정보로 이동' })).toBeNull();
  });

  it('waits for server clock synchronization before allowing a join', async () => {
    useServerOffset.mockReturnValue({ offset: null, failed: true });
    showRound();
    showLobby();

    const card = within(await screen.findByRole('region', { name: /다음 회차/ }));
    expect(card.getByRole('status').textContent).toBe('서버 시간 확인 실패');
    expect(card.getByRole('timer', { name: '오픈까지' }).textContent).toBe('—');
    expect(card.getByRole<HTMLButtonElement>('button', { name: '참여하고 대기하기' }).disabled).toBe(true);
  });
});
