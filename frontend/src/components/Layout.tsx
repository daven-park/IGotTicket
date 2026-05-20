import { useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { useAuthStore } from '../store/authStore';
import { useAuth } from '../hooks/useAuth';

export default function Layout({ children }: { children: React.ReactNode }) {
  const { user, isAdmin } = useAuthStore();
  const { logout } = useAuth();
  const location = useLocation();
  const [menuOpen, setMenuOpen] = useState(false);

  const navLinks = [
    { to: '/', label: '콘서트' },
    ...(user ? [
      { to: '/bookings', label: '예매내역' },
      { to: '/inquiry', label: '문의' },
      { to: '/mypage', label: '마이페이지' },
    ] : []),
    ...(isAdmin ? [{ to: '/admin', label: '관리자' }] : []),
  ];

  const isActive = (to: string) =>
    to === '/' ? location.pathname === '/' : location.pathname.startsWith(to);

  return (
    <div className="min-h-screen bg-[#0a0a0f] text-zinc-100">
      {/* Header */}
      <header className="sticky top-0 z-50 border-b border-zinc-800/60 bg-[#0a0a0f]/90 backdrop-blur-md">
        <div className="mx-auto max-w-7xl px-4 sm:px-6">
          <div className="flex h-16 items-center justify-between">
            {/* Logo */}
            <Link to="/" className="flex items-center gap-2 group">
              <span className="font-display text-xl font-bold tracking-tight text-white group-hover:text-amber-400 transition-colors duration-200">
                TICKET<span className="text-amber-400">VAULT</span>
              </span>
            </Link>

            {/* Desktop Nav */}
            <nav className="hidden md:flex items-center gap-1">
              {navLinks.map((link) => (
                <Link
                  key={link.to}
                  to={link.to}
                  className={`px-4 py-2 rounded-lg text-sm font-medium transition-all duration-200 ${
                    isActive(link.to)
                      ? 'text-amber-400 bg-amber-400/10'
                      : 'text-zinc-400 hover:text-white hover:bg-zinc-800'
                  }`}
                >
                  {link.label}
                </Link>
              ))}
            </nav>

            {/* Auth buttons */}
            <div className="hidden md:flex items-center gap-3">
              {user ? (
                <div className="flex items-center gap-3">
                  <span className="text-sm text-zinc-400">
                    <span className="text-white font-medium">{user.name}</span>님
                  </span>
                  <button
                    onClick={logout}
                    className="px-4 py-1.5 text-sm rounded-lg border border-zinc-700 text-zinc-400 hover:border-zinc-500 hover:text-white transition-all duration-200"
                  >
                    로그아웃
                  </button>
                </div>
              ) : (
                <>
                  <Link
                    to="/login"
                    className="px-4 py-1.5 text-sm rounded-lg text-zinc-400 hover:text-white transition-colors duration-200"
                  >
                    로그인
                  </Link>
                  <Link
                    to="/signup"
                    className="px-4 py-1.5 text-sm rounded-lg bg-amber-500 text-black font-semibold hover:bg-amber-400 transition-colors duration-200"
                  >
                    회원가입
                  </Link>
                </>
              )}
            </div>

            {/* Mobile hamburger */}
            <button
              onClick={() => setMenuOpen(!menuOpen)}
              className="md:hidden p-2 rounded-lg text-zinc-400 hover:text-white hover:bg-zinc-800 transition-colors"
            >
              <div className="w-5 h-4 flex flex-col justify-between">
                <span className={`block h-0.5 bg-current transition-all duration-200 ${menuOpen ? 'rotate-45 translate-y-1.5' : ''}`} />
                <span className={`block h-0.5 bg-current transition-all duration-200 ${menuOpen ? 'opacity-0' : ''}`} />
                <span className={`block h-0.5 bg-current transition-all duration-200 ${menuOpen ? '-rotate-45 -translate-y-1.5' : ''}`} />
              </div>
            </button>
          </div>
        </div>

        {/* Mobile menu */}
        {menuOpen && (
          <div className="md:hidden border-t border-zinc-800 bg-[#0a0a0f] px-4 py-3 space-y-1">
            {navLinks.map((link) => (
              <Link
                key={link.to}
                to={link.to}
                onClick={() => setMenuOpen(false)}
                className={`block px-3 py-2 rounded-lg text-sm font-medium transition-colors ${
                  isActive(link.to)
                    ? 'text-amber-400 bg-amber-400/10'
                    : 'text-zinc-400 hover:text-white hover:bg-zinc-800'
                }`}
              >
                {link.label}
              </Link>
            ))}
            <div className="pt-2 border-t border-zinc-800 mt-2">
              {user ? (
                <button
                  onClick={() => { setMenuOpen(false); logout(); }}
                  className="w-full text-left px-3 py-2 rounded-lg text-sm text-zinc-400 hover:text-white hover:bg-zinc-800 transition-colors"
                >
                  로그아웃
                </button>
              ) : (
                <>
                  <Link to="/login" onClick={() => setMenuOpen(false)} className="block px-3 py-2 rounded-lg text-sm text-zinc-400 hover:text-white hover:bg-zinc-800 transition-colors">로그인</Link>
                  <Link to="/signup" onClick={() => setMenuOpen(false)} className="block px-3 py-2 mt-1 rounded-lg text-sm bg-amber-500 text-black font-semibold text-center">회원가입</Link>
                </>
              )}
            </div>
          </div>
        )}
      </header>

      {/* Main content */}
      <main>{children}</main>

      {/* Footer */}
      <footer className="border-t border-zinc-800/60 mt-20 py-8">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 flex flex-col sm:flex-row items-center justify-between gap-4">
          <span className="font-display text-sm font-bold text-zinc-600">
            TICKET<span className="text-amber-600">VAULT</span>
          </span>
          <p className="text-xs text-zinc-600">
            학습/포트폴리오용 프로젝트 — 실제 결제 처리 없음
          </p>
        </div>
      </footer>
    </div>
  );
}
