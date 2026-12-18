import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { getMyPoints } from '../api/points';
import { getMyRecords, getRanking, type RankingResponse } from '../api/practice';
import { writeQuickClickRecords } from '../features/practice/quickClickRecords';
import { saveLocalRecord } from '../features/practice/localRecords';
import { useAuthStore } from '../store/authStore';
import PracticeHome from './PracticeHome';
import appHtml from '../../index.html?raw';

const { get } = vi.hoisted(() => ({ get: vi.fn() }));
vi.mock('../api/axios', () => ({ apiClient: { get } }));
vi.mock('../api/points', () => ({ getMyPoints: vi.fn() }));
vi.mock('../api/practice', () => ({ getRanking: vi.fn(), getMyRecords: vi.fn() }));

const ranking = vi.mocked(getRanking);
const records = vi.mocked(getMyRecords);
const points = vi.mocked(getMyPoints);
const player = { id: 42, email: 'member@example.test', name: '연습 회원', role: 'USER' as const, createdAt: '' };

function response(mode: RankingResponse['mode'], count = 0): RankingResponse {
  return {
    mode,
    siteId: 'basic',
    venueId: mode === 'practice' ? 'kspo-dome' : null,
    period: 'WEEK_KST',
    generatedAt: '2026-12-12T00:00:00Z',
    items: Array.from({ length: count }, (_, index) => ({
      rank: index + 1,
      nickname: `${mode}-player-${index + 1}`,
      reachedRound: 9 - index,
      totalMs: 1250 + 1000 * index,
    })),
  };
}

function Destination() {
  const { pathname, search, state } = useLocation();
  return <output aria-label="destination">{JSON.stringify({ pathname, ...(search && { search }), state })}</output>;
}

function showHome() {
  return render(
    <MemoryRouter>
      <Routes>
        <Route path="/" element={<PracticeHome />} />
        <Route path="/login" element={<Destination />} />
        <Route path="/practice" element={<Destination />} />
        <Route path="/practice/quick-click" element={<Destination />} />
        <Route path="/real" element={<Destination />} />
      </Routes>
    </MemoryRouter>,
  );
}

function stages() {
  return within(screen.getByRole('region', { name: 'STAGE SELECT' }));
}

function scores() {
  return within(screen.getByRole('region', { name: 'HIGH SCORES' }));
}

beforeEach(() => {
  localStorage.clear();
  useAuthStore.getState().clearAuth();
  get.mockReset().mockRejectedValue({ response: { status: 404 } });
  ranking.mockReset().mockImplementation(async (mode) => response(mode));
  records.mockReset().mockResolvedValue({});
  points.mockReset().mockResolvedValue({
    balance: 2715,
    today: { challengeGranted: 75, challengeCap: 150, personalPaidRounds: 1, personalCap: 4, betsPlaced: 2, betCap: 5 },
  });
});

afterEach(() => {
  cleanup();
  useAuthStore.getState().clearAuth();
  localStorage.clear();
});

