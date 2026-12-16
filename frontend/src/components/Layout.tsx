import { useEffect, useId, useRef, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { getMyPoints, POINTS_BALANCE_UPDATED, type PointsBalanceUpdate } from '../api/points';
import { useAuthStore } from '../store/authStore';
import { useAuth } from '../hooks/useAuth';
import { useTheme } from '../hooks/useTheme';
import { features } from '../config/features';
import ServerClock from './ServerClock';

function SunIcon() {
  return (
    <svg aria-hidden="true" xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none"
      stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="12" cy="12" r="4" />
      <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41" />
    </svg>
  );
}

function MoonIcon() {
  return (
    <svg aria-hidden="true" xmlns="http://www.w3.org/2000/svg" width="20" height="20" viewBox="0 0 24 24" fill="none"
      stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z" />
    </svg>
  );
}

function UserPointsBalance({ userId, pathname }: { userId: number; pathname: string }) {
  const [balance, setBalance] = useState<number>();

  useEffect(() => {
    let useFetchedBalance = true;
    const onBalanceUpdate = (event: Event) => {
      const { userId: ownerId, balance } = (event as PointsBalanceUpdate).detail;
      if (ownerId !== userId) return;
      useFetchedBalance = false;
      setBalance(balance);
    };
    window.addEventListener(POINTS_BALANCE_UPDATED, onBalanceUpdate);
    void getMyPoints().then((points) => {
      if (useFetchedBalance) setBalance(points.balance);
    }).catch(() => {
      if (useFetchedBalance) setBalance(undefined);
    });
    return () => {
      useFetchedBalance = false;
      window.removeEventListener(POINTS_BALANCE_UPDATED, onBalanceUpdate);
    };
  }, [pathname, userId]);

  return balance === undefined ? null : (
    <span className="mr-3.5 whitespace-nowrap font-bold tabular-nums text-[#0a0a0a] dark:text-white">
      {balance.toLocaleString('ko-KR')}P
    </span>
  );
}

export default function Layout({ children }: { children: React.ReactNode }) {
  const { user, isAdmin } = useAuthStore();
  const { logout } = useAuth();
  const location = useLocation();
  const [menuOpen, setMenuOpen] = useState(false);
  const { isDark, toggle } = useTheme();
  const [userMenuOpen, setUserMenuOpen] = useState(false);
  const userMenuRef = useRef<HTMLDivElement>(null);
  const userMenuId = useId();
  // A session can end outside this menu (token refresh failure). Close it in the same render so
  // the outside-click listener is removed before the menu's ref goes away.
  if (!user && userMenuOpen) setUserMenuOpen(false);

  useEffect(() => {
    if (!userMenuOpen) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') setUserMenuOpen(false); };
    // mousedown closes before a pointer press lands; click covers keyboard activation outside the menu.
    const onOutside = (e: Event) => {
      const menu = userMenuRef.current;
      if (menu && !menu.contains(e.target as Node)) setUserMenuOpen(false);
    };
    document.addEventListener('keydown', onKey);
    document.addEventListener('mousedown', onOutside);
    document.addEventListener('click', onOutside);
    return () => {
      document.removeEventListener('keydown', onKey);
      document.removeEventListener('mousedown', onOutside);
      document.removeEventListener('click', onOutside);
    };
  }, [userMenuOpen]);

  const mainLinks = [
    { to: '/concerts', label: '콘서트' },
    { to: '/', label: '티켓팅 연습' },
  ];
  // UIR-02 order: bookings, mypage, pet, inquiry, admin
  const userLinks = user ? [
    { to: '/bookings', label: '예매내역' },
    { to: '/mypage', label: '마이페이지' },
    { to: '/pet', label: '내 펫' },
    ...(features.inquiry ? [{ to: '/inquiry', label: '문의' }] : []),
    ...(isAdmin && features.adminDashboard ? [{ to: '/admin', label: '관리자' }] : []),
  ] : [];

  const currentPage = (to: string) => {
    if (location.pathname === to) return 'page';
    if (to === '/') {
      if (['/practice', '/real'].some((base) => location.pathname === base || location.pathname.startsWith(`${base}/`))) return 'location';
    } else if (to !== '/concerts' && location.pathname.startsWith(to)) {
      return 'location';
    }
  };

  return (
    <div className="min-h-screen bg-white dark:bg-[#0a0a0b] text-[#0a0a0a] dark:text-[#f5f5f7] transition-colors duration-200">
      {/* Header */}
      <header className="sticky top-0 z-50 border-b border-[#e0e0e0] bg-white font-logo dark:border-[#2a2a2e] dark:bg-[#0a0a0b] transition-colors duration-200">
        <div className="mx-auto max-w-7xl px-4 lg:px-8">
          <div className="flex min-h-[67px] items-center justify-between gap-2 py-2 md:grid md:grid-cols-[auto_1fr_auto] md:gap-4 lg:grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)]">
            {/* Logo */}
            <Link to="/" aria-label="IGoTTicket 홈" className="flex min-h-11 shrink-0 flex-col justify-center leading-none md:justify-self-start">
              <span className="text-[22px] font-extrabold tracking-[-0.5px] text-[#0a0a0a] dark:text-white">
                IGoT<span className="text-[#e8003d] dark:text-[#ff2d55]">T</span>
              </span>
              <span className="self-end text-[11px] tracking-[2px] text-[#6b6b70] dark:text-[#8e8e93]">icket</span>
            </Link>

            {/* Desktop Nav */}
            <nav aria-label="주 메뉴" className="hidden items-center gap-7 md:flex md:justify-self-center">
              {mainLinks.map((link) => (
                <Link
                  key={link.to}
                  to={link.to}
                  aria-current={currentPage(link.to)}
                  className={`flex min-h-11 min-w-11 items-center justify-center whitespace-nowrap border-b-2 text-[15px] transition-colors duration-150 ${
                    currentPage(link.to)
                      ? 'font-bold text-[#e8003d] dark:text-[#ff2d55] border-[#e8003d] dark:border-[#ff2d55]'
                      : 'font-medium text-[#666666] dark:text-[#8e8e93] border-transparent hover:text-[#0a0a0a] dark:hover:text-white'
                  }`}
                >
                  {link.label}
                </Link>
              ))}
            </nav>

            <div role="group" aria-label="헤더 도구" className="flex items-center gap-1 md:justify-self-end md:gap-3.5">
              <ServerClock />
              {/* Auth + Theme */}
              <div className="hidden items-center gap-3.5 text-sm md:flex">
                {user ? (
                  <div ref={userMenuRef} className="relative">
                    <button
                      onClick={() => setUserMenuOpen(!userMenuOpen)}
                      aria-label={`${user.name}님`}
                      aria-expanded={userMenuOpen}
                      aria-controls={userMenuId}
                      className="flex min-h-11 min-w-11 items-center px-1 whitespace-nowrap text-[#666666] dark:text-[#8e8e93] hover:text-[#0a0a0a] dark:hover:text-white transition-colors"
                    >
                      <UserPointsBalance key={user.id} userId={user.id} pathname={location.pathname} />
                      <span className="max-w-24 truncate font-bold text-[#0a0a0a] dark:text-white">{user.name}</span>님
                      <svg aria-hidden="true" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor"
                        strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"
                        className={`ml-1 inline-block align-middle transition-transform ${userMenuOpen ? 'rotate-180' : ''}`}>
                        <path d="M6 9l6 6 6-6" />
                      </svg>
                    </button>
                    {userMenuOpen && (
                      <div
                        id={userMenuId}
                        className="absolute right-0 mt-2 w-40 border border-[#e0e0e0] dark:border-[#2a2a2e] bg-white dark:bg-[#0a0a0b] py-1 shadow-lg"
                      >
                        {userLinks.map((link) => (
                          <Link
                            key={link.to}
                            to={link.to}
                            onClick={() => setUserMenuOpen(false)}
                            className="flex min-h-11 items-center px-4 text-[13px] text-[#666666] dark:text-[#8e8e93] hover:text-[#0a0a0a] dark:hover:text-white transition-colors"
                          >
                            {link.label}
                          </Link>
                        ))}
                        <div className="my-1 border-t border-[#e0e0e0] dark:border-[#2a2a2e]" />
                        <button
                          onClick={() => { setUserMenuOpen(false); logout(); }}
                          className="min-h-11 w-full px-4 text-left text-[13px] text-[#666666] dark:text-[#8e8e93] hover:text-[#0a0a0a] dark:hover:text-white transition-colors"
                        >
                          로그아웃
                        </button>
                      </div>
                    )}
                  </div>
                ) : (
                  <>
                    <Link
                      to="/login"
                      className="flex min-h-11 min-w-11 items-center justify-center whitespace-nowrap text-[#666666] dark:text-[#8e8e93] hover:text-[#0a0a0a] dark:hover:text-white transition-colors"
                    >
                      로그인
                    </Link>
                    <Link
                      to="/signup"
                      className="flex min-h-11 items-center whitespace-nowrap px-4 font-bold bg-[#e8003d] dark:bg-[#ff2d55] text-white hover:bg-[#c20033] dark:hover:bg-[#e8003d] transition-colors"
                    >
                      회원가입
                    </Link>
                  </>
                )}
                <button
                  onClick={toggle}
                  aria-label={isDark ? '라이트 모드로 전환' : '다크 모드로 전환'}
                  className="grid size-11 place-items-center text-[#666666] dark:text-[#8e8e93] hover:text-[#0a0a0a] dark:hover:text-white transition-colors"
                >
                  {isDark ? <SunIcon /> : <MoonIcon />}
                </button>
              </div>

              {/* Mobile */}
              <div className="flex items-center md:hidden">
                <button
                  onClick={toggle}
                  aria-label={isDark ? '라이트 모드로 전환' : '다크 모드로 전환'}
                  className="grid size-11 place-items-center text-[#666666] dark:text-[#8e8e93] hover:text-[#0a0a0a] dark:hover:text-white transition-colors"
                >
                  {isDark ? <SunIcon /> : <MoonIcon />}
                </button>
                <button
                  onClick={() => setMenuOpen(!menuOpen)}
                  aria-label="전체 메뉴"
                  aria-expanded={menuOpen}
                  className="grid size-11 place-items-center text-[#666666] dark:text-[#8e8e93] hover:text-[#0a0a0a] dark:hover:text-white transition-colors"
                >
                  <div aria-hidden="true" className="w-5 h-4 flex flex-col justify-between">
                    <span className={`block h-0.5 bg-current transition-all duration-200 ${menuOpen ? 'rotate-45 translate-y-1.5' : ''}`} />
                    <span className={`block h-0.5 bg-current transition-all duration-200 ${menuOpen ? 'opacity-0' : ''}`} />
                    <span className={`block h-0.5 bg-current transition-all duration-200 ${menuOpen ? '-rotate-45 -translate-y-1.5' : ''}`} />
                  </div>
                </button>
              </div>
            </div>
          </div>
        </div>

        {/* Mobile menu */}
        {menuOpen && (
          <nav aria-label="모바일 메뉴" className="md:hidden border-t border-[#e0e0e0] dark:border-[#2a2a2e] bg-white dark:bg-[#0a0a0b] px-4 py-4 space-y-0.5">
            {[...mainLinks, ...userLinks].map((link) => (
              <Link
                key={link.to}
                to={link.to}
                onClick={() => setMenuOpen(false)}
                aria-current={currentPage(link.to)}
                className={`flex min-h-11 items-center px-2 text-sm transition-colors ${
                  currentPage(link.to)
                    ? 'font-bold text-[#e8003d] dark:text-[#ff2d55]'
                    : 'font-medium text-[#666666] dark:text-[#8e8e93] hover:text-[#0a0a0a] dark:hover:text-white'
                }`}
              >
                {link.label}
              </Link>
            ))}
            <div className="pt-3 border-t border-[#e0e0e0] dark:border-[#2a2a2e] mt-2 space-y-1">
              {user ? (
                <button
                  onClick={() => { setMenuOpen(false); logout(); }}
                  className="min-h-11 w-full px-2 text-left text-sm text-[#666666] dark:text-[#8e8e93] hover:text-[#0a0a0a] dark:hover:text-white transition-colors"
                >
                  로그아웃
                </button>
              ) : (
                <>
                  <Link
                    to="/login"
                    onClick={() => setMenuOpen(false)}
                    className="flex min-h-11 items-center px-2 text-sm text-[#666666] dark:text-[#8e8e93] hover:text-[#0a0a0a] dark:hover:text-white transition-colors"
                  >
                    로그인
                  </Link>
                  <Link
                    to="/signup"
                    onClick={() => setMenuOpen(false)}
                    className="mt-1 flex min-h-11 items-center justify-center px-4 text-sm font-bold bg-[#e8003d] text-white hover:bg-[#c20033] transition-colors"
                  >
                    회원가입
                  </Link>
                </>
              )}
            </div>
          </nav>
        )}
      </header>

      <main>{children}</main>

      <footer className="border-t border-[#e0e0e0] dark:border-[#2a2a2e] mt-20 py-10 bg-white dark:bg-[#0a0a0b] transition-colors">
        <div className="mx-auto max-w-7xl px-4 sm:px-6">
          <div className="flex flex-col sm:flex-row items-start justify-between gap-8">
            <div>
              <div className="flex items-start leading-none">
                <span className="font-logo text-[15px] font-black tracking-tighter text-[#0a0a0a] dark:text-[#f5f5f7] leading-none">
                  IGoT
                </span>
                <div className="flex flex-col items-start leading-none">
                  <span className="font-logo text-[15px] font-black tracking-tighter text-[#e8003d] dark:text-[#ff2d55] leading-none">
                    T
                  </span>
                  <span className="font-logo text-[7px] font-bold tracking-[0.15em] text-[#8e8e93] leading-none mt-0.5">
                    icket
                  </span>
                </div>
              </div>
              <p className="text-xs text-[#8e8e93] mt-2 leading-relaxed">
                학습/포트폴리오용 프로젝트<br />실제 결제 처리 없음
              </p>
            </div>
            <div className="text-xs text-[#8e8e93] space-y-1">
              <p className="font-semibold text-[#0a0a0a] dark:text-[#f5f5f7]">고객센터 운영시간</p>
              <p>평일 09:00 — 18:00</p>
            </div>
          </div>
        </div>
      </footer>
    </div>
  );
}
