import { act, cleanup, renderHook, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { getConcerts, getSeats } from '../../api/concert';
import type { Concert, Seat } from '../../types/concert';
import { CHALLENGE_VENUE_ORDER, VENUES } from './engine';
import { usePracticeContent } from './usePracticeContent';

vi.mock('../../api/concert', () => ({ getConcerts: vi.fn(), getSeats: vi.fn() }));
const concert: Concert = { id: 1, title: '연습 공연', artist: '가수', venue: 'KSPO DOME', concertDate: '2026-11-24', totalSeats: 4, availableSeats: 0, price: 100, status: 'AVAILABLE', imageUrl: '/poster.png' };
const seat: Seat = { id: 1, concertId: 1, section: 'A', row: '1', number: 1, grade: 'VIP', price: 100, status: 'SOLD' };
function page(content: Concert[], totalPages = 1) {
  return { content, totalPages, totalElements: content.length, size: 100, page: 0 };
}
beforeEach(() => { vi.resetAllMocks(); vi.mocked(getConcerts).mockResolvedValue(page([concert])); vi.mocked(getSeats).mockResolvedValue([seat]); });
afterEach(cleanup);

describe('PRAC-10·11 read 콘텐츠', () => {
  it('콘텐츠_전체페이지_판매상태와가격없이정렬', async () => {
    // Given
    vi.mocked(getConcerts).mockResolvedValueOnce(page([{ ...concert, status: 'ENDED' }, { ...concert, id: 2, imageUrl: ' ' }], 2))
      .mockResolvedValueOnce(page([{ ...concert, id: 3 }]));
    vi.mocked(getSeats).mockResolvedValue([
      { ...seat, id: 4, section: 'B' }, { ...seat, id: 3, row: '10' }, { ...seat, id: 2, row: '2', number: 2 }, { ...seat, id: 1, row: '2' },
    ]);
    // When
    const { result } = renderHook(() => usePracticeContent('kspo-dome'));
    expect(result.current.loading).toBe(true);
    await waitFor(() => expect(result.current.loading).toBe(false));
    // Then
    expect(getConcerts).toHaveBeenNthCalledWith(2, undefined, 1, 100);
    expect(getSeats).toHaveBeenCalledWith(2);
    expect(result.current.content.posters).toEqual([{ imageUrl: '/poster.png', title: concert.title }]);
    expect(result.current.content.seats?.map((entry) => entry.id)).toEqual([1, 2, 3, 4]);
    expect(result.current.content.seats?.[0]).toEqual({ id: 1, section: 'A', row: '2', number: 1, grade: 'VIP' });
    expect(result.current.message).toBe('');
  });

  it('대표공연_종료공연만존재_최근공연선택', async () => {
    // Given
    vi.mocked(getConcerts).mockResolvedValue(page([
      { ...concert, status: 'ENDED', concertDate: '2020-01-01' },
      { ...concert, id: 2, status: 'ENDED', concertDate: '2025-01-01' },
    ]));
    // When
    const { result } = renderHook(() => usePracticeContent('kspo-dome'));
    await waitFor(() => expect(result.current.loading).toBe(false));
    // Then
    expect(getSeats).toHaveBeenCalledWith(2);
    expect(result.current.content.posters).toEqual([]);
  });

  it.each(['목록실패', '좌석실패', '빈좌석', '공연없음'] as const)('콘텐츠_%s_기본구조와안내', async (scenario) => {
    // Given
    if (scenario === '목록실패') vi.mocked(getConcerts).mockRejectedValue(new Error());
    if (scenario === '좌석실패') vi.mocked(getSeats).mockRejectedValue(new Error());
    if (scenario === '빈좌석') vi.mocked(getSeats).mockResolvedValue([]);
    if (scenario === '공연없음') vi.mocked(getConcerts).mockResolvedValue(page([]));
    // When
    const { result } = renderHook(() => usePracticeContent('kspo-dome'));
    await waitFor(() => expect(result.current.loading).toBe(false));
    // Then
    expect(result.current.content.seats).toBeNull();
    expect(Boolean(result.current.message)).toBe(scenario !== '공연없음');
    if (scenario === '목록실패' || scenario === '공연없음') expect(getSeats).not.toHaveBeenCalled();
  });

  it('챌린지_세공연장_모두미리준비', async () => {
    // Given
    vi.mocked(getConcerts).mockResolvedValue(page(VENUES.map((venue, index) => ({ ...concert, id: index + 1, venue: venue.name }))));
    // When
    const { result } = renderHook(() => usePracticeContent('olympic-hall', true));
    await waitFor(() => expect(result.current.loading).toBe(false));
    // Then
    expect(Object.keys(result.current.byVenue)).toEqual(CHALLENGE_VENUE_ORDER);
    expect(getSeats).toHaveBeenCalledTimes(3);
  });

  it('콘텐츠_조건변경과언마운트_오래된응답무시', async () => {
    // Given
    let finish!: (value: ReturnType<typeof page>) => void;
    vi.mocked(getConcerts).mockImplementationOnce(() => new Promise((resolve) => { finish = resolve; }));
    const { result, rerender, unmount } = renderHook(({ venue }) => usePracticeContent(venue), { initialProps: { venue: 'kspo-dome' as 'kspo-dome' | 'olympic-hall' } });
    // When
    rerender({ venue: 'olympic-hall' });
    await waitFor(() => expect(result.current.loading).toBe(false));
    await act(async () => finish(page([concert])));
    // Then
    expect(result.current.venueId).toBe('olympic-hall');
    expect(result.current.content.seats).toBeNull();
    unmount();
  });
});
