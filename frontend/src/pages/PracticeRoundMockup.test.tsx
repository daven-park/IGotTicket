import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import { MemoryRouter } from 'react-router-dom';
import Practice from './Practice';

const { olympic, kspo } = vi.hoisted(() => {
  const seats = (count: number) => Array.from({ length: count }, (_, index) => ({
    id: index + 1, section: 'A구역', row: String(Math.floor(index / 25) + 1), number: index % 25 + 1, grade: 'R',
  }));
  return { olympic: { seats: seats(3000), posters: [] }, kspo: { seats: seats(4000), posters: [] } };
});
vi.mock('../features/practice/usePracticeContent', async (original) => ({
  ...await original<typeof import('../features/practice/usePracticeContent')>(),
  usePracticeContent: () => ({ content: olympic, byVenue: { 'olympic-hall': olympic, 'kspo-dome': kspo }, loading: false, message: '' }),
}));
vi.mock('../api/practice', () => ({ getRanking: async () => ({ items: [] }) }));

afterEach(() => {
  cleanup();
  localStorage.clear();
  vi.useRealTimers();
});

it('UIR-MK-18 tracks ordered stages and previews the next round without advancing the timer', async () => {
  vi.useFakeTimers({ now: new Date('2026-06-08T00:00:00Z'), toFake: ['Date', 'performance', 'setInterval', 'clearInterval'] });
  render(<MemoryRouter initialEntries={['/practice?mode=challenge&seed=42']}><Practice /></MemoryRouter>);
  fireEvent.click(screen.getByRole('button', { name: 'NOL티켓' }));
  await act(async () => fireEvent.click(screen.getByRole('button', { name: '익명으로 시작' })));

  const stages = screen.getByRole('list', { name: '라운드 단계' });
  expect(within(stages).getAllByRole('listitem')).toHaveLength(5);
  expect(within(stages).getByText('회차').closest('[aria-current="step"]')).toBeTruthy();
  expect(within(stages).queryByRole('button')).toBeNull();
  expect(screen.getByTestId('practice-venue').parentElement?.textContent).toBe('챌린지, NOL티켓 흐름, 올림픽홀');
  const target = screen.getByTestId('practice-date-target').textContent!;
  expect(screen.getAllByText(/6월 [0-9]+일/)[0]).toBeTruthy();
  const wrong = target === '1회차' ? '2회차' : '1회차';
  fireEvent.click(screen.getByRole('button', { name: wrong }));
  fireEvent.click(screen.getByRole('button', { name: '다음' }));
  act(() => vi.advanceTimersByTime(1000));
  expect(screen.getByRole('alert').textContent).toContain('회차를 다시 확인해 주세요');
  expect(screen.getByRole('timer').textContent).toBe('19.00초');

  function finishRound() {
    fireEvent.click(screen.getByRole('button', { name: screen.getByTestId('practice-date-target').textContent! }));
    fireEvent.click(screen.getByRole('button', { name: '다음' }));
    expect(within(stages).getByText('보안문자').closest('[aria-current="step"]')).toBeTruthy();
    expect(within(stages).getByText('회차').parentElement?.textContent).toContain('완료');
    fireEvent.change(screen.getByLabelText('보안문자 입력'), { target: { value: screen.getByTestId('practice-captcha').dataset.code } });
    fireEvent.click(screen.getByRole('button', { name: '입력 완료' }));
    fireEvent.change(screen.getByLabelText('퍼즐 조각 위치'), { target: { value: screen.getByTestId('practice-puzzle-gap').dataset.position } });
    fireEvent.click(screen.getByRole('button', { name: '다음' }));
    expect(screen.getByText('R석')).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: /A구역 잔여 [1-9]석/ }));
    fireEvent.click(screen.getByRole('button', { name: '다음' }));
    fireEvent.click(screen.getAllByRole('button', { name: /^예매 가능 좌석/ })[0]);
    fireEvent.click(screen.getByRole('button', { name: '예매하기' }));
  }

  finishRound();
  fireEvent.click(screen.getByRole('button', { name: '다음 라운드' }));
  act(() => vi.advanceTimersByTime(1000));
  finishRound();
  expect(within(stages).getAllByText('완료')).toHaveLength(5);
  expect(screen.getByText('다음 라운드: 4,000석, 제한 시간 16.00초, KSPO DOME')).toBeTruthy();
  expect(screen.getByText('1.00초 / 18.00초')).toBeTruthy();
  act(() => vi.advanceTimersByTime(20_000));
  expect(screen.getByTestId('practice-round').textContent).toContain('라운드 2');
  expect(screen.getByRole('timer').textContent).toBe('17.00초');
  fireEvent.click(screen.getByRole('button', { name: '다음 라운드' }));
  expect(screen.getByTestId('practice-round').textContent).toContain('라운드 3');
  expect(screen.getByRole('timer').textContent).toBe('16.00초');
}, 15_000);
