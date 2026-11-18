import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import ConcertDetail from './ConcertDetail';
import { getConcertById, deleteConcert, getSeats } from '../api/concert';
import { within } from '@testing-library/react';
import { useAuthStore } from '../store/authStore';
vi.mock('../api/concert', () => ({ getConcertById: vi.fn(), deleteConcert: vi.fn(), getSeats: vi.fn() }));
const concert = { id: 1, title: 'Test concert', artist: 'Artist', venue: 'Hall', concertDate: '2026-12-31T19:00:00', totalSeats: 400, availableSeats: 300, price: 100000, status: 'AVAILABLE' as const };
function Destination() { const location = useLocation(); return <div>{location.pathname}:{location.state?.queueToken}</div>; }
function show() { return render(<MemoryRouter initialEntries={['/concerts/1']}><Routes><Route path="/concerts/:id" element={<ConcertDetail />} /><Route path="*" element={<Destination />} /></Routes></MemoryRouter>); }
const vip = { id: 1, concertId: 1, section: 'A', row: '1', number: 1, grade: 'VIP' as const, price: 50000, status: 'AVAILABLE' as const };
beforeEach(() => { vi.mocked(getConcertById).mockResolvedValue(concert); vi.mocked(getSeats).mockResolvedValue([vip, { ...vip, id: 2, price: 70000 }, { ...vip, id: 3, section: 'B', grade: 'R', price: 30000 }]); useAuthStore.setState({ user: { id: 1, name: 'Tester', email: 'test@example.com', createdAt: '', role: 'USER' }, isAdmin: false }); });
afterEach(cleanup);
describe('UX-01 admission messages', () => {
  it('PRICE-01 shows actual grade minima and seat minimum instead of price multipliers', async () => {
    show();
    const label = await screen.findByText('50,000원~');
    expect(within(label.parentElement!).getByText('VIP')).toBeTruthy();
    expect(screen.getAllByText('30,000원~')).toHaveLength(2);
    expect(screen.getAllByText('좌석 없음')).toHaveLength(2);
    expect(screen.getByText('좌석 최저가')).toBeTruthy();
    expect(screen.queryByText('VIP 기준')).toBeNull();
    expect(screen.queryByText('80,000원')).toBeNull();
  });
  it('PRICE-03 keeps concert readable when seat price lookup fails', async () => {
    vi.mocked(getSeats).mockRejectedValue(new Error());
    show(); await screen.findByRole('heading', { name: concert.title });
    expect(await screen.findAllByText('가격 조회 실패')).toHaveLength(5);
    expect(screen.getByRole('button', { name: '예매하기' })).toBeTruthy();
    expect(screen.queryByText('100,000원')).toBeNull();
  });
  it.each([{ status: 'SOLD_OUT', availableSeats: 0 }, { status: 'AVAILABLE', availableSeats: 10 }])('renders inventory state $status/$availableSeats', async (inventory) => {
    vi.mocked(getConcertById).mockResolvedValue({ ...concert, ...inventory } as typeof concert);
    show(); await screen.findByRole('heading', { name: concert.title });
    if (inventory.availableSeats === 0) expect((screen.getByRole('button', { name: '매진' }) as HTMLButtonElement).disabled).toBe(true);
    else expect(screen.getByRole('button', { name: '예매하기' })).toBeTruthy();
  });
  it('administrator can cancel deletion, recover from failure and delete', async () => {
    useAuthStore.setState({ isAdmin: true });
    vi.spyOn(window, 'confirm').mockReturnValue(false); vi.spyOn(window, 'alert').mockImplementation(() => {});
    show(); const button = await screen.findByRole('button', { name: '삭제' });
    fireEvent.click(button); expect(deleteConcert).not.toHaveBeenCalled();
    vi.mocked(window.confirm).mockReturnValue(true); vi.mocked(deleteConcert).mockRejectedValueOnce(new Error()); fireEvent.click(button);
    await waitFor(() => expect(window.alert).toHaveBeenCalled());
    vi.mocked(deleteConcert).mockResolvedValue(undefined); fireEvent.click(button); expect(await screen.findByText('/:')).toBeTruthy();
  });
  it('accepts only the opened popup and matching concert', async () => {
    const popup = {} as Window;
    vi.spyOn(window, 'open').mockReturnValue(popup);
    show(); fireEvent.click(await screen.findByRole('button', { name: '예매하기' }));
    for (const data of [
      { origin: 'https://other.example', source: popup, concertId: 1 },
      { origin: window.location.origin, source: window, concertId: 1 },
      { origin: window.location.origin, source: popup, concertId: 2 },
    ]) {
      fireEvent(window, new MessageEvent('message', { origin: data.origin, source: data.source, data: { type: 'QUEUE_ADMITTED', concertId: data.concertId, token: 'wrong' } }));
      expect(screen.queryByText('/booking-room/1:wrong')).toBeNull();
    }
    fireEvent(window, new MessageEvent('message', { origin: window.location.origin, source: popup, data: { type: 'QUEUE_ADMITTED', concertId: 1, token: 'admitted' } }));
    expect(await screen.findByText('/booking-room/1:admitted')).toBeTruthy();
  });
  it('reports popup blocking', async () => {
    vi.spyOn(window, 'open').mockReturnValue(null);
    show(); fireEvent.click(await screen.findByRole('button', { name: '예매하기' }));
    expect(await screen.findByRole('alert')).toBeTruthy();
  });
  it('requires login and renders fetch failure', async () => {
    useAuthStore.setState({ user: null }); show();
    fireEvent.click(await screen.findByRole('button', { name: '예매하기' }));
    expect(await screen.findByText('/login:')).toBeTruthy(); cleanup();
    vi.mocked(getConcertById).mockRejectedValue(new Error()); show();
    await waitFor(() => expect(screen.getByText('콘서트를 찾을 수 없습니다')).toBeTruthy());
  });
});
