import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import { MemoryRouter } from 'react-router-dom';
import Practice from './Practice';
import { apiClient } from '../api/axios';
import { useAuthStore } from '../store/authStore';

const { source } = vi.hoisted(() => ({
  source: { posters: [], seats: [
    { id: 71, section: 'A구역', row: '1', number: 3, grade: 'R' },
    { id: 72, section: 'A구역', row: '1', number: 4, grade: 'R' },
  ] },
}));
vi.mock('../features/practice/usePracticeContent', async (original) => ({
  ...await original<typeof import('../features/practice/usePracticeContent')>(),
  usePracticeContent: () => ({ content: source, byVenue: { 'olympic-hall': source }, loading: false, message: '' }),
}));
vi.mock('../api/axios', () => ({ apiClient: { get: vi.fn(), post: vi.fn() } }));

afterEach(() => {
  cleanup();
  localStorage.clear();
  useAuthStore.getState().clearAuth();
  vi.useRealTimers();
  vi.resetAllMocks();
});

it('UIR-MK-20 shows the failed step and completed round details without changing the submitted result', async () => {
  vi.useFakeTimers({ now: new Date('2026-06-08T00:00:00Z'), toFake: ['Date', 'performance', 'setInterval', 'clearInterval'] });
  const dialogPrototype = HTMLDialogElement.prototype;
  Object.defineProperties(dialogPrototype, {
    showModal: { configurable: true, value(this: HTMLDialogElement) { this.open = true; } },
    close: { configurable: true, value(this: HTMLDialogElement) { this.open = false; } },
  });
  useAuthStore.setState({ accessToken: 'test-session', user: {
    id: 17, name: '연습자', email: 'practice@example.test', role: 'USER', createdAt: '',
  } });
  vi.mocked(apiClient.get).mockImplementation(async (url) => {
    if (url === '/api/points/me') return { data: { data: {
      balance: 74, today: { challengeGranted: 14, challengeCap: 300, personalPaidRounds: 0, personalCap: 5 },
    } } };
    return { data: { data: url === '/api/practice/ranking' ? { items: [
      { rank: 1, nickname: '좌석 연습자', reachedRound: 4, totalMs: 5500 },
    ] } : {} } };
  });
  vi.mocked(apiClient.post).mockResolvedValue({ data: { data: { id: 6, bestUpdated: true, pointsGranted: 10 } } });
  render(<MemoryRouter initialEntries={['/practice?mode=challenge&seed=42']}><Practice /></MemoryRouter>);
  await act(async () => fireEvent.click(screen.getByRole('button', { name: '익명으로 시작' })));

  act(() => vi.advanceTimersByTime(600));
  fireEvent.change(screen.getByLabelText('보안문자 입력'), { target: { value: screen.getByTestId('practice-captcha').dataset.code } });
  fireEvent.click(screen.getByRole('button', { name: '입력 완료' }));
  act(() => vi.advanceTimersByTime(600));
  fireEvent.change(screen.getByLabelText('퍼즐 조각 위치'), { target: { value: screen.getByTestId('practice-puzzle-gap').dataset.position } });
  fireEvent.click(screen.getByRole('button', { name: '다음' }));
  act(() => vi.advanceTimersByTime(600));
  fireEvent.click(screen.getAllByRole('button', { name: /^예매 가능 좌석/ })[0]);
  fireEvent.click(screen.getByRole('button', { name: '예매하기' }));
  fireEvent.click(screen.getByRole('button', { name: '다음 라운드' }));

  fireEvent.change(screen.getByLabelText('보안문자 입력'), { target: { value: screen.getByTestId('practice-captcha').dataset.code } });
  fireEvent.click(screen.getByRole('button', { name: '입력 완료' }));
  act(() => vi.advanceTimersByTime(18_100));

  const dialog = within(screen.getByRole('dialog', { name: '게임 종료' }));
  expect(dialog.getByText('2라운드 포스터 퍼즐 단계')).toBeTruthy();
  expect(dialog.getByText('챌린지, 기본 연습 흐름')).toBeTruthy();
  expect(dialog.getByText('NEW BEST')).toBeTruthy();
  expect(dialog.getByText('도달 라운드', { selector: 'p' }).textContent).toBe('도달 라운드 1');
  expect(dialog.getByText('누적 시간').textContent).toBe('누적 시간 1.80초');
  const rounds = within(dialog.getByRole('table', { name: '라운드별 기록' }));
  expect(rounds.getByRole('row', { name: '1라운드 올림픽홀, 3,000석 1.80초' })).toBeTruthy();
  expect(rounds.getByRole('row', { name: '2라운드 제한 시간 초과 실패 라운드 소요 18.10초' })).toBeTruthy();
  expect(dialog.getByText('좌석 연습자')).toBeTruthy();
  expect(dialog.getByRole('link', { name: '실전 모의 티켓팅' }).getAttribute('href')).toBe('/real');
  expect(dialog.getByRole('button', { name: '공연장 바꾸기' })).toBeTruthy();
  expect(apiClient.post).not.toHaveBeenCalled();
  await act(async () => fireEvent.click(dialog.getByRole('button', { name: '랭킹 등록' })));
  expect(apiClient.post).toHaveBeenCalledExactlyOnceWith('/api/practice/results', {
    mode: 'challenge', siteId: 'basic', venueId: null, reachedRound: 1, totalMs: 1800, submissionId: expect.any(String),
  });
  expect(dialog.getByText('획득 포인트 10P')).toBeTruthy();
  expect(dialog.getByText('오늘 챌린지 14P / 300P')).toBeTruthy();
  expect((dialog.getByRole('button', { name: '등록 완료' }) as HTMLButtonElement).disabled).toBe(true);
  fireEvent.click(dialog.getByRole('button', { name: '다시 하기' }));
  expect(screen.getByTestId('practice-round').textContent).toContain('3,000석');
  expect(screen.getByTestId('practice-round').textContent).toContain('라운드 1');
  expect(screen.queryByRole('dialog')).toBeNull();
}, 15_000);
