import { cleanup, render, screen, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, expect, it, vi } from 'vitest';
import { apiClient } from '../../api/axios';
import Practice from '../../pages/Practice';
import { usePracticeGame } from './usePracticeGame';

vi.mock('../../api/axios', () => ({ apiClient: { get: vi.fn() } }));
vi.mock('./usePracticeContent', async (original) => ({
  ...await original<typeof import('./usePracticeContent')>(),
  usePracticeContent: () => ({ content: { seats: null, posters: [] }, byVenue: {}, loading: false }),
}));
vi.mock('./usePracticeGame', async (original) => ({
  ...await original<typeof import('./usePracticeGame')>(), usePracticeGame: vi.fn(),
}));

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

it('UIR-MK-24 requests the KST week and labels it THIS WEEK on the seat game start and game over screens', async () => {
  const actual = await vi.importActual<typeof import('./usePracticeGame')>('./usePracticeGame');
  const phase: { value: 'READY' | 'GAME_OVER' } = { value: 'READY' };
  vi.mocked(usePracticeGame).mockImplementation((seed) => {
    const controller = actual.usePracticeGame(seed);
    return { ...controller, game: { ...controller.game, phase: phase.value } };
  });
  Object.defineProperties(HTMLDialogElement.prototype, {
    showModal: { configurable: true, value(this: HTMLDialogElement) { this.open = true; } },
    close: { configurable: true, value(this: HTMLDialogElement) { this.open = false; } },
  });
  vi.mocked(apiClient.get).mockResolvedValue({
    data: { data: {
      period: 'WEEK_KST',
      items: [{ rank: 1, nickname: '주간 연습자', reachedRound: 5, totalMs: 1000 }],
    } },
  });

  const page = () => <MemoryRouter initialEntries={['/practice?seed=42']}><Practice /></MemoryRouter>;
  const view = render(page());
  const start = within(screen.getByRole('region', { name: '공개 랭킹' }));
  expect(await start.findByText('주간 연습자')).toBeTruthy();
  expect(apiClient.get).toHaveBeenCalledWith('/api/practice/ranking', {
    params: { mode: 'practice', siteId: 'basic', venueId: 'kspo-dome', period: 'WEEK_KST' },
  });
  expect(start.getByText('THIS WEEK')).toBeTruthy();

  phase.value = 'GAME_OVER';
  view.rerender(page());
  const end = within(within(screen.getByRole('dialog')).getByRole('region', { name: '공개 랭킹' }));
  expect(end.getByText('THIS WEEK')).toBeTruthy();
  expect(end.getByText('주간 연습자')).toBeTruthy();
  expect(vi.mocked(apiClient.get).mock.calls.filter(([url]) => url === '/api/practice/ranking')).toHaveLength(1);
});
