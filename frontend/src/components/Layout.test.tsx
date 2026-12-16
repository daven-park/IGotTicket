import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { StrictMode } from 'react';
import { AppRoutes } from '../AppRoutes';
import Layout from './Layout';
import { useAuthStore } from '../store/authStore';
import type { User } from '../types/user';

const state = vi.hoisted(() => ({
  get: vi.fn(),
  post: vi.fn(),
  logout: vi.fn(),
  toggle: vi.fn(),
  isDark: false,
  serverOffset: vi.fn(),
  flags: { inquiry: false, adminDashboard: false, externalConcerts: false },
}));
vi.mock('../api/axios', () => ({ apiClient: { get: state.get, post: state.post } }));
vi.mock('../hooks/useAuth', () => ({ useAuth: () => ({ logout: state.logout }) }));
vi.mock('../hooks/useTheme', () => ({ useTheme: () => ({ isDark: state.isDark, toggle: state.toggle }) }));
vi.mock('../config/features', () => ({ features: state.flags }));
vi.mock('../hooks/useServerOffset', () => ({ useServerOffset: state.serverOffset }));

vi.mock('../pages/QueueWait', () => ({ default: () => <h1>Queue page</h1> }));

const MAIN = ['콘서트', '티켓팅 연습'];
const member: User = { id: 1, name: 'Tester', email: 'tester@example.com', createdAt: '', role: 'USER' };
const admin: User = { ...member, name: 'Admin', role: 'ADMIN' };

function setFlags(on: boolean) {
  state.flags.inquiry = on; state.flags.adminDashboard = on; state.flags.externalConcerts = on;
}
function signIn(user: User | null) {
  useAuthStore.setState({ user, isAdmin: user?.role === 'ADMIN' });
}
function show() {
  return render(<MemoryRouter><Layout><p>Page content</p></Layout></MemoryRouter>);
}
function names(container: HTMLElement) {
  return within(container).getAllByRole('link').map((link) => link.textContent);
}
function openMobile() {
  fireEvent.click(screen.getByRole('button', { name: '전체 메뉴' }));
  return screen.getByRole('navigation', { name: '모바일 메뉴' });
}
function userButton(name: string) {
  return screen.getByRole('button', { name: `${name}님` });
}
function openUserMenu(name: string) {
  fireEvent.click(userButton(name));
  return document.getElementById(userButton(name).getAttribute('aria-controls')!)!;
}

beforeEach(() => {
  state.get.mockReset().mockRejectedValue(new Error('Points unavailable'));
  state.serverOffset.mockReset().mockReturnValue({ offset: null, failed: false });
  state.logout.mockClear(); state.toggle.mockClear(); state.isDark = false; setFlags(false); signIn(null);
});
afterEach(cleanup);

describe('UIR-PT-05 user menu balance', () => {
  it('shows the formatted points balance beside the signed-in user name', async () => {
    state.get.mockResolvedValue({
      status: 200, data: { success: true, data: {
        balance: 1240, today: { challengeGranted: 300, challengeCap: 300, personalPaidRounds: 2, personalCap: 5 },
      }, message: null },
    });
    signIn(member);
    show();

    await within(userButton('Tester')).findByText('1,240P');
    expect(userButton('Tester').textContent).toMatch(/1,240P.*Tester님/);
    expect(state.get).toHaveBeenCalledWith('/api/points/me');
  });

  it('does not request the points balance for a signed-out visitor', async () => {
    await act(async () => { show(); });

    expect(screen.getByRole('link', { name: '로그인' })).toBeTruthy();
    expect(state.get).not.toHaveBeenCalled();
  });

  it('updates the visible balance after a challenge submission on the same page', async () => {
    state.get.mockResolvedValue({
      status: 200, data: { success: true, data: {
        balance: 1240, today: { challengeGranted: 290, challengeCap: 300, personalPaidRounds: 2, personalCap: 5 },
      }, message: null },
    });
    signIn(member);
    show();
    await within(userButton('Tester')).findByText('1,240P');

    act(() => {
      window.dispatchEvent(new CustomEvent('points-balance-updated', { detail: { userId: 2, balance: 100 } }));
    });
    expect(within(userButton('Tester')).getByText('1,240P')).toBeTruthy();

    act(() => {
      window.dispatchEvent(new CustomEvent('points-balance-updated', { detail: { userId: 1, balance: 1250 } }));
    });
    expect(within(userButton('Tester')).getByText('1,250P')).toBeTruthy();
  });
});

