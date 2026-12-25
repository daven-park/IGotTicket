import { act, cleanup, render, screen, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { room } from '../features/real/fixtures';
import type { RealPublicDetail, RealRoom } from '../types/real';
import RealResult from './RealResult';

const { get } = vi.hoisted(() => ({ get: vi.fn() }));
vi.mock('../api/axios', () => ({ apiClient: { get } }));

const detail: RealPublicDetail = { ...room, mode: 'PUBLIC', briefing: { ...room.briefing, seats: 500 } };
const result = {
  mode: 'PUBLIC', outcome: 'SUCCESS', clickMs: 214, queuePosition: 12, queueTotal: 10_000,
  realCount: 214, botCount: 9786, seat: { grade: 'R', section: 'A', row: '12', number: 7 }, totalMs: 5129,
};
const items = Array.from({ length: 6 }, (_, index) => ({
  rank: index + 1, nickname: `player-${index + 1}`, clickMs: 100 + index, totalMs: 1000 + index,
}));
const ranking = { securedCount: 87, realCount: 214, items, me: { rank: 12, clickMs: 214, totalMs: 5129 } };
const betPath = '/api/real/rooms/42/bet';
const monthlyPath = '/api/points/bets/monthly?limit=5';
const monthlyItems = Array.from({ length: 6 }, (_, index) => ({
  rank: index + 1, nickname: `monthly-${index + 1}`, wins: 6 - index, wonPoints: 1200 - 100 * index,
}));
const monthly = { month: '2026-12', items: monthlyItems, me: { rank: 12, nickname: '나', wins: 2, wonPoints: 400 } };

function setupRanking(
  response: Omit<typeof ranking, 'me'> & { me: typeof ranking.me | null } = ranking,
  resultResponse: unknown = result,
  { betStatus = 404, bet, monthlyRanking, roundError = false, monthlyError = false, roomDetail = detail }: {
    betStatus?: number;
    bet?: string;
    monthlyRanking?: Omit<typeof monthly, 'me'> & { me: typeof monthly.me | null };
    roundError?: boolean;
    monthlyError?: boolean;
    roomDetail?: RealRoom | RealPublicDetail | null;
  } = {},
) {
  get.mockImplementation(async (url: string) => {
    if (url === betPath && betStatus === 204) return { status: 204, data: '' };
    if (url === betPath && betStatus >= 400) throw { response: { status: betStatus } };
    if (url === monthlyPath && monthlyError) throw new Error('Ranking unavailable');
    if (url === monthlyPath && !monthlyRanking) throw { response: { status: 404 } };
    if (url === '/api/real/rounds/42/ranking?limit=5' && roundError) throw new Error('Ranking unavailable');
    const responses: Record<string, unknown> = {
      '/api/real/rooms/42/result': resultResponse,
      '/api/real/rooms/42': roomDetail,
      '/api/real/rounds/42/ranking?limit=5': response,
      [betPath]: {
        id: 42, roomId: 42, target: 'SEAT', stake: 101, multiplier: 1.5, status: bet,
        createdAt: '2026-12-12T03:00:00Z', settledAt: bet === 'PLACED' ? null : '2026-12-12T03:10:00Z',
      },
      [monthlyPath]: monthlyRanking,
    };
    const data = responses[url];
    if (!data) throw new Error(`Unexpected URL ${url}`);
    return { status: 200, data: { success: true, data, message: null } };
  });
}

function showResult(entry: string | { pathname: string; state: { bookingId: number } } = '/real/42/result') {
  render(
    <MemoryRouter initialEntries={[entry]}>
      <Routes>
        <Route path="/real/:roomId/result" element={<RealResult />} />
      </Routes>
    </MemoryRouter>,
  );
}

beforeEach(() => { get.mockReset(); });
afterEach(cleanup);

describe('UIR-MK-13 result layout', () => {
  it('UIR-MK-13 shows outcome wait percentile and measured milestones with both navigation links', async () => {
    setupRanking(ranking, { ...result, mode: undefined, queuePosition: 201, queueTotal: 704, realCount: 1, botCount: 1000 });
    showResult();

    const banner = within(await screen.findByRole('region', { name: '예매 결과' }));
    expect(banner.getByRole('heading', { name: '예매 성공' })).toBeTruthy();
    expect(banner.getByText('좌석 확보')).toBeTruthy();
    expect(banner.getByText('R석 A 구역 12행 7번')).toBeTruthy();
    expect(banner.getByRole('link', { name: '실전 로비' }).getAttribute('href')).toBe('/real');
    expect(banner.getByRole('link', { name: '연습 홈' }).getAttribute('href')).toBe('/');

    const summary = within(screen.getByRole('region', { name: '예매 기록 요약' }));
    expect(summary.getByText('오픈부터 예매하기 클릭까지')).toBeTruthy();
    expect(summary.getByText('오픈부터 예매 완료까지')).toBeTruthy();
    expect(summary.getByText('0.21초')).toBeTruthy();
    expect(summary.getAllByRole('definition').map((item) => item.textContent)).toContain('201 / 704');
    expect(summary.getByText('상위 29%')).toBeTruthy();
    expect(summary.getByText('실제 1명, 봇 1,000명')).toBeTruthy();
    expect(summary.getByText('5.13초')).toBeTruthy();

    const timeline = within(screen.getByRole('region', { name: '단계별 기록' }));
    const milestones = timeline.getAllByRole('listitem');
    expect(milestones).toHaveLength(2);
    expect(within(milestones[0]).getByText('예매하기 클릭 (대기열 입장)')).toBeTruthy();
    expect(within(milestones[0]).getByText('0.21초')).toBeTruthy();
    expect(within(milestones[0]).getByText('201번째')).toBeTruthy();
    expect(within(milestones[1]).getByText('예매 완료')).toBeTruthy();
    expect(within(milestones[1]).getByText('5.13초')).toBeTruthy();
    expect(screen.queryByRole('region', { name: /랭킹|배수 도전/ })).toBeNull();
  });

  it('grades only the secured zone and lists the target round after concert cleanup', async () => {
    const archivedRoom: RealRoom = { ...room, status: 'CLOSED', concertId: null };
    setupRanking(ranking, { ...result, mode: undefined, seat: { ...result.seat, section: 'VIP' } }, { roomDetail: archivedRoom });
    showResult({ pathname: '/real/42/result', state: { bookingId: 59 } });

    expect(await screen.findByText('1 / 1')).toBeTruthy();
    expect(screen.getByText('목표 구역 일치')).toBeTruthy();
    expect(screen.getByText('목표 회차 2회차')).toBeTruthy();
    expect(screen.getByText('예매 번호 59')).toBeTruthy();
    cleanup();

    setupRanking(ranking, { ...result, mode: undefined, seat: { ...result.seat, section: 'B' } }, { roomDetail: archivedRoom });
    showResult();
    expect(await screen.findByText('0 / 1')).toBeTruthy();
    expect(screen.getByText('목표 구역 불일치')).toBeTruthy();
    expect(screen.getByText('목표 회차 2회차')).toBeTruthy();
  });

  it('keeps the secured seat visible if the briefing lookup fails', async () => {
    setupRanking(ranking, { ...result, mode: undefined, queueTotal: 0 }, { roomDetail: null });
    await act(async () => showResult());

    expect(screen.getByText('R석 A 구역 12행 7번')).toBeTruthy();
    expect(screen.queryByText('브리핑 정답')).toBeNull();
    expect(screen.queryByText(/상위 .*%/)).toBeNull();
  });

  it('preserves both failure reasons and only lists milestones with stored times', async () => {
    setupRanking(ranking, { ...result, outcome: 'SOLD_OUT', seat: null, totalMs: null, queuePosition: null, queueTotal: null });
    showResult();

    const banner = within(await screen.findByRole('region', { name: '예매 결과' }));
    expect(banner.getByRole('heading', { name: '좌석 매진' })).toBeTruthy();
    expect(banner.getByText('좌석 미확보')).toBeTruthy();
    expect(banner.getByRole('link', { name: '다음 회차 입장' }).getAttribute('href')).toBe('/real');
    const milestones = within(screen.getByRole('region', { name: '단계별 기록' })).getAllByRole('listitem');
    expect(milestones).toHaveLength(1);
    expect(within(milestones[0]).getByText('예매하기 클릭 (대기열 입장)')).toBeTruthy();
    expect(screen.queryByText('브리핑 정답')).toBeNull();
    cleanup();
    get.mockClear();

    setupRanking(ranking, { ...result, mode: undefined, outcome: 'NOT_FINISHED', clickMs: null,
      seat: null, totalMs: null, queuePosition: null, queueTotal: null });
    showResult();
    expect(await screen.findByRole('heading', { name: '예매 미완료' })).toBeTruthy();
    const timeline = within(screen.getByRole('region', { name: '단계별 기록' }));
    expect(timeline.queryByRole('listitem')).toBeNull();
    expect(timeline.getByText('저장된 기록이 없습니다.')).toBeTruthy();
    expect(get).not.toHaveBeenCalledWith('/api/real/rooms/42');
  });

  it('shows a load failure and retries without leaving the result', async () => {
    setupRanking();
    get.mockRejectedValueOnce(new Error('Result unavailable'));
    showResult();
    expect((await screen.findByRole('alert')).textContent).toBe('예매 결과를 불러오지 못했습니다.');
    await act(async () => screen.getByRole('button', { name: '다시 시도' }).click());
    expect(await screen.findByRole('heading', { name: '예매 성공' })).toBeTruthy();
  });

  it('does not request results for an invalid room id', () => {
    showResult('/real/invalid/result');
    expect(screen.getByRole('alert').textContent).toBe('예매 결과를 불러오지 못했습니다.');
    expect(get).not.toHaveBeenCalled();
  });
});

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
      ['1', 'player-1', '100 ms', '1.00초'],
      ['2', 'player-2', '101 ms', '1.00초'],
      ['3', 'player-3', '102 ms', '1.00초'],
      ['4', 'player-4', '103 ms', '1.00초'],
      ['5', 'player-5', '104 ms', '1.00초'],
      ['12', '나', '214 ms', '5.13초'],
    ]);
    expect(rows[5].className).toContain('text-[color:var(--ticket-highlight)]');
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
    expect(board.getByRole('row', { name: /player-2/ }).className).toContain('text-[color:var(--ticket-highlight)]');
  });

  it('keeps the booking result visible when the round ranking request fails', async () => {
    setupRanking(ranking, result, { roundError: true });
    showResult();

    expect(await screen.findByText('회차 랭킹을 불러오지 못했습니다.')).toBeTruthy();
    expect(screen.getByRole('heading', { name: '예매 성공' })).toBeTruthy();
  });

  it('keeps personal results free of public ranking requests', async () => {
    setupRanking(ranking, { ...result, mode: undefined, realCount: 1 });
    await act(async () => showResult());

    expect(screen.getByRole('heading', { name: '예매 성공' })).toBeTruthy();
    expect(get).not.toHaveBeenCalledWith('/api/real/rounds/42/ranking?limit=5');
    expect(get).not.toHaveBeenCalledWith(monthlyPath);
    expect(screen.queryByRole('region', { name: /회차 랭킹/ })).toBeNull();
  });
});

