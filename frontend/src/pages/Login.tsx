import { useState, FormEvent } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { useAuth } from '../hooks/useAuth';

export default function Login() {
  const { login, loading, error, retryAfterSeconds } = useAuth();
  const location = useLocation();
  const returnLocation = (location.state as { from?: { pathname: string; search?: string } })?.from;
  const from = returnLocation ? `${returnLocation.pathname}${returnLocation.search ?? ''}` : '/';

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [validationError, setValidationError] = useState('');

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setValidationError('');

    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    if (!emailRegex.test(email)) {
      setValidationError('올바른 이메일 형식을 입력해주세요.');
      return;
    }
    if (password.length < 6) {
      setValidationError('비밀번호는 6자 이상이어야 합니다.');
      return;
    }

    await login({ email, password }, from);
  };

  const displayError = validationError || error;

  return (
    <div className="min-h-[calc(100vh-4rem)] flex items-center justify-center px-4 py-16 bg-white dark:bg-[#0a0a0b]">
      <div className="w-full max-w-sm">
        <div className="mb-8">
          <p className="text-[11px] font-bold tracking-[0.2em] text-[#e8003d] dark:text-[#ff2d55] uppercase mb-3">
            IGoTT icket
          </p>
          <h1 className="font-display text-3xl font-bold text-[#0a0a0a] dark:text-white mb-1.5">로그인</h1>
          <p className="text-sm text-[#8e8e93]">계정에 로그인하세요</p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-5">
          <div>
            <label htmlFor="login-email" className="block text-[10px] font-bold text-[#8e8e93] uppercase tracking-[0.15em] mb-2">
              이메일
            </label>
            <input
              id="login-email" type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="user@example.com"
              required
              className="w-full border-b border-[#e0e0e0] dark:border-[#2a2a2e] bg-transparent px-0 py-2.5 text-sm text-[#0a0a0a] dark:text-white placeholder-[#c8c8c8] dark:placeholder-[#5a5a5e] focus:outline-none focus:border-[#e8003d] dark:focus:border-[#ff2d55] transition-colors"
            />
          </div>

          <div>
            <label htmlFor="login-password" className="block text-[10px] font-bold text-[#8e8e93] uppercase tracking-[0.15em] mb-2">
              비밀번호
            </label>
            <input
              id="login-password" type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="6자 이상"
              required
              className="w-full border-b border-[#e0e0e0] dark:border-[#2a2a2e] bg-transparent px-0 py-2.5 text-sm text-[#0a0a0a] dark:text-white placeholder-[#c8c8c8] dark:placeholder-[#5a5a5e] focus:outline-none focus:border-[#e8003d] dark:focus:border-[#ff2d55] transition-colors"
            />
          </div>

          {displayError && (
            <div className="border-l-2 border-[#e8003d] pl-3 py-1">
              <p className="text-xs text-[#e8003d] dark:text-[#ff2d55]">{displayError}</p>
            </div>
          )}

          <button
            type="submit"
            disabled={loading || retryAfterSeconds > 0}
            className="w-full py-3 bg-[#e8003d] dark:bg-[#ff2d55] text-white font-bold text-sm hover:bg-[#c20033] dark:hover:bg-[#e8003d] disabled:opacity-50 disabled:cursor-not-allowed transition-colors mt-2"
          >
            {loading
              ? '로그인 중...'
              : retryAfterSeconds > 0
                ? `${retryAfterSeconds}초 후 다시 시도`
                : '로그인'}
          </button>
        </form>

        <div className="mt-6 pt-6 border-t border-[#e0e0e0] dark:border-[#2a2a2e]">
          <p className="text-sm text-[#8e8e93] text-center">
            계정이 없으신가요?{' '}
            <Link to="/signup" className="text-[#0a0a0a] dark:text-white font-semibold hover:text-[#e8003d] dark:hover:text-[#ff2d55] transition-colors">
              회원가입
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
