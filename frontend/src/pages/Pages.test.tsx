import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import ConcertList from './ConcertList';
import BookingList from './BookingList';
import MyPage from './MyPage';
import Login from './Login';
import Signup from './Signup';
import { getConcerts, deleteConcert } from '../api/concert';
import { getMyBookings, cancelBooking } from '../api/booking';
import { updateMe } from '../api/user';
import { useAuthStore } from '../store/authStore';
const auth = vi.hoisted(() => ({ login: vi.fn(), signup: vi.fn(), logout: vi.fn(), loading: false, error: '', retryAfterSeconds: 0 }));
vi.mock('../hooks/useAuth', () => ({ useAuth: () => auth }));
vi.mock('../api/concert', () => ({ getConcerts: vi.fn(), deleteConcert: vi.fn() }));
vi.mock('../api/booking', () => ({ getMyBookings: vi.fn(), cancelBooking: vi.fn() }));
vi.mock('../api/user', () => ({ updateMe: vi.fn() }));
const user = { id: 1, name: 'Tester', email: 'test@example.com', createdAt: '', role: 'USER' as const };
const concert = { id: 1, title: 'Live concert', artist: 'Artist', venue: 'Hall', concertDate: '2026-12-31T19:00:00', totalSeats: 400, availableSeats: 300, price: 100000, status: 'AVAILABLE' as const };
function show(node: React.ReactNode) { return render(<MemoryRouter>{node}</MemoryRouter>); }
function fill(placeholder: string, value: string) { fireEvent.change(screen.getByPlaceholderText(placeholder), { target: { value } }); }
beforeEach(() => { useAuthStore.setState({ user, isAdmin: false, accessToken: 'access', refreshToken: 'refresh' }); auth.loading = false; auth.error = ''; auth.retryAfterSeconds = 0; vi.spyOn(window, 'confirm').mockReturnValue(true); vi.spyOn(window, 'alert').mockImplementation(() => {}); });
afterEach(cleanup);
describe('UX-04 page contracts', () => {
  it('lists API statuses and debounces search, empty results and error retry', async () => {
    vi.mocked(getConcerts).mockResolvedValue({ content: [concert, { ...concert, id: 2, status: 'SOLD_OUT' }, { ...concert, id: 3, status: 'ENDED' }, { ...concert, id: 4, availableSeats: 10 }] } as never);
    show(<ConcertList />);
    expect(await screen.findByText('SOLD OUT')).toBeTruthy(); expect(screen.getByText('종료')).toBeTruthy(); expect(screen.getByText('마감임박')).toBeTruthy();
    vi.mocked(getConcerts).mockResolvedValue({ content: [] } as never); fill('아티스트, 공연명 검색', 'none');
    expect(await screen.findByText('검색 결과가 없습니다')).toBeTruthy(); expect(getConcerts).toHaveBeenLastCalledWith('none');
    cleanup(); vi.mocked(getConcerts).mockRejectedValueOnce(new Error()); show(<ConcertList />);
    fireEvent.click(await screen.findByRole('button', { name: '다시 시도' })); expect(await screen.findByText('검색 결과가 없습니다')).toBeTruthy();
  });
  it('administrator delete respects confirmation, success and failure', async () => {
    useAuthStore.setState({ isAdmin: true }); vi.mocked(getConcerts).mockResolvedValue({ content: [concert] } as never); show(<ConcertList />);
    const button = await screen.findByRole('button', { name: '삭제' }); vi.mocked(window.confirm).mockReturnValueOnce(false); fireEvent.click(button); expect(deleteConcert).not.toHaveBeenCalled();
    vi.mocked(deleteConcert).mockRejectedValueOnce(new Error()); fireEvent.click(button); await waitFor(() => expect(window.alert).toHaveBeenCalled());
    vi.mocked(deleteConcert).mockResolvedValue(undefined); fireEvent.click(button); expect(await screen.findByText('검색 결과가 없습니다')).toBeTruthy();
  });
  it('renders booking details and handles cancellation errors and success', async () => {
    const booking = { id: 501, concert, seat: { section: 'A', row: '1', number: 1, grade: 'S' }, status: 'CONFIRMED', bookedAt: concert.concertDate, totalPrice: 70000 };
    vi.mocked(getMyBookings).mockResolvedValue([booking, { ...booking, id: 502, status: 'CANCELLED' }] as never); show(<BookingList />);
    const button = await screen.findByRole('button', { name: '예매 취소' }); expect(screen.getAllByText('Live concert')).toHaveLength(2);
    vi.mocked(window.confirm).mockReturnValueOnce(false); fireEvent.click(button); expect(cancelBooking).not.toHaveBeenCalled();
    vi.mocked(cancelBooking).mockRejectedValueOnce(new Error()); fireEvent.click(button); expect(await screen.findByText(/예매 취소에 실패/)).toBeTruthy();
    vi.mocked(cancelBooking).mockResolvedValue(undefined); fireEvent.click(button); await waitFor(() => expect(screen.queryByRole('button', { name: '예매 취소' })).toBeNull());
    cleanup(); vi.mocked(getMyBookings).mockRejectedValue(new Error()); show(<BookingList />); expect(await screen.findByText(/예매 내역을 불러오지/)).toBeTruthy(); expect(screen.getByText('예매 내역이 없습니다')).toBeTruthy();
  });
  it('validates login and signup before calling auth APIs', async () => {
    const view = show(<Login />); const form = view.container.querySelector('form')!;
    fill('user@example.com', 'bad'); fireEvent.submit(form); expect(screen.getByText(/올바른 이메일/)).toBeTruthy();
    fill('user@example.com', user.email); fill('6자 이상', 'short'); fireEvent.submit(form); expect(screen.getByText(/비밀번호는 6자/)).toBeTruthy();
    fill('6자 이상', 'password'); fireEvent.submit(form); await waitFor(() => expect(auth.login).toHaveBeenCalledWith({ email: user.email, password: 'password' }, '/'));
    cleanup(); const signup = show(<Signup />); const signupForm = signup.container.querySelector('form')!;
    fill('홍길동', 'A'); fireEvent.submit(signupForm); expect(screen.getByText(/이름은 2자/)).toBeTruthy();
    fill('홍길동', '  Tester  '); fill('user@example.com', 'bad'); fireEvent.submit(signupForm); expect(screen.getByText(/올바른 이메일/)).toBeTruthy();
    fill('user@example.com', user.email); fill('8~100자', 'short'); fireEvent.submit(signupForm); expect(screen.getByText(/비밀번호는 8자/)).toBeTruthy();
    fill('8~100자', 'password'); fill('비밀번호 재입력', 'different'); fireEvent.submit(signupForm); expect(screen.getByText('비밀번호가 일치하지 않습니다.')).toBeTruthy();
    fill('비밀번호 재입력', 'password'); fireEvent.submit(signupForm); await waitFor(() => expect(auth.signup).toHaveBeenCalledWith({ name: 'Tester', email: user.email, password: 'password' }));
  });
  it('renders auth busy and throttled states', () => {
    auth.loading = true; show(<Login />); expect((screen.getByRole('button', { name: '로그인 중...' }) as HTMLButtonElement).disabled).toBe(true); cleanup();
    auth.loading = false; auth.retryAfterSeconds = 5; auth.error = '5초 후 다시 로그인할 수 있습니다.'; show(<Login />); expect((screen.getByRole('button', { name: '5초 후 다시 시도' }) as HTMLButtonElement).disabled).toBe(true); cleanup();
    auth.loading = true; show(<Signup />); expect((screen.getByRole('button', { name: '처리 중...' }) as HTMLButtonElement).disabled).toBe(true);
  });
  it('updates profile only with valid name, password and session', async () => {
    const view = show(<MyPage />); const form = view.container.querySelector('form')!; const name = view.container.querySelector('input')!;
    fireEvent.change(name, { target: { value: 'A' } }); fireEvent.submit(form); expect(screen.getByText(/이름은 2자/)).toBeTruthy();
    fireEvent.change(name, { target: { value: 'Changed' } }); fill('8~100자', 'short'); fireEvent.submit(form); expect(screen.getByText(/비밀번호는 8자/)).toBeTruthy();
    fill('8~100자', 'password'); fill('비밀번호 재입력', 'mismatch'); fireEvent.submit(form); expect(screen.getByText('비밀번호가 일치하지 않습니다.')).toBeTruthy();
    fill('비밀번호 재입력', 'password'); vi.mocked(updateMe).mockResolvedValue({ ...user, name: 'Changed' }); fireEvent.submit(form); expect(await screen.findByText('프로필이 업데이트되었습니다.')).toBeTruthy(); expect(updateMe).toHaveBeenCalledWith({ name: 'Changed', password: 'password' });
    vi.mocked(updateMe).mockRejectedValue(new Error()); fireEvent.submit(form); expect(await screen.findByText(/프로필 업데이트에 실패/)).toBeTruthy();
    act(() => useAuthStore.setState({ accessToken: null })); fireEvent.submit(form); expect(await screen.findByText(/로그인 세션을 확인/)).toBeTruthy();
    cleanup(); useAuthStore.setState({ user: null }); expect(show(<MyPage />).container.textContent).toBe('');
  });
});
