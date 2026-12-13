import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { getRanking, type RankingResponse } from '../api/practice';
import { useAuthStore } from '../store/authStore';
import PracticeHome from './PracticeHome';
import appHtml from '../../index.html?raw';

const { get } = vi.hoisted(() => ({ get: vi.fn() }));
vi.mock('../api/axios', () => ({ apiClient: { get } }));
vi.mock('../api/practice', () => ({ getRanking: vi.fn() }));

const ranking = vi.mocked(getRanking);

function response(mode: RankingResponse['mode'], count = 0): RankingResponse {
  return {
    mode,
    siteId: 'basic',
    venueId: mode === 'practice' ? 'kspo-dome' : null,
    period: 'ALL',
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
  const { pathname, state } = useLocation();
  return <output aria-label="destination">{JSON.stringify({ pathname, state })}</output>;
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
  useAuthStore.getState().clearAuth();
  get.mockReset().mockRejectedValue({ response: { status: 404 } });
  ranking.mockReset().mockImplementation(async (mode) => response(mode));
});

afterEach(() => {
  cleanup();
  useAuthStore.getState().clearAuth();
});

describe('UIR-HOME-01', () => {
  it('lists the stages with their routes and marks unbuilt ones as coming soon', async () => {
    useAuthStore.setState({
      user: { id: 1, email: 'player@example.test', name: 'Player', role: 'USER', createdAt: '' },
    });
    showHome();

    const quickClick = stages().getByRole('link', { name: '01 빠른 클릭' });
    expect(quickClick.getAttribute('href')).toBe('/practice/quick-click');
    expect(stages().getByRole('link', { name: /02.*좌석 게임 연습/ }).getAttribute('href')).toBe('/practice');
    expect(stages().getByRole('link', { name: /03.*챌린지/ }).getAttribute('href')).toBe('/practice');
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

    expect(ranking).toHaveBeenCalledWith('challenge', 'basic');
    expect(ranking).toHaveBeenCalledWith('practice', 'basic', 'kspo-dome');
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
    expect(JSON.parse(screen.getByRole('status', { name: 'destination' }).textContent!).pathname).toBe('/practice');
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