describe('UIR-01 main navigation', () => {
  it.each([
    ['guest, flags off', null, false],
    ['guest, flags on', null, true],
    ['member, flags on', member, true],
    ['admin, flags on', admin, true],
  ])('desktop and mobile main menus have only two items (%s)', (_label, user, flags) => {
    signIn(user); setFlags(flags);
    show();
    expect(names(screen.getByRole('navigation', { name: '주 메뉴' }))).toEqual(MAIN);
    const mobile = openMobile();
    expect(names(mobile).slice(0, 2)).toEqual(MAIN);
    expect(within(screen.getByRole('navigation', { name: '주 메뉴' })).queryByRole('link', { name: '다른 예매처' })).toBeNull();
  });

  it('links main items to their routes', () => {
    show();
    const nav = screen.getByRole('navigation', { name: '주 메뉴' });
    expect(within(nav).getByRole('link', { name: '콘서트' }).getAttribute('href')).toBe('/concerts');
    expect(within(nav).getByRole('link', { name: '티켓팅 연습' }).getAttribute('href')).toBe('/');
  });

  it('marks the hamburger expanded state and closes the mobile menu after navigation', () => {
    show();
    const toggleButton = screen.getByRole('button', { name: '전체 메뉴' });
    expect(toggleButton.getAttribute('aria-expanded')).toBe('false');
    const mobile = openMobile();
    expect(toggleButton.getAttribute('aria-expanded')).toBe('true');
    fireEvent.click(within(mobile).getByRole('link', { name: '티켓팅 연습' }));
    expect(screen.queryByRole('navigation', { name: '모바일 메뉴' })).toBeNull();
  });
});

describe('UIR-HOME-02', () => {
  it('links the concerts menu to /concerts', () => {
    render(<MemoryRouter initialEntries={['/concerts']}><Layout><p>Page content</p></Layout></MemoryRouter>);
    const nav = screen.getByRole('navigation', { name: '주 메뉴' });
    const concerts = within(nav).getByRole('link', { name: '콘서트' });
    expect(concerts.getAttribute('href')).toBe('/concerts');
    expect(concerts.classList.contains('border-[#e8003d]')).toBe(true);
  });

  it.each([
    ['/concerts', true],
    ['/concerts/42', false],
    ['/concerts-other', false],
  ])('marks the concerts link active only on /concerts (%s, %s)', (pathname, active) => {
    render(<MemoryRouter initialEntries={[pathname]}><Layout><p>Page content</p></Layout></MemoryRouter>);
    const desktop = screen.getByRole('navigation', { name: '주 메뉴' });
    const mobile = openMobile();
    for (const menu of [desktop, mobile]) {
      const link = within(menu).getByRole('link', { name: '콘서트' });
      expect(link.classList.contains('text-[#e8003d]')).toBe(active);
    }
  });
});