describe('P10 practice home mockup alignment', () => {
  it('UIR-MK-01 shows the signed-in balance and KST daily progress without querying guest points', async () => {
    await act(async () => { showHome(); });
    expect(points).not.toHaveBeenCalled();
    expect(records).not.toHaveBeenCalled();
    expect(get).not.toHaveBeenCalled();

    await act(async () => useAuthStore.setState({ user: player }));
    const summary = within(screen.getByRole('region', { name: '플레이어 요약' }));
    expect(summary.getByText(player.name)).toBeTruthy();
    expect(summary.getByText('2,715P')).toBeTruthy();
    const quest = within(screen.getByRole('region', { name: 'DAILY QUEST' }));
    expect(quest.getByText(/KST 자정에 초기화/)).toBeTruthy();
    expect(quest.getByText('75/150P')).toBeTruthy();
    expect(quest.getByText('1/4')).toBeTruthy();
    expect(quest.queryByText('배수 도전')).toBeNull();

    act(() => useAuthStore.getState().clearAuth());
    expect(screen.queryByText('2,715P')).toBeNull();
    expect(screen.queryByText('75/150P')).toBeNull();
    expect(points).toHaveBeenCalledTimes(1);
    expect(records).toHaveBeenCalledTimes(1);
  });

  it('UIR-MK-02 puts scoped scoreboards before stages and explains the ranking rules', async () => {
    ranking.mockImplementation(async (mode) => response(mode, 6));
    showHome();

    const scoreSection = screen.getByRole('region', { name: 'HIGH SCORES' });
    const stageSection = screen.getByRole('region', { name: 'STAGE SELECT' });
    expect(scoreSection.compareDocumentPosition(stageSection) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(scores().getByText('THIS WEEK')).toBeTruthy();
    expect(scores().getByText(/빠른 클릭은 .*공개 랭킹 없이/)).toBeTruthy();
    const challenge = within(scores().getByRole('region', { name: '챌린지' }));
    const practice = within(scores().getByRole('region', { name: '좌석 게임 연습 (KSPO DOME)' }));
    expect(challenge.getByText('기본 연습')).toBeTruthy();
    expect(practice.getByText('기본 연습, KSPO DOME')).toBeTruthy();
    expect(challenge.getByText(/도달 라운드.*누적 시간/)).toBeTruthy();
    expect(practice.getByText(/공연장과 흐름별로 따로 집계/)).toBeTruthy();
    expect(await challenge.findByText('challenge-player-5')).toBeTruthy();
    expect(challenge.queryByText('challenge-player-6')).toBeNull();
    expect(await practice.findByText('practice-player-5')).toBeTruthy();
    expect(practice.queryByText('practice-player-6')).toBeNull();
    expect(ranking.mock.calls).toEqual([
      ['challenge', 'basic', undefined, 'WEEK_KST'], ['practice', 'basic', 'kspo-dome', 'WEEK_KST'],
    ]);
  });

  it("UIR-MK-24 shows this week's ranking with the KST week label", async () => {
    ranking.mockImplementation(async (mode) => response(mode, 1));
    await act(async () => { showHome(); });

    expect(scores().getByText('THIS WEEK')).toBeTruthy();
    expect(scores().getByText('challenge-player-1')).toBeTruthy();
    expect(scores().getByText('practice-player-1')).toBeTruthy();
    expect(ranking.mock.calls).toEqual([
      ['challenge', 'basic', undefined, 'WEEK_KST'],
      ['practice', 'basic', 'kspo-dome', 'WEEK_KST'],
    ]);
  });

  it('UIR-MK-21 highlights my practice rank once inside or outside the top five', async () => {
    const inside = response('practice', 7).items[1];
    const outside = response('challenge', 7).items[6];
    ranking.mockImplementation(async (mode) => {
      const result = response(mode, 7);
      const me = mode === 'practice' ? inside : outside;
      result.items[0].nickname = me.nickname;
      return { ...result, me };
    });
    useAuthStore.setState({ user: player, accessToken: 'test-session' });
    showHome();

    const challenge = within(scores().getByRole('region', { name: '챌린지' }));
    const practice = within(scores().getByRole('region', { name: '좌석 게임 연습 (KSPO DOME)' }));
    expect(within(await practice.findByRole('row', { name: /2 .*\(나\)/ })).getByText('(나)')).toBeTruthy();
    expect(practice.getAllByText('(나)')).toHaveLength(1);
    expect(practice.getAllByRole('row')).toHaveLength(6);
    expect(within(await challenge.findByRole('row', { name: /7 .*\(나\)/ })).getByText('(나)')).toBeTruthy();
    expect(challenge.getAllByText('(나)')).toHaveLength(1);
    expect(challenge.getAllByRole('row')).toHaveLength(7);

    await act(async () => useAuthStore.getState().clearAuth());
    expect(scores().queryByText('(나)')).toBeNull();
  });

  it('UIR-MK-03 shows scoped bests and carries the selected mode into seat practice', async () => {
    writeQuickClickRecords(null, { records: [], best: { ms: 391, at: 1 } });
    writeQuickClickRecords(player.id, { records: [], best: { ms: 817, at: 2 } });
    saveLocalRecord('basic:kspo-dome', { round: 6, totalMs: 1250 });
    saveLocalRecord('challenge:basic', { round: 3, totalMs: 1500 });
    saveLocalRecord('nol:kspo-dome', { round: 77, totalMs: 1 });
    records.mockResolvedValue({
      'practice:basic:kspo-dome': { round: 8, totalMs: 6500 },
      'challenge:nol:all': { round: 88, totalMs: 1 },
    });

    await act(async () => { showHome(); });
    const card = (name: RegExp) => within(stages().getByRole('link', { name }));
    expect(card(/빠른 클릭/).getByText('0.391초')).toBeTruthy();
    expect(card(/빠른 클릭/).getByText(/가상 참여자 10,000명/)).toBeTruthy();
    expect(card(/연습 모드/).getByText('R6')).toBeTruthy();
    expect(card(/챌린지 모드/).getByText('R3')).toBeTruthy();
    expect(screen.getByText(/실제 공연 예매는 각 예매처/)).toBeTruthy();

    await act(async () => useAuthStore.setState({ user: player }));
    expect(card(/빠른 클릭/).getByText('0.817초')).toBeTruthy();
    expect(card(/연습 모드/).getByText('R8')).toBeTruthy();
    expect(card(/챌린지 모드/).getByText('기록 없음')).toBeTruthy();
    expect(stages().queryByText(/R77|R88|R3/)).toBeNull();

    expect(stages().getByRole('link', { name: /연습 모드/ }).getAttribute('href')).toBe('/practice?mode=practice');
    fireEvent.click(stages().getByRole('link', { name: /챌린지 모드/ }));
    expect(JSON.parse(screen.getByRole('status', { name: 'destination' }).textContent!)).toMatchObject({
      pathname: '/practice', search: '?mode=challenge',
    });
  });

  it('keeps pending and failed home requests scoped to the active account', async () => {
    let completePoints!: (data: Awaited<ReturnType<typeof getMyPoints>>) => void;
    let completeRecords!: (data: Awaited<ReturnType<typeof getMyRecords>>) => void;
    points.mockReturnValueOnce(new Promise((resolve) => { completePoints = resolve; })).mockRejectedValueOnce(new Error());
    records.mockReturnValueOnce(new Promise((resolve) => { completeRecords = resolve; })).mockRejectedValueOnce(new Error());
    useAuthStore.setState({ user: player });
    showHome();
    expect(screen.getByText('오늘의 보상 진행 상황을 불러오는 중입니다.')).toBeTruthy();
    expect(stages().getAllByText('불러오는 중')).toHaveLength(2);

    await act(async () => useAuthStore.setState({ user: { ...player, id: 43, name: '다른 회원' } }));
    expect(screen.getByText('오늘의 보상 진행 상황을 불러오지 못했습니다.')).toBeTruthy();
    expect(stages().getAllByText('조회 실패')).toHaveLength(2);
    await act(async () => {
      completePoints({ balance: 718, today: { challengeGranted: 0, challengeCap: 150, personalPaidRounds: 0, personalCap: 4 } });
      completeRecords({ 'challenge:basic:all': { round: 36, totalMs: 980 } });
    });
    expect(screen.getByText('다른 회원')).toBeTruthy();
    expect(screen.queryByText('718P')).toBeNull();
    expect(stages().queryByText('R36')).toBeNull();
  });
});

describe('UIR-HOME-01', () => {
  it('lists the playable stages with their routes', async () => {
    useAuthStore.setState({
      user: { id: 1, email: 'player@example.test', name: 'Player', role: 'USER', createdAt: '' },
    });
    showHome();

    const quickClick = stages().getByRole('link', { name: '01 빠른 클릭' });
    expect(quickClick.getAttribute('href')).toBe('/practice/quick-click');
    expect(stages().getByRole('link', { name: /02.*좌석 게임 연습/ }).getAttribute('href')).toBe('/practice?mode=practice');
    expect(stages().getByRole('link', { name: /03.*챌린지/ }).getAttribute('href')).toBe('/practice?mode=challenge');
    expect(await scores().findAllByText('등록된 기록이 없습니다.')).toHaveLength(2);
  });

  it('opens the real-mode lobby from stage 04 for signed-in users', async () => {
    useAuthStore.setState({
      user: { id: 1, email: 'player@example.test', name: 'Player', role: 'USER', createdAt: '' },
    });
    await act(async () => { showHome(); });

    fireEvent.click(stages().getByRole('link', { name: /04.*실전 모의 티켓팅/ }));
    expect(JSON.parse(screen.getByRole('status', { name: 'destination' }).textContent!).pathname).toBe('/real');
  });

  it('sends guests to login from the real-mode stage', async () => {
    let finishRanking!: (result: RankingResponse) => void;
    ranking.mockReturnValueOnce(new Promise((resolve) => { finishRanking = resolve; }));
    showHome();

    const realMode = stages().getByRole('link', { name: /04.*실전 모의 티켓팅.*로그인 필요/ });
    fireEvent.click(realMode);
    expect(JSON.parse(screen.getByRole('status', { name: 'destination' }).textContent!)).toEqual({
      pathname: '/login',
      state: { from: { pathname: '/real' } },
    });

    await act(async () => finishRanking(response('challenge')));
  });
});

describe('UIR-CLICK-03', () => {
  it('links the quick click stage to the game', async () => {
    await act(async () => { showHome(); });

    fireEvent.click(stages().getByRole('link', { name: '01 빠른 클릭' }));
    expect(JSON.parse(screen.getByRole('status', { name: 'destination' }).textContent!).pathname).toBe('/practice/quick-click');
  });
});

describe('UIR-HOME-05', () => {
  it('shows the top five records per mode from the ranking API', async () => {
    ranking.mockImplementation(async (mode) => response(mode, 6));
    showHome();

    expect(ranking).toHaveBeenCalledWith('challenge', 'basic', undefined, 'WEEK_KST');
    expect(ranking).toHaveBeenCalledWith('practice', 'basic', 'kspo-dome', 'WEEK_KST');
    const challenge = within(await scores().findByRole('table', { name: '챌린지' }));
    const practice = within(await scores().findByRole('table', { name: '좌석 게임 연습 (KSPO DOME)' }));

    for (const [board, mode] of [[challenge, 'challenge'], [practice, 'practice']] as const) {
      const rows = board.getAllByRole('row').slice(1);
      expect(rows.map((row) => within(row).getAllByRole('cell').map((cell) => cell.textContent))).toEqual([
        ['1', `${mode}-player-1`, '9라운드', '1.25초'],
        ['2', `${mode}-player-2`, '8라운드', '2.25초'],
        ['3', `${mode}-player-3`, '7라운드', '3.25초'],
        ['4', `${mode}-player-4`, '6라운드', '4.25초'],
        ['5', `${mode}-player-5`, '5라운드', '5.25초'],
      ]);
    }
  });

  it('keeps stage selection working when the ranking request fails', async () => {
    ranking.mockImplementation(async (mode) => {
      if (mode === 'challenge') throw new Error('Ranking unavailable');
      return response(mode, 1);
    });
    showHome();

    const challenge = within(scores().getByRole('region', { name: '챌린지' }));
    expect(await challenge.findByText('랭킹을 불러오지 못했습니다')).toBeTruthy();
    expect(await scores().findByText('practice-player-1')).toBeTruthy();
    fireEvent.click(stages().getByRole('link', { name: /좌석 게임 연습/ }));
    expect(JSON.parse(screen.getByRole('status', { name: 'destination' }).textContent!)).toMatchObject({
      pathname: '/practice', search: '?mode=practice',
    });
  });

  it('does not show a real round board before P6', async () => {
    ranking.mockImplementation(async (mode) => response(mode, 1));
    showHome();

    expect(await scores().findAllByRole('table')).toHaveLength(2);
    expect(scores().queryByRole('heading', { name: /실전|회차/ })).toBeNull();
    expect(ranking).toHaveBeenCalledTimes(2);
  });

  it('shows the last public round board only when the API returns a ranking', async () => {
    useAuthStore.setState({
      user: { id: 1, email: 'player@example.test', name: 'Player', role: 'USER', createdAt: '' },
    });
    const entries = Array.from({ length: 6 }, (_, index) => ({
      rank: index + 1, nickname: `real-player-${index + 1}`, clickMs: 250, totalMs: 1200,
    }));
    const data = { securedCount: 25, realCount: 50, items: entries, me: null };
    get.mockResolvedValueOnce({ status: 200, data: { success: true, data, message: null } })
      .mockResolvedValueOnce({ status: 204, data: '' })
      .mockRejectedValueOnce({ response: { status: 404 } })
      .mockRejectedValueOnce(new Error('Ranking unavailable'));

    await act(async () => { showHome(); });
    const board = within(scores().getByRole('region', { name: 'REAL ROUND' }));
    expect(get).toHaveBeenCalledExactlyOnceWith('/api/real/rounds/last/ranking?limit=5');
    expect(board.getAllByRole('row')).toHaveLength(6);
    expect(board.getByText('real-player-5')).toBeTruthy();
    expect(board.queryByText('real-player-6')).toBeNull();
    cleanup();

    for (let request = 2; request <= 4; request++) {
      await act(async () => { showHome(); });
      expect(get).toHaveBeenNthCalledWith(request, '/api/real/rounds/last/ranking?limit=5');
      expect(scores().queryByRole('region', { name: 'REAL ROUND' })).toBeNull();
      cleanup();
    }
  });

  it('shows an empty real round board when a round has no ranked players', async () => {
    useAuthStore.setState({
      user: { id: 1, email: 'player@example.test', name: 'Player', role: 'USER', createdAt: '' },
    });
    get.mockResolvedValueOnce({
      status: 200, data: { success: true, data: { securedCount: 0, realCount: 3, items: [], me: null }, message: null },
    });
    showHome();

    const board = within(await scores().findByRole('region', { name: 'REAL ROUND' }));
    expect(board.getByText('등록된 기록이 없습니다.')).toBeTruthy();
  });
});

describe('UIR-HOME-07 practice home font', () => {
  it('loads Press Start 2P from the app HTML without adding a page stylesheet', async () => {
    const html = new DOMParser().parseFromString(appHtml, 'text/html');
    const font = 'link[rel="stylesheet"][href*="family=Press+Start+2P"]';
    await act(async () => { showHome(); });

    expect.soft(html.head.querySelectorAll(font)).toHaveLength(1);
    expect(document.querySelector(font)).toBeNull();
  });
});

it("UIR-MK-27 shows today's game points with the game-grant label", async () => {
  useAuthStore.setState({ user: player });
  for (const gameGranted of [1234, 0]) {
    points.mockResolvedValueOnce({
      balance: 700,
      today: { gameGranted, challengeGranted: 0, challengeCap: 150, personalPaidRounds: 0, personalCap: 4 },
    });
    await act(async () => { showHome(); });
    const summary = within(screen.getByRole('region', { name: '플레이어 요약' }));
    expect(summary.getByText('TODAY 게임 지급').nextElementSibling?.textContent).toBe(gameGranted ? '+1,234P' : '+0P');
    expect(summary.getByText('700P')).toBeTruthy();
    cleanup();
  }
});

it('UIR-MK-21 reloads home ranks after token refresh', async () => {
  useAuthStore.setState({ user: player, accessToken: 'old-session' });
  await act(async () => { showHome(); });
  expect(scores().queryByText('(나)')).toBeNull();
  ranking.mockImplementation(async (mode) => ({
    ...response(mode), me: { rank: 8, nickname: 'player', reachedRound: 3, totalMs: 600 },
  }));
  await act(async () => useAuthStore.setState({ accessToken: 'renewed-session' }));
  expect(scores().getAllByText('(나)')).toHaveLength(2);
});

it('GC-02 home entry', async () => {
  await act(async () => { showHome(); });
  const link = stages().getByRole('link', { name: /보안문자 연습/ });
  expect(link.getAttribute('href')).toBe('/practice/captcha');
  expect(within(link).queryByText('BEST')).toBeNull();
});
