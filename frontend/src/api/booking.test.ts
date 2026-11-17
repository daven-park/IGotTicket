import { beforeEach, describe, expect, test, vi } from 'vitest';

vi.mock('./axios', () => ({
  apiClient: { post: vi.fn(), get: vi.fn(), delete: vi.fn() },
}));

import { apiClient } from './axios';
import { cancelBooking, createBooking, getMyBookings } from './booking';

const post = vi.mocked(apiClient.post);
const get = vi.mocked(apiClient.get);
const del = vi.mocked(apiClient.delete);

const CONCERT = {
  id: 1, title: '테스트 공연', artist: '아티스트', venue: '공연장',
  concertDate: '2026-12-01T19:00:00Z', totalSeats: 100, availableSeats: 50,
  price: 50000, status: 'AVAILABLE' as const,
};
const SEAT = {
  id: 10, section: 'A', row: 'R1', number: 1,
  grade: 'VIP' as const, price: 150000, status: 'AVAILABLE' as const,
};
const BOOKING = {
  id: 1, concert: CONCERT, seat: SEAT, userId: 1,
  status: 'CONFIRMED' as const, bookedAt: '2026-11-17T00:00:00Z', totalPrice: 150000,
};

beforeEach(() => {
  post.mockReset();
  get.mockReset();
  del.mockReset();
});

describe('FE-BOOKING-01 createBooking', () => {
  test('sends request without X-Queue-Token when queueToken is omitted', async () => {
    post.mockResolvedValueOnce({ data: { data: BOOKING } });
    const result = await createBooking({ concertId: 1, seatId: 10 });
    expect(result).toEqual(BOOKING);
    expect(post).toHaveBeenCalledWith('/api/bookings', { concertId: 1, seatId: 10 }, { headers: {} });
  });

  test('sends X-Queue-Token header when queueToken is provided', async () => {
    post.mockResolvedValueOnce({ data: { data: BOOKING } });
    await createBooking({ concertId: 1, seatId: 10 }, 'queue-token-abc');
    expect(post).toHaveBeenCalledWith(
      '/api/bookings',
      { concertId: 1, seatId: 10 },
      { headers: { 'X-Queue-Token': 'queue-token-abc' } },
    );
  });
});

describe('FE-BOOKING-02 getMyBookings', () => {
  test('returns bookings list', async () => {
    get.mockResolvedValueOnce({ data: { data: [BOOKING] } });
    const result = await getMyBookings();
    expect(result).toEqual([BOOKING]);
    expect(get).toHaveBeenCalledWith('/api/bookings/me');
  });
});

describe('FE-BOOKING-03 cancelBooking', () => {
  test('calls DELETE with booking id', async () => {
    del.mockResolvedValueOnce({});
    await cancelBooking(1);
    expect(del).toHaveBeenCalledWith('/api/bookings/1');
  });
});