describe('UIR-02 user menu', () => {
  it('shows login and signup instead of a user menu for guests', () => {
    show();
    expect(screen.queryByRole('button', { name: /님$/ })).toBeNull();
    expect(screen.getAllByRole('link', { name: '로그인' })[0].getAttribute('href')).toBe('/login');
    expect(screen.getAllByRole('link', { name: '회원가입' })[0].getAttribute('href')).toBe('/signup');
    const mobile = openMobile();
    expect(within(mobile).getByRole('link', { name: '로그인' })).toBeTruthy();
    expect(within(mobile).getByRole('link', { name: '회원가입' })).toBeTruthy();
  });

  it.each([
    ['guest', '로그인', null, '/login'],
    ['guest', '회원가입', null, '/signup'],
    ['member', '예매내역', member, '/bookings'],
  ])('navigates and closes the mobile menu from each auth link (%s, %s)', (_who, label, user, href) => {
    signIn(user);
    show();
    const link = within(openMobile()).getByRole('link', { name: label as string });
    expect(link.getAttribute('href')).toBe(href);
    fireEvent.click(link);
    expect(screen.queryByRole('navigation', { name: '모바일 메뉴' })).toBeNull();
  });

  it('shows a decorative expand arrow next to the name', () => {
    signIn(member);
    show();
    const button = userButton('Tester');
    expect(button.querySelector('svg[aria-hidden="true"]')).not.toBeNull();
  });

  it('closes the user menu without errors when the session ends while it is open', () => {
    const onError = vi.fn();
    window.addEventListener('error', onError);
    signIn(member);
    show();
    openUserMenu('Tester');
    act(() => signIn(null));
    fireEvent.mouseDown(screen.getByText('Page content'));
    act(() => signIn(member));
    window.removeEventListener('error', onError);
    expect(onError).not.toHaveBeenCalled();
    expect(userButton('Tester').getAttribute('aria-expanded')).toBe('false');
  });

  it('closes when a link outside the menu is activated from the keyboard', () => {
    signIn(member);
    show();
    openUserMenu('Tester');
    // Keyboard activation fires click without a preceding mousedown.
    fireEvent.click(within(screen.getByRole('navigation', { name: '주 메뉴' })).getByRole('link', { name: '티켓팅 연습' }));
    expect(userButton('Tester').getAttribute('aria-expanded')).toBe('false');
  });

  it('ignores outside presses after the layout is removed with the menu open', () => {
    const add = vi.spyOn(document, 'addEventListener');
    signIn(member);
    const view = show();
    openUserMenu('Tester');
    const presses = add.mock.calls.filter(([type]) => type === 'mousedown');
    const press = presses[presses.length - 1][1] as EventListener;
    add.mockRestore();
    view.unmount();
    // A press can land between the ref being detached and the effect cleanup.
    expect(() => press(new MouseEvent('mousedown'))).not.toThrow();
  });

  it('opens from the name button and lists items in order for a member with all flags on', () => {
    signIn(member); setFlags(true);
    show();
    expect(userButton('Tester').getAttribute('aria-expanded')).toBe('false');
    const panel = openUserMenu('Tester');
    expect(userButton('Tester').getAttribute('aria-expanded')).toBe('true');
    expect(names(panel)).toEqual(['예매내역', '마이페이지', '내 펫', '문의']);
    expect(within(panel).getByRole('link', { name: '예매내역' }).getAttribute('href')).toBe('/bookings');
    expect(within(panel).getByRole('link', { name: '마이페이지' }).getAttribute('href')).toBe('/mypage');
    expect(within(panel).getByRole('link', { name: '문의' }).getAttribute('href')).toBe('/inquiry');
    expect(within(panel).getByRole('button', { name: '로그아웃' })).toBeTruthy();
  });

  it('adds the admin item only for administrators with the admin flag', () => {
    signIn(admin); setFlags(true);
    show();
    const panel = openUserMenu('Admin');
    expect(names(panel)).toEqual(['예매내역', '마이페이지', '내 펫', '문의', '관리자']);
    expect(within(panel).getByRole('link', { name: '관리자' }).getAttribute('href')).toBe('/admin');
  });

  it('hides flagged items when flags are off, even for administrators', () => {
    signIn(admin);
    show();
    expect(names(openUserMenu('Admin'))).toEqual(['예매내역', '마이페이지', '내 펫']);
  });

  it('closes with Escape, outside click and item selection', () => {
    signIn(member);
    show();
    openUserMenu('Tester');
    fireEvent.keyDown(document, { key: 'Escape' });
    expect(userButton('Tester').getAttribute('aria-expanded')).toBe('false');
    expect(screen.queryByRole('link', { name: '마이페이지' })).toBeNull();

    openUserMenu('Tester');
    fireEvent.mouseDown(screen.getByText('Page content'));
    expect(userButton('Tester').getAttribute('aria-expanded')).toBe('false');

    const panel = openUserMenu('Tester');
    fireEvent.mouseDown(within(panel).getByRole('link', { name: '마이페이지' }));
    expect(userButton('Tester').getAttribute('aria-expanded')).toBe('true');
    fireEvent.click(within(panel).getByRole('link', { name: '마이페이지' }));
    expect(userButton('Tester').getAttribute('aria-expanded')).toBe('false');
  });

  it('ignores other keys and toggles closed from the name button', () => {
    signIn(member);
    show();
    openUserMenu('Tester');
    fireEvent.keyDown(document, { key: 'Enter' });
    expect(userButton('Tester').getAttribute('aria-expanded')).toBe('true');
    fireEvent.click(userButton('Tester'));
    expect(userButton('Tester').getAttribute('aria-expanded')).toBe('false');
  });

  it('logs out from the user menu and closes it', () => {
    signIn(member);
    show();
    fireEvent.click(within(openUserMenu('Tester')).getByRole('button', { name: '로그아웃' }));
    expect(state.logout).toHaveBeenCalledTimes(1);
    expect(userButton('Tester').getAttribute('aria-expanded')).toBe('false');
  });

  it('lists main items then user items in the same order on mobile', () => {
    signIn(admin); setFlags(true);
    render(<MemoryRouter initialEntries={['/admin/concerts/new']}><Layout><p>Page content</p></Layout></MemoryRouter>);
    const mobile = openMobile();
    expect(names(mobile)).toEqual([...MAIN, '예매내역', '마이페이지', '내 펫', '문의', '관리자']);
    expect(within(mobile).getByRole('link', { name: '관리자' }).getAttribute('aria-current')).toBe('location');
    fireEvent.click(within(mobile).getByRole('button', { name: '로그아웃' }));
    expect(state.logout).toHaveBeenCalledTimes(1);
    expect(screen.queryByRole('navigation', { name: '모바일 메뉴' })).toBeNull();
  });
});

