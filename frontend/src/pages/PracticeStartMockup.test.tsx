import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import { MemoryRouter } from 'react-router-dom';
import Practice from './Practice';
import { apiClient } from '../api/axios';
import { BEST_RECORD_KEY } from '../features/practice/engine';
import { useAuthStore } from '../store/authStore';

vi.mock('../api/axios', () => ({ apiClient: { get: vi.fn(), post: vi.fn() } }));
vi.mock('../api/concert', () => ({ getConcerts: async () => ({ content: [], totalPages: 0 }) }));

afterEach(() => {
  cleanup();
  localStorage.clear();
  useAuthStore.getState().clearAuth();
  vi.resetAllMocks();
});

it('UIR-MK-17 opens the chosen mode and updates flow best ranking and level panels', async () => {
  localStorage.setItem(BEST_RECORD_KEY, JSON.stringify({ 'challenge:basic': { round: 2, totalMs: 3210 } }));
  vi.mocked(apiClient.get).mockImplementation(async (url, config) => {
    if (url === '/api/practice/records/me') {
      return { data: { data: {
        'challenge:nol:all': { round: 5, totalMs: 7230 },
        'practice:nol:gocheok-skydome': { round: 3, totalMs: 4560 },
      } } };
    }
    if (url !== '/api/practice/ranking') throw new Error(`Unexpected request: ${url}`);
    const { mode, siteId, venueId, period } = config?.params;
    return { data: { data: { mode, siteId, venueId, period, items: [
      { rank: 1, nickname: siteId === 'nol' ? 'NOL 연습자' : '기본 연습자', reachedRound: 4, totalMs: 7120 },
    ] } } };
  });
  render(<MemoryRouter initialEntries={['/practice?mode=challenge']}><Practice /></MemoryRouter>);

  expect(screen.getByRole('button', { name: '챌린지 모드' }).getAttribute('aria-pressed')).toBe('true');
  expect(screen.getByText('2라운드마다', { exact: false })).toBeTruthy();
  const best = screen.getByRole('region', { name: '내 최고 기록' });
  expect(within(best).getByText('3.21초')).toBeTruthy();
  const ranking = screen.getByRole('region', { name: '공개 랭킹' });
  expect(await within(ranking).findByText('기본 연습자')).toBeTruthy();

  fireEvent.click(screen.getByRole('button', { name: 'NOL티켓' }));
  expect(within(screen.getByRole('list', { name: '예매 흐름 단계' })).getAllByRole('listitem')
    .map((item) => item.textContent)).toEqual(['1회차', '2보안문자', '3포스터 퍼즐', '4구역', '5좌석']);
  expect(within(best).getByText('등록된 내 기록이 없습니다.')).toBeTruthy();
  expect(await within(ranking).findByText('NOL 연습자')).toBeTruthy();
  expect(apiClient.get).toHaveBeenLastCalledWith('/api/practice/ranking', {
    params: { mode: 'challenge', siteId: 'nol', venueId: undefined, period: 'WEEK_KST' },
  });

  useAuthStore.setState({ accessToken: 'test-session', user: {
    id: 7, name: '연습자', email: 'practice@example.test', role: 'USER', createdAt: '',
  } });
  expect(await within(best).findByText('7.23초')).toBeTruthy();

  fireEvent.click(screen.getByRole('button', { name: '연습 모드' }));
  fireEvent.click(screen.getByRole('button', { name: '고척스카이돔' }));
  expect(screen.getByText('약 17,000석')).toBeTruthy();
  expect(within(best).getByText('4.56초')).toBeTruthy();
  expect(apiClient.get).toHaveBeenLastCalledWith('/api/practice/ranking', {
    params: { mode: 'practice', siteId: 'nol', venueId: 'gocheok-skydome', period: 'WEEK_KST' },
  });
  const levels = screen.getByRole('table', { name: '기본 연습 레벨' });
  expect(within(levels).getByRole('row', { name: 'R1 3,000석 20.00초' })).toBeTruthy();
  expect(within(levels).getByRole('row', { name: 'R7+ 6,000석 8.00초' })).toBeTruthy();
});
