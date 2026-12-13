import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes, useLocation, useNavigate } from 'react-router-dom';
import ConcertDetail from './ConcertDetail';
import { checkAvailability, getConcertById, deleteConcert, getSeats } from '../api/concert';
import { within } from '@testing-library/react';
import { useAuthStore } from '../store/authStore';
vi.mock('../api/concert', () => ({ checkAvailability: vi.fn(), getConcertById: vi.fn(), deleteConcert: vi.fn(), getSeats: vi.fn() }));
const concert = { id: 1, title: 'Test concert', artist: 'Artist', venue: 'Hall', concertDate: '2026-12-31T19:00:00', totalSeats: 400, availableSeats: 300, price: 100000, status: 'AVAILABLE' as const };
function Destination() { const location = useLocation(); return <div>{location.pathname}:{location.state?.queueToken}<span>{location.state?.queueRequiredFor}</span></div>; }
function show() { return render(<MemoryRouter initialEntries={['/concerts/1']}><Routes><Route path="/concerts/:id" element={<ConcertDetail />} /><Route path="*" element={<Destination />} /></Routes></MemoryRouter>); }
function ChangeConcert() { const navigate = useNavigate(); return <button onClick={() => navigate('/concerts/2')}>다른 공연</button>; }
const vip = { id: 1, concertId: 1, section: 'A', row: '1', number: 1, grade: 'VIP' as const, price: 50000, status: 'AVAILABLE' as const };
beforeEach(() => { vi.mocked(getConcertById).mockResolvedValue(concert); vi.mocked(getSeats).mockResolvedValue([vip, { ...vip, id: 2, price: 70000 }, { ...vip, id: 3, section: 'B', grade: 'R', price: 30000 }]); useAuthStore.setState({ user: { id: 1, name: 'Tester', email: 'test@example.com', createdAt: '', role: 'USER' }, isAdmin: false }); });
afterEach(() => { cleanup(); vi.useRealTimers(); });
describe('UX-05 일반 입장과 로그인 / UX-06 지연·시간 초과·실패·연타', () => {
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
  it('UX-05 navigates in the same tab without accepting legacy popup messages', async () => {
    const open = vi.spyOn(window, 'open').mockReturnValue(null);
    let resolve!: (value: { queueRequired: boolean }) => void;
    vi.mocked(checkAvailability).mockReturnValue(new Promise((done) => { resolve = done; }));
    show(); fireEvent.click(await screen.findByRole('button', { name: '예매하기' }));
    fireEvent(window, new MessageEvent('message', { origin: window.location.origin, source: window, data: { type: 'QUEUE_ADMITTED', concertId: 1, token: 'wrong' } }));
    expect(screen.queryByText('/booking-room/1:wrong')).toBeNull();
    await act(async () => { resolve({ queueRequired: false }); });
    expect(await screen.findByText('/booking-room/1:')).toBeTruthy();
    expect(open).not.toHaveBeenCalled();
    expect(checkAvailability).toHaveBeenCalledTimes(1);
  });
  it('UX-07 routes the 429 decision to this concert queue', async () => {
    vi.mocked(checkAvailability).mockRejectedValue({ response: { status: 429 } });
    show(); fireEvent.click(await screen.findByRole('button', { name: '예매하기' }));
    expect(await screen.findByText('/queue/1:')).toBeTruthy();
    expect(screen.getByText('1')).toBeTruthy();
  });
  it.each([new Error(), { response: { status: 503 } }, {}, { queueRequired: true }, null])('UX-06 rejects failed and malformed decisions and permits retry (%j)', async (response) => {
    if (response instanceof Error || (response && 'response' in response)) vi.mocked(checkAvailability).mockRejectedValueOnce(response);
    else vi.mocked(checkAvailability).mockResolvedValueOnce(response as never);
    show(); fireEvent.click(await screen.findByRole('button', { name: '예매하기' }));
    expect(await screen.findByRole('alert')).toHaveProperty('textContent', expect.stringContaining('다시'));
    expect((screen.getByRole('button', { name: '예매하기' }) as HTMLButtonElement).disabled).toBe(false);
    vi.mocked(checkAvailability).mockResolvedValueOnce({ queueRequired: false });
    fireEvent.click(screen.getByRole('button', { name: '예매하기' }));
    expect(await screen.findByText('/booking-room/1:')).toBeTruthy();
  });
  it('UX-06 bounds a slow decision, prevents duplicates and ignores late success', async () => {
    let resolve!: (value: { queueRequired: boolean }) => void;
    vi.mocked(checkAvailability).mockReturnValue(new Promise((done) => { resolve = done; }));
    show(); const button = await screen.findByRole('button', { name: '예매하기' });
    vi.useFakeTimers();
    act(() => { fireEvent.click(button); fireEvent.click(button); });
    expect(button).toHaveProperty('disabled', true);
    expect(checkAvailability).toHaveBeenCalledTimes(1);
    await act(async () => { await vi.advanceTimersByTimeAsync(299); });
    expect(screen.queryByText('입장 확인 중…')).toBeNull();
    await act(async () => { await vi.advanceTimersByTimeAsync(1); });
    expect(screen.getByText('입장 확인 중…')).toBeTruthy();
    await act(async () => { await vi.advanceTimersByTimeAsync(4700); });
    expect(screen.getByRole('alert')).toBeTruthy();
    expect(button).toHaveProperty('disabled', false);
    await act(async () => { resolve({ queueRequired: false }); });
    expect(screen.queryByText('/booking-room/1:')).toBeNull();
  });
  it('UX-06 handles transport rejection when its deadline aborts the request', async () => {
    vi.mocked(checkAvailability).mockImplementation((_id, signal) => new Promise((_, reject) => {
      signal!.addEventListener('abort', () => reject(new Error('cancelled')), { once: true });
    }));
    show(); const button = await screen.findByRole('button', { name: '예매하기' });
    vi.useFakeTimers(); fireEvent.click(button);
    await act(async () => { await vi.advanceTimersByTimeAsync(5000); });
    expect(screen.getByRole('alert')).toBeTruthy();
    expect(button).toHaveProperty('disabled', false);
    expect(screen.queryByText('/booking-room/1:')).toBeNull();
  });
  it('UX-06 cancels timers and ignores an old concert response on param change', async () => {
    let resolve!: (value: { queueRequired: boolean }) => void;
    vi.mocked(checkAvailability).mockReturnValue(new Promise((done) => { resolve = done; }));
    render(<MemoryRouter initialEntries={['/concerts/1']}><ChangeConcert /><Routes><Route path="/concerts/:id" element={<ConcertDetail />} /><Route path="*" element={<Destination />} /></Routes></MemoryRouter>);
    const button = await screen.findByRole('button', { name: '예매하기' });
    vi.useFakeTimers(); fireEvent.click(button); fireEvent.click(screen.getByText('다른 공연'));
    await act(async () => { await vi.advanceTimersByTimeAsync(6000); resolve({ queueRequired: false }); });
    expect(screen.queryByText('입장 확인 중…')).toBeNull(); expect(screen.queryByRole('alert')).toBeNull();
    expect(screen.queryByText('/booking-room/1:')).toBeNull();
    expect(vi.mocked(checkAvailability).mock.calls[0][1]?.aborted).toBe(true);
  });
  it('requires login and renders fetch failure', async () => {
    useAuthStore.setState({ user: null }); show();
    fireEvent.click(await screen.findByRole('button', { name: '예매하기' }));
    expect(await screen.findByText('/login:')).toBeTruthy(); cleanup();
    vi.mocked(getConcertById).mockRejectedValue(new Error()); show();
    await waitFor(() => expect(screen.getByText('콘서트를 찾을 수 없습니다')).toBeTruthy());
  });
});

describe('UIR-04 list navigation', () => {
  it('UX-06 ignores a response after leaving the detail', async () => {
    let resolve!: (value: { queueRequired: boolean }) => void;
    vi.mocked(checkAvailability).mockReturnValue(new Promise((done) => { resolve = done; }));
    show(); fireEvent.click(await screen.findByRole('button', { name: '예매하기' }));
    fireEvent.click(screen.getByRole('button', { name: '예매내역으로' }));
    await act(async () => { resolve({ queueRequired: false }); });
    expect(screen.getByText('/bookings:')).toBeTruthy();
  });

  it('returns to bookings when the concert detail cannot load', async () => {
    vi.mocked(getConcertById).mockRejectedValueOnce(new Error());
    show();
    fireEvent.click(await screen.findByRole('button', { name: '예매내역으로' }));
    expect(await screen.findByText('/bookings:')).toBeTruthy();
  });
});