describe('UIR-BET-02 bet settlement', () => {
  it('shows pending, won and lost settlements from my bet', async () => {
    for (const [bet, label] of [['PLACED', '정산 대기'], ['WON', '당첨 지급 +151 P'], ['LOST', '도전 실패']]) {
      setupRanking(ranking, { ...result, outcome: 'NOT_FINISHED', mode: bet === 'LOST' ? 'PUBLIC' : undefined }, { betStatus: 200, bet });
      showResult();

      const settlement = within(await screen.findByRole('region', { name: '배수 도전 정산' }));
      expect(get).toHaveBeenCalledWith(betPath);
      expect(settlement.getByText('좌석 확보 ×1.5')).toBeTruthy();
      expect(settlement.getByText(label)).toBeTruthy();
      cleanup();
    }
  });

  it('hides settlement when my bet is absent or betting is disabled', async () => {
    for (const betStatus of [204, 404]) {
      get.mockClear();
      setupRanking(ranking, result, { betStatus });
      await act(async () => showResult());

      expect(get).toHaveBeenCalledWith(betPath);
      expect(screen.queryByRole('region', { name: '배수 도전 정산' })).toBeNull();
      cleanup();
    }
  });
});

describe('UIR-BET-04 monthly bet ranking', () => {
  it('shows the monthly board beside the round board with wins, won points and my rank', async () => {
    setupRanking(ranking, result, { monthlyRanking: monthly });
    showResult();

    const roundBoard = await screen.findByRole('region', { name: '20:00 회차 랭킹' });
    const monthlyBoard = await screen.findByRole('region', { name: '이달의 배수 도전' });
    expect(roundBoard.nextElementSibling).toBe(monthlyBoard);
    expect(get).toHaveBeenCalledWith(monthlyPath);

    const board = within(monthlyBoard);
    expect(board.getByText('매월 1일 초기화 · 성공으로 받은 포인트 합계')).toBeTruthy();
    expect(board.getAllByRole('columnheader').map((header) => header.textContent)).toEqual(['순위', '참여자', '성공', '획득']);
    expect(board.getAllByRole('row').slice(1).map((row) => within(row).getAllByRole('cell').map((cell) => cell.textContent))).toEqual([
      ['1', 'monthly-1', '6', '1,200 P'],
      ['2', 'monthly-2', '5', '1,100 P'],
      ['3', 'monthly-3', '4', '1,000 P'],
      ['4', 'monthly-4', '3', '900 P'],
      ['5', 'monthly-5', '2', '800 P'],
      ['12', '나', '2', '400 P'],
    ]);
  });

  it('shows an unranked state when the monthly response has no rank for me', async () => {
    setupRanking(ranking, result, { monthlyRanking: { ...monthly, items: [], me: null } });
    showResult();

    const board = within(await screen.findByRole('region', { name: '이달의 배수 도전' }));
    expect(board.getByText('순위 없음')).toBeTruthy();
    expect(board.getAllByRole('row')).toHaveLength(1);
  });

  it('hides the monthly board when betting is disabled', async () => {
    setupRanking();
    await act(async () => showResult());

    expect(get).toHaveBeenCalledWith(monthlyPath);
    expect(screen.getByRole('region', { name: '20:00 회차 랭킹' })).toBeTruthy();
    expect(screen.queryByRole('region', { name: '이달의 배수 도전' })).toBeNull();
  });

  it('highlights my monthly rank without adding a duplicate top-five row', async () => {
    setupRanking(ranking, result, { monthlyRanking: { ...monthly, me: monthlyItems[1] } });
    showResult();

    const board = within(await screen.findByRole('region', { name: '이달의 배수 도전' }));
    expect(board.getAllByRole('row')).toHaveLength(6);
    expect(board.getByRole('row', { name: /monthly-2/ }).className).toContain('text-[color:var(--ticket-highlight)]');
  });

  it('keeps the booking result and round board visible when P8 lookups fail', async () => {
    setupRanking(ranking, result, { betStatus: 500, monthlyError: true });
    showResult();

    expect(await screen.findByText('도전 정산을 불러오지 못했습니다.')).toBeTruthy();
    expect(await screen.findByText('월간 도전 랭킹을 불러오지 못했습니다.')).toBeTruthy();
    expect(screen.getByRole('heading', { name: '예매 성공' })).toBeTruthy();
    expect(screen.getByRole('region', { name: '20:00 회차 랭킹' })).toBeTruthy();
  });
});