describe('UX-04 header actions', () => {
  it('toggles the theme from desktop and mobile buttons', () => {
    show();
    screen.getAllByRole('button', { name: '다크 모드로 전환' }).forEach((button) => fireEvent.click(button));
    expect(state.toggle).toHaveBeenCalledTimes(2);
    cleanup(); state.isDark = true;
    show();
    expect(screen.getAllByRole('button', { name: '라이트 모드로 전환' })).toHaveLength(2);
    expect(screen.getByText('Page content')).toBeTruthy();
  });
});

describe('AGG-19 external concert entry', () => {
  it('keeps the concert entry in the main menu when the external flag is on', () => {
    signIn(member);
    state.flags.externalConcerts = true;
    show();

    const userMenu = openUserMenu('Tester');
    const mobile = openMobile();
    const desktop = screen.getByRole('navigation', { name: '주 메뉴' });
    expect(within(userMenu).queryByRole('link', { name: '다른 예매처' })).toBeNull();
    expect(within(mobile).queryByRole('link', { name: '다른 예매처' })).toBeNull();
    for (const menu of [desktop, mobile]) {
      const concerts = within(menu).getByRole('link', { name: '콘서트' });
      expect(concerts.getAttribute('href')).toBe('/concerts');
    }
  });
});

describe('UIR-CLOCK-03', () => {
  it('renders the server clock in the header', () => {
    show();
    const header = within(screen.getByRole('banner'));
    const clock = header.getByRole('timer', { name: '서버 시간' });
    const nav = header.getByRole('navigation', { name: '주 메뉴' });
    const auth = header.getByRole('link', { name: '로그인' });
    const mobileToggle = header.getByRole('button', { name: '전체 메뉴' });

    expect(nav.compareDocumentPosition(clock) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(clock.compareDocumentPosition(auth) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(clock.compareDocumentPosition(mobileToggle) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });
});

describe('UIR-CLOCK-05 header layout', () => {
  it('groups the server clock with the header actions', () => {
    show();
    const header = within(screen.getByRole('banner'));
    const actions = within(header.getByRole('group', { name: '헤더 도구' }));

    expect(actions.getByRole('timer', { name: '서버 시간' })).toBeTruthy();
    expect(actions.getByRole('link', { name: '로그인' })).toBeTruthy();
    expect(actions.getByRole('button', { name: '전체 메뉴' })).toBeTruthy();
    expect(actions.queryByRole('navigation', { name: '주 메뉴' })).toBeNull();
  });
});

it('UIR-MK-06 links practice navigation to its home and labels the clock on both layouts', () => {
  vi.useFakeTimers();
  vi.setSystemTime(new Date('2026-01-01T01:02:03.400Z'));
  state.serverOffset.mockReturnValue({ offset: 56, failed: false });
  try {
    render(<MemoryRouter initialEntries={['/practice/quick-click']}><Layout><p>Page content</p></Layout></MemoryRouter>);
    const header = within(screen.getByRole('banner'));
    const desktop = within(header.getByRole('navigation', { name: '주 메뉴' }));
    const actions = within(header.getByRole('group', { name: '헤더 도구' }));
    const desktopPractice = desktop.getByRole('link', { name: '티켓팅 연습' });

    expect.soft(desktopPractice.getAttribute('href')).toBe('/');
    expect.soft(desktopPractice.getAttribute('aria-current')).toBe('location');
    expect.soft(actions.queryByText('서버 시간')).toBeTruthy();
    expect(actions.getByRole('timer', { name: '서버 시간' }).textContent).toBe('10:02:03.456');

    const mobile = within(openMobile());
    const mobilePractice = mobile.getByRole('link', { name: '티켓팅 연습' });
    expect.soft(mobilePractice.getAttribute('href')).toBe('/');
    expect.soft(mobilePractice.getAttribute('aria-current')).toBe('location');
    expect.soft(actions.queryByText('서버 시간')).toBeTruthy();
    fireEvent.click(mobilePractice);
    expect(header.queryByRole('navigation', { name: '모바일 메뉴' })).toBeNull();
    expect.soft(desktopPractice.getAttribute('aria-current')).toBe('page');

    fireEvent.click(desktop.getByRole('link', { name: '콘서트' }));
    expect(desktopPractice.getAttribute('aria-current')).toBeNull();
    fireEvent.click(desktopPractice);
    expect.soft(desktopPractice.getAttribute('aria-current')).toBe('page');
    cleanup();

    for (const path of ['/real', '/real/42']) {
      render(<MemoryRouter initialEntries={[path]}><Layout><p>Page content</p></Layout></MemoryRouter>);
      const realNav = within(within(screen.getByRole('banner')).getByRole('navigation', { name: '주 메뉴' }));
      expect.soft(realNav.getByRole('link', { name: '티켓팅 연습' }).getAttribute('aria-current')).toBe('location');
      cleanup();
    }
  } finally {
    cleanup();
    vi.useRealTimers();
  }
});

describe('UIR-PET-06 pet collection', () => {
  it('collects on login and resume and checks presence while in the foreground', async () => {
    vi.useFakeTimers();
    const visibility = vi.spyOn(document, 'visibilityState', 'get').mockReturnValue('visible');
    const tick = async (ms: number) => { await act(async () => { await vi.advanceTimersByTimeAsync(ms); }); };
    async function changeVisibility(value: DocumentVisibilityState) {
      visibility.mockReturnValue(value);
      await act(async () => { document.dispatchEvent(new Event('visibilitychange')); });
    }

    state.post.mockReset().mockResolvedValue({
      data: { success: true, data: {
        state: { pet: null, balance: 0, species: ['CAT', 'RABBIT', 'SLIME'], shop: [],
          idle: { pointsEarnedToday: 0, dailyPointCap: 12 } },
        reward: { hours: 0, pointsGranted: 0, xpGained: 0 },
      } },
    });
    const shell = () => render(
      <StrictMode>
        <MemoryRouter initialEntries={['/queue/42']}><AppRoutes /></MemoryRouter>
      </StrictMode>,
    );

    try {
      const view = shell();
      await tick(300_000);
      expect(state.post).not.toHaveBeenCalled();

      await act(async () => signIn(member));
      expect(state.post).toHaveBeenCalledExactlyOnceWith('/api/pet/collect', {});
      await tick(299_999);
      expect(state.post).toHaveBeenCalledTimes(1);
      await tick(1);
      expect(state.post).toHaveBeenCalledTimes(2);

      await changeVisibility('hidden');
      await tick(600_000);
      expect(state.post).toHaveBeenCalledTimes(2);

      state.post.mockRejectedValueOnce(new Error('Temporarily unavailable'));
      await changeVisibility('visible');
      expect(state.post).toHaveBeenCalledTimes(3);
      await tick(300_000);
      expect(state.post).toHaveBeenCalledTimes(4);

      view.unmount();
      await tick(300_000);
      expect(state.post).toHaveBeenCalledTimes(4);
      shell();
      await tick(0);
      expect(state.post).toHaveBeenCalledTimes(5);

      await act(async () => signIn(null));
      await changeVisibility('hidden');
      await changeVisibility('visible');
      await tick(300_000);
      expect(state.post).toHaveBeenCalledTimes(5);
    } finally {
      cleanup();
      visibility.mockRestore();
      vi.useRealTimers();
    }
  });
});
