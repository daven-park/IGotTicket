import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import ConcertDetail from './ConcertDetail';
import { getConcertById } from '../api/concert';
import { useAuthStore } from '../store/authStore';
vi.mock('../api/concert', () => ({ getConcertById: vi.fn(), deleteConcert: vi.fn() }));
const concert = { id: 1, title: 'Test concert', artist: 'Artist', venue: 'Hall', concertDate: '2026-12-31T19:00:00', totalSeats: 400, availableSeats: 300, price: 100000, status: 'AVAILABLE' as const };
function Destination() { const location = useLocation(); return <div>{location.pathname}:{location.state?.queueToken}</div>; }
function show() { return render(<MemoryRouter initialEntries={['/concerts/1']}><Routes><Route path="/concerts/:id" element={<ConcertDetail />} /><Route path="*" element={<Destination />} /></Routes></MemoryRouter>); }
beforeEach(() => { vi.mocked(getConcertById).mockResolvedValue(concert); useAuthStore.setState({ user: { id: 1, name: 'Tester', email: 'test@example.com', role: 'USER' }, isAdmin: false }); });
afterEach(cleanup);
describe('UX-01 admission messages', () => {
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
