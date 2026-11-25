import { afterEach, describe, expect, it, vi } from 'vitest';
import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import Layout from './Layout';
import { useAuthStore } from '../store/authStore';
const state = vi.hoisted(() => ({ logout: vi.fn(), toggle: vi.fn(), isDark: false, flags: { inquiry: false, adminDashboard: false, externalConcerts: false } }));
vi.mock('../hooks/useAuth', () => ({ useAuth: () => ({ logout: state.logout }) }));
vi.mock('../hooks/useTheme', () => ({ useTheme: () => ({ isDark: state.isDark, toggle: state.toggle }) }));
vi.mock('../config/features', () => ({ features: state.flags }));
afterEach(cleanup);
function show() { return render(<MemoryRouter><Layout><p>Page content</p></Layout></MemoryRouter>); }
function menu(container: HTMLElement) { fireEvent.click(container.querySelector('.md\\:hidden button:last-child')!); }
describe('UX-04 navigation', () => {
  it('shows guest navigation, theme actions and mobile links', () => {
    useAuthStore.setState({ user: null, isAdmin: false }); state.isDark = false;
    const view = show(); expect(screen.getByText('Page content')).toBeTruthy();
    fireEvent.click(screen.getAllByRole('button', { name: '다크 모드로 전환' })[0]); expect(state.toggle).toHaveBeenCalled();
    menu(view.container); fireEvent.click(screen.getAllByRole('link', { name: '로그인' })[1]);
    menu(view.container); fireEvent.click(screen.getAllByRole('link', { name: '회원가입' })[1]);
    expect(screen.getByRole('link', { name: '로그인' })).toBeTruthy();
  });
  it('shows authenticated and administrator flag links and both logout actions', () => {
    useAuthStore.setState({ user: { id: 1, name: 'Admin', email: 'admin@example.com', createdAt: '', role: 'ADMIN' }, isAdmin: true });
    state.isDark = true; state.flags.inquiry = true; state.flags.adminDashboard = true;
    const view = show(); expect(screen.getByRole('link', { name: '관리자' })).toBeTruthy(); expect(screen.getByRole('link', { name: '문의' })).toBeTruthy();
    fireEvent.click(screen.getAllByRole('button', { name: '라이트 모드로 전환' })[1]);
    fireEvent.click(screen.getByRole('button', { name: '로그아웃' }));
    menu(view.container); fireEvent.click(screen.getAllByRole('link', { name: '예매내역' })[1]);
    menu(view.container); fireEvent.click(screen.getAllByRole('button', { name: '로그아웃' })[1]); expect(state.logout).toHaveBeenCalledTimes(2);
    state.flags.inquiry = false; state.flags.adminDashboard = false;
  });
  it('AGG-19 shows the external concert link only when its flag is on', () => {
    useAuthStore.setState({ user: null, isAdmin: false });
    show(); expect(screen.queryByRole('link', { name: '다른 예매처' })).toBeNull(); cleanup();
    state.flags.externalConcerts = true;
    show(); expect(screen.getAllByRole('link', { name: '다른 예매처' })[0].getAttribute('href')).toBe('/external-concerts');
    state.flags.externalConcerts = false;
  });
});