describe('Room rewards', () => {
  const publicResult = {
    ...result, pointsGranted: 132,
    pointsBySource: { REAL_PERSONAL: 0, REAL_PUBLIC_SUCCESS: 122, REAL_PUBLIC_JOIN: 10 },
  };

  it("UIR-MK-23 renders the room's granted points by source type and keeps historical totals readable", async () => {
    setupRanking(ranking, publicResult, { roomDetail: null });
    await act(async () => showResult());
    const rewards = within(screen.getByRole('region', { name: '포인트' }));
    expect(rewards.getAllByRole('term').map((row) => row.textContent)).toEqual(['공용 성공', '공용 참여', '실전 보상 합계']);
    expect(rewards.getAllByRole('definition').map((row) => row.textContent)).toEqual(['+122 P', '+10 P', '+132 P']);
    cleanup();

    setupRanking(ranking, { ...result, mode: undefined, pointsGranted: 80,
      pointsBySource: { REAL_PERSONAL: 80, REAL_PUBLIC_SUCCESS: 0, REAL_PUBLIC_JOIN: 0 } });
    await act(async () => showResult());
    expect(screen.getByText('개인 성공').nextElementSibling?.textContent).toBe('+80 P');
    expect(screen.queryByText('공용 참여')).toBeNull();
    cleanup();

    setupRanking(ranking, { ...result, pointsGranted: 77 }, { roomDetail: null });
    await act(async () => showResult());
    expect(screen.getByText('실전 보상 합계').nextElementSibling?.textContent).toBe('+77 P');
    expect(screen.queryByText('공용 성공')).toBeNull();
  });

  it('UIR-MK-23 shows the bet stake and win once each apart from real grants', async () => {
    setupRanking(ranking, publicResult, { betStatus: 200, bet: 'WON' });
    await act(async () => showResult());
    const settlement = screen.getByRole('region', { name: '배수 도전 정산' });
    expect(settlement.contains(screen.getByText('등록 차감 −101 P'))).toBe(true);
    expect(settlement.contains(screen.getByText('당첨 지급 +151 P'))).toBe(true);
    expect(screen.getByText('실전 보상 합계').nextElementSibling?.textContent).toBe('+132 P');
  });

  it('UIR-MK-23 hides bet lines when no bet was placed or bets are off', async () => {
    for (const betStatus of [204, 404]) {
      setupRanking(ranking, publicResult, { betStatus });
      await act(async () => showResult());
      expect(screen.getByText('+132 P')).toBeTruthy();
      expect(screen.queryByText(/등록 차감|당첨 지급/)).toBeNull();
      cleanup();
    }
  });

  it('UIR-MK-23 shows the stake once for placed and lost bets and the win only when won', async () => {
    for (const bet of ['PLACED', 'LOST', 'WON']) {
      setupRanking(ranking, result, { betStatus: 200, bet });
      await act(async () => showResult());
      const settlement = screen.getByRole('region', { name: '배수 도전 정산' });
      expect(settlement.textContent?.match(/101 P/g)).toHaveLength(1);
      expect(screen.getByText('등록 차감 −101 P')).toBeTruthy();
      expect(screen.queryAllByText(/당첨 지급/)).toHaveLength(bet === 'WON' ? 1 : 0);
      cleanup();
    }
  });
});
