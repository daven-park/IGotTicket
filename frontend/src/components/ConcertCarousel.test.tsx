import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import { getExternalConcerts } from '../api/externalConcert';
import type { ExternalConcert } from '../types/externalConcert';
import ConcertCarousel from './ConcertCarousel';

vi.mock('../api/externalConcert', () => ({ getExternalConcerts: vi.fn() }));

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.resetAllMocks();
});

it('UIR-MK-15 shows concert lead days and dates with safe links and carousel controls', async () => {
  vi.useFakeTimers();
  vi.setSystemTime(new Date('2026-12-31T15:00:00Z'));

  const today: ExternalConcert = {
    id: 1, externalId: 'today', source: 'YES24', title: '당일 시작 공연', venue: '테스트 공연장',
    startDate: '2027-01-01', endDate: '2027-01-03', posterUrl: null,
    detailUrl: 'https://example.test/tickets', lastSeenAt: '2026-12-20T09:00:00',
  };
  const tomorrow: ExternalConcert = {
    ...today, id: 2, externalId: 'tomorrow', source: 'MELON_TICKET', title: '다음 날 시작 공연',
    startDate: '2027-01-02', endDate: '2027-01-02', detailUrl: 'javascript:alert(1)',
  };
  const later: ExternalConcert = {
    ...today, id: 3, externalId: 'later', title: '닷새 뒤 시작 공연',
    startDate: '2027-01-06', endDate: '2027-01-06', detailUrl: 'https://',
  };
  const api = vi.mocked(getExternalConcerts);
  api.mockResolvedValueOnce({
    content: [today, tomorrow, later], page: 0, size: 10, totalElements: 3, totalPages: 1,
  }).mockResolvedValueOnce({ content: [], page: 0, size: 10, totalElements: 0, totalPages: 0 });
  const view = render(<ConcertCarousel />);
  await act(async () => {});

  expect(api).toHaveBeenCalledWith({ page: 0, size: 10, startFrom: '2027-01-01', startTo: '2027-01-06' });
  const carousel = within(screen.getByRole('region', { name: '추천 콘서트' }));
  expect(carousel.getByText('D-0, 오늘 공연')).toBeTruthy();
  expect(carousel.getByText('테스트 공연장')).toBeTruthy();
  expect(carousel.getByText('2027.01.01').getAttribute('datetime')).toBe(today.startDate);
  expect(carousel.getByText('2027.01.03').getAttribute('datetime')).toBe(today.endDate);
  const booking = carousel.getByRole('link', { name: '예매처에서 보기' });
  expect(booking.getAttribute('href')).toBe(today.detailUrl);
  expect(booking.getAttribute('target')).toBe('_blank');
  expect(booking.getAttribute('rel')).toBe('noopener noreferrer');
  expect(carousel.getByText('1 / 3')).toBeTruthy();
  act(() => booking.focus());
  act(() => vi.advanceTimersByTime(5000));
  expect(document.activeElement).toBe(booking);
  expect(carousel.getByText('1 / 3')).toBeTruthy();
  fireEvent.click(carousel.getByRole('button', { name: '자동 넘김 재생' }));

  act(() => vi.advanceTimersByTime(5000));
  expect(carousel.getByText('D-1, 내일 공연')).toBeTruthy();
  expect(carousel.getByText('2027.01.02').getAttribute('datetime')).toBe(tomorrow.startDate);
  expect(carousel.queryByRole('link')).toBeNull();
  fireEvent.click(carousel.getByRole('button', { name: '자동 넘김 일시정지' }));
  act(() => vi.advanceTimersByTime(5000));
  expect(carousel.getByText('2 / 3')).toBeTruthy();
  fireEvent.click(carousel.getByRole('button', { name: '다음 추천' }));
  expect(carousel.getByText('D-5')).toBeTruthy();
  expect(carousel.queryByRole('link')).toBeNull();
  fireEvent.click(carousel.getByRole('button', { name: '이전 추천' }));
  expect(carousel.getByText('2 / 3')).toBeTruthy();
  vi.setSystemTime(new Date('2027-01-01T15:00:00Z'));
  const firstDot = carousel.getByRole('button', { name: '1번째 추천' });
  fireEvent.click(firstDot);
  expect(firstDot.getAttribute('aria-current')).toBe('true');
  expect(carousel.getByText('D+1')).toBeTruthy();
  fireEvent.click(carousel.getByRole('button', { name: '자동 넘김 재생' }));
  act(() => vi.advanceTimersByTime(5000));
  expect(carousel.getByText('2 / 3')).toBeTruthy();

  view.unmount();
  expect(vi.getTimerCount()).toBe(0);
  render(<ConcertCarousel />);
  await act(async () => {});
  expect(screen.queryByRole('region', { name: '추천 콘서트' })).toBeNull();
});
