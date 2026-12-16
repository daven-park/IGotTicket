import { act, cleanup, render, screen, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, expect, it, vi } from 'vitest';
import { apiClient } from '../../api/axios';
import Practice from '../../pages/Practice';
import { useAuthStore } from '../../store/authStore';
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
  useAuthStore.getState().clearAuth();
});

it('UIR-MK-21 shares the personal rank across the start and game-over boards', async () => {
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
  const top = { rank: 1, nickname: '같은 닉네임', reachedRound: 5, totalMs: 1000 };
  const me = { ...top, rank: 17 };
  vi.mocked(apiClient.get).mockImplementation(async (url) => ({
    data: { data: url === '/api/practice/ranking' ? { items: [top], me } : {} },
  }));
  useAuthStore.setState({
    accessToken: 'test-session',
    user: { id: 42, email: 'member@example.test', name: '같은 닉네임', role: 'USER', createdAt: '' },
  });
  const page = () => <MemoryRouter initialEntries={['/practice?seed=42']}><Practice /></MemoryRouter>;
  const view = render(page());
  const board = within(await screen.findByRole('table', { name: '랭킹' }));
  expect(board.getByRole('row', { name: /17 .*\(나\)/ })).toBeTruthy();
  expect(board.getAllByText('(나)')).toHaveLength(1);
  expect(board.getAllByRole('row')).toHaveLength(3);

  phase.value = 'GAME_OVER';
  view.rerender(page());
  const endBoard = within(within(screen.getByRole('dialog')).getByRole('table', { name: '랭킹' }));
  expect(endBoard.getByRole('row', { name: /17 .*\(나\)/ })).toBeTruthy();
  expect(endBoard.getAllByText('(나)')).toHaveLength(1);
  expect(vi.mocked(apiClient.get).mock.calls.filter(([url]) => url === '/api/practice/ranking')).toHaveLength(1);

  await act(async () => useAuthStore.getState().clearAuth());
  const guestBoard = within(within(screen.getByRole('dialog')).getByRole('table', { name: '랭킹' }));
  expect(guestBoard.queryByText('(나)')).toBeNull();
});
