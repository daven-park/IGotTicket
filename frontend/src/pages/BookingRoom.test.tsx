import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import BookingRoom from './BookingRoom';
import { getConcertById, getSeats } from '../api/concert';
import { createBooking } from '../api/booking';
vi.mock('../api/concert', () => ({ getConcertById: vi.fn(), getSeats: vi.fn() }));
vi.mock('../api/booking', () => ({ createBooking: vi.fn() }));
const concert = { id: 1, title: 'Concert', artist: 'Artist', venue: 'Hall', concertDate: '2026-12-31T19:00:00', totalSeats: 400, availableSeats: 300, price: 100000, status: 'AVAILABLE' as const };
const seat = { id: 101, concertId: 1, section: 'A', row: '1', number: 1, grade: 'S' as const, price: 70000, status: 'AVAILABLE' as const };
function show(token: string | null = 'queue-token') { render(<MemoryRouter initialEntries={[{ pathname: '/booking-room/1', state: { queueToken: token } }]}><Routes><Route path="/booking-room/:concertId" element={<BookingRoom />} /><Route path="/bookings" element={<p>Bookings destination</p>} /><Route path="/" element={<p>Home destination</p>} /></Routes></MemoryRouter>); }
async function seats() {
  const next = await screen.findByRole('button', { name: '좌석 선택 →' });
  expect((next as HTMLButtonElement).disabled).toBe(true);
  fireEvent.click(screen.getByRole('button', { name: /1회차/ })); fireEvent.click(next);
  fireEvent.click(screen.getByRole('button', { name: /A구역/ }));
  return screen.findByTitle('1행 1번 — 70,000원');
}
async function payment() {
  fireEvent.click(await seats());
  fireEvent.click(screen.getByRole('button', { name: '선택 완료 → 주문 확인' }));
  expect(screen.getByText('A구역 1행 1번 (S)')).toBeTruthy();
  const next = screen.getByRole('button', { name: '결제 진행 →' });
  expect((next as HTMLButtonElement).disabled).toBe(true);
  fireEvent.click(screen.getByRole('checkbox')); fireEvent.click(next);
}
beforeEach(() => { vi.mocked(getConcertById).mockResolvedValue(concert); vi.mocked(getSeats).mockResolvedValue([seat, { ...seat, id: 102, number: 2, status: 'SOLD' }, { ...seat, id: 103, row: '2', number: 3 }]); vi.mocked(createBooking).mockResolvedValue({ id: 501 } as never); });
afterEach(cleanup);
describe('UX-03 booking flow', () => {
  it.each(['신용/체크카드', '계좌이체', '카카오페이', '토스페이'])('requires agreements and books with %s', async (method) => {
    show(); await payment();
    const pay = screen.getByRole('button', { name: '70,000원 결제하기' });
    expect((pay as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(screen.getByRole('button', { name: new RegExp(method) }));
    fireEvent.click(screen.getByRole('checkbox')); fireEvent.click(pay);
    await waitFor(() => expect(createBooking).toHaveBeenCalledWith({ concertId: 1, seatId: 101 }, 'queue-token'));
    expect(await screen.findByText(/000501/)).toBeTruthy();
    expect(screen.getByText(/입장용 QR이 아닙니다/)).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: /예매 내역/ }));
    expect(await screen.findByText('Bookings destination')).toBeTruthy();
  });
  it('disables sold seats, supports back and seat fetch recovery', async () => {
    show(); await seats();
    expect((screen.getByTitle('1행 2번 — 70,000원') as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(screen.getByRole('button', { name: /이전/ }));
    expect(screen.getByRole('button', { name: '좌석 선택 →' })).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: /1회차/ })); fireEvent.click(screen.getByRole('button', { name: '좌석 선택 →' }));
    vi.mocked(getSeats).mockRejectedValueOnce(new Error()); fireEvent.click(screen.getByRole('button', { name: /C구역/ }));
    expect(await screen.findByText('좌석 정보를 불러오지 못했습니다.')).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: /D구역/ }));
    await waitFor(() => expect(screen.queryByText('좌석 정보를 불러오지 못했습니다.')).toBeNull());
    expect(getSeats).toHaveBeenLastCalledWith(1);
  });
  it('PRICE-02 shows actual section grade and minimum instead of hardcoded VIP prices', async () => {
    show(); await seats();
    expect(await screen.findByRole('button', { name: 'A구역 S 70,000원~' })).toBeTruthy();
    expect(screen.queryByRole('button', { name: /A구역 VIP/ })).toBeNull();
    expect(screen.getByRole('button', { name: 'C구역 — 좌석 없음' })).toBeTruthy();
    expect(screen.queryByText('100,000원~')).toBeNull();
  });
});

describe('UIR-04 list navigation', () => {
  it('keeps failed bookings on payment and allows retry without a queue token', async () => {
    vi.mocked(createBooking).mockRejectedValueOnce(new Error()); show(null); await payment();
    fireEvent.click(screen.getByRole('button', { name: /계좌이체/ })); fireEvent.click(screen.getByRole('checkbox'));
    fireEvent.click(screen.getByRole('button', { name: '70,000원 결제하기' }));
    expect(await screen.findByText(/예매 요청에 실패했습니다/)).toBeTruthy();
    expect(createBooking).toHaveBeenCalledWith({ concertId: 1, seatId: 101 }, undefined);
    fireEvent.click(screen.getByRole('button', { name: '70,000원 결제하기' }));
    expect(await screen.findByText(/000501/)).toBeTruthy();
    const bookings = screen.getByRole('button', { name: '예매 내역 보기' });
    expect(screen.queryByRole('button', { name: '콘서트 목록으로' })).toBeNull();
    fireEvent.click(bookings);
    expect(await screen.findByText('Bookings destination')).toBeTruthy();
  });
  it('shows concert fetch failure', async () => {
    vi.mocked(getConcertById).mockRejectedValue(new Error()); show();
    fireEvent.click(await screen.findByRole('button', { name: '예매내역으로' }));
    expect(await screen.findByText('Bookings destination')).toBeTruthy();
  });
});
