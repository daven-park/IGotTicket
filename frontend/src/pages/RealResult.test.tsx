import { cleanup, render, screen, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { room } from '../features/real/fixtures';
import RealResult from './RealResult';

const { get } = vi.hoisted(() => ({ get: vi.fn() }));
vi.mock('../api/axios', () => ({ apiClient: { get } }));

const detail = { ...room, mode: 'PUBLIC', briefing: { ...room.briefing, seats: 500 } };
const result = {
  mode: 'PUBLIC', outcome: 'SUCCESS', clickMs: 214, queuePosition: 12, queueTotal: 10_000,
  realCount: 214, botCount: 9786, seat: { grade: 'R', section: 'A', row: '12', number: 7 }, totalMs: 5129,
};
const items = Array.from({ length: 6 }, (_, index) => ({
  rank: index + 1, nickname: `player-${index + 1}`, clickMs: 100 + index, totalMs: 1000 + index,
}));
const ranking = { securedCount: 87, realCount: 214, items, me: { rank: 12, clickMs: 214, totalMs: 5129 } };

function setupRanking(
  response: Omit<typeof ranking, 'me'> & { me: typeof ranking.me | null } = ranking,
  resultResponse: unknown = result,
) {
  get.mockImplementation(async (url: string) => {
    const responses: Record<string, unknown> = {
      '/api/real/rooms/42/result': resultResponse,
      '/api/real/rooms/42': detail,
      '/api/real/rounds/42/ranking?limit=5': response,
    };
    const data = responses[url];
    if (!data) throw new Error(`Unexpected URL ${url}`);
    return { status: 200, data: { success: true, data, message: null } };
  });
}

function showResult() {
  render(
    <MemoryRouter initialEntries={['/real/42/result']}>
      <Routes>
        <Route path="/real/:roomId/result" element={<RealResult />} />
      </Routes>
    </MemoryRouter>,
  );
}

beforeEach(() => { get.mockReset(); });
afterEach(cleanup);

describe('UIR-PT-03 real result points', () => {
  it('shows pointsGranted for personal and public results', async () => {
    const { mode: _publicMode, ...personalResult } = result;
    setupRanking(ranking, { ...personalResult, realCount: 1, pointsGranted: 174 });
    showResult();
    expect(await screen.findByText('+174 P')).toBeTruthy();
    cleanup();

    setupRanking(ranking, { ...result, outcome: 'SOLD_OUT', seat: null, pointsGranted: 10 });
    showResult();
    expect(await screen.findByText('+10 P')).toBeTruthy();
    expect(await screen.findByRole('region', { name: '20:00 회차 랭킹' })).toBeTruthy();
  });

  it('hides the points award when pointsGranted is zero', async () => {
    setupRanking(ranking, { ...result, pointsGranted: 0 });
    showResult();
    expect(await screen.findByRole('region', { name: '20:00 회차 랭킹' })).toBeTruthy();
    expect(screen.queryByText(/^\+[\d,]+ P$/)).toBeNull();
  });
});

describe('UIR-ROUND-04 public result ranking', () => {
  it('shows the top five, my rank outside the top five, and both participant counts', async () => {
    setupRanking();
    showResult();

    const board = within(await screen.findByRole('region', { name: '20:00 회차 랭킹' }));
    expect(get).toHaveBeenCalledWith('/api/real/rounds/42/ranking?limit=5');
    expect(board.getByText('좌석 확보 87명 / 실제 참여 214명')).toBeTruthy();
    expect(board.getAllByRole('columnheader').map((column) => column.textContent)).toEqual(['순위', '참여자', '클릭', '총 소요']);
    const rows = board.getAllByRole('row').slice(1);
    expect(rows.map((row) => within(row).getAllByRole('cell').map((cell) => cell.textContent))).toEqual([
      ['1', 'player-1', '100 ms', '1.000초'],
      ['2', 'player-2', '101 ms', '1.001초'],
      ['3', 'player-3', '102 ms', '1.002초'],
      ['4', 'player-4', '103 ms', '1.003초'],
      ['5', 'player-5', '104 ms', '1.004초'],
      ['12', '나', '214 ms', '5.129초'],
    ]);
    expect(rows[5].className).toMatch(/(?:bg|text)-(?:red|rose)-/);
  });

  it('shows an unranked state when my rank is null', async () => {
    setupRanking({ ...ranking, me: null });
    showResult();

    const board = within(await screen.findByRole('region', { name: '20:00 회차 랭킹' }));
    expect(board.getByText('순위 없음')).toBeTruthy();
    expect(board.getAllByRole('row')).toHaveLength(6);
  });

  it('highlights my row once when I am already in the top five', async () => {
    setupRanking({ ...ranking, me: items[1] });
    showResult();

    const board = within(await screen.findByRole('region', { name: '20:00 회차 랭킹' }));
    expect(board.getAllByRole('row')).toHaveLength(6);
    expect(board.getByRole('row', { name: /player-2/ }).className).toMatch(/(?:bg|text)-(?:red|rose)-/);
  });

  it('keeps the booking result visible when the round ranking request fails', async () => {
    setupRanking();
    get.mockResolvedValueOnce({ status: 200, data: { success: true, data: result, message: null } })
      .mockResolvedValueOnce({ status: 200, data: { success: true, data: detail, message: null } })
      .mockRejectedValueOnce(new Error('Ranking unavailable'));
    showResult();

    expect(await screen.findByText('회차 랭킹을 불러오지 못했습니다.')).toBeTruthy();
    expect(screen.getByRole('heading', { name: '예매 성공' })).toBeTruthy();
  });

  it('keeps personal results free of public ranking requests', async () => {
    get.mockResolvedValueOnce({ status: 200, data: { success: true, data: { ...result, mode: undefined, realCount: 1 }, message: null } });
    showResult();

    expect(await screen.findByRole('heading', { name: '예매 성공' })).toBeTruthy();
    expect(get).toHaveBeenCalledExactlyOnceWith('/api/real/rooms/42/result');
    expect(screen.queryByRole('region', { name: /회차 랭킹/ })).toBeNull();
  });
});
