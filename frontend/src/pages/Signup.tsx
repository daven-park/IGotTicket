import { useState, FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../hooks/useAuth';
import { passwordValidationError } from '../features/auth/validation';

export default function Signup() {
  const { signup, loading, error } = useAuth();

  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [passwordConfirm, setPasswordConfirm] = useState('');
  const [validationError, setValidationError] = useState('');

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setValidationError('');

    if (name.trim().length < 2) {
      setValidationError('이름은 2자 이상이어야 합니다.');
      return;
    }
    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    if (!emailRegex.test(email)) {
      setValidationError('올바른 이메일 형식을 입력해주세요.');
      return;
    }
    const passwordError = passwordValidationError(password);
    if (passwordError) {
      setValidationError(passwordError);
      return;
    }
    if (password !== passwordConfirm) {
      setValidationError('비밀번호가 일치하지 않습니다.');
      return;
    }

    await signup({ name: name.trim(), email, password });
  };

  const displayError = validationError || error;

  return (
    <div className="min-h-[calc(100vh-4rem)] flex items-center justify-center px-4 py-16 bg-white dark:bg-[#0a0a0b]">
      <div className="w-full max-w-sm">
        <div className="mb-8">
          <p className="text-[11px] font-bold tracking-[0.2em] text-[#e8003d] dark:text-[#ff2d55] uppercase mb-3">
            IGoTT icket
          </p>
          <h1 className="font-display text-3xl font-bold text-[#0a0a0a] dark:text-white mb-1.5">회원가입</h1>
          <p className="text-sm text-[#8e8e93]">콘서트 티켓을 예매하려면 계정이 필요합니다</p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-5">
          {[
            { label: '이름', type: 'text', value: name, setter: setName, placeholder: '홍길동' },
            { label: '이메일', type: 'email', value: email, setter: setEmail, placeholder: 'user@example.com' },
            { label: '비밀번호', type: 'password', value: password, setter: setPassword, placeholder: '8~100자' },
            { label: '비밀번호 확인', type: 'password', value: passwordConfirm, setter: setPasswordConfirm, placeholder: '비밀번호 재입력' },
          ].map(({ label, type, value, setter, placeholder }) => (
            <div key={label}>
              <label className="block text-[10px] font-bold text-[#8e8e93] uppercase tracking-[0.15em] mb-2">
                {label}
              </label>
              <input
                type={type}
                value={value}
                onChange={(e) => setter(e.target.value)}
                placeholder={placeholder}
                required
                className="w-full border-b border-[#e0e0e0] dark:border-[#2a2a2e] bg-transparent px-0 py-2.5 text-sm text-[#0a0a0a] dark:text-white placeholder-[#c8c8c8] dark:placeholder-[#5a5a5e] focus:outline-none focus:border-[#e8003d] dark:focus:border-[#ff2d55] transition-colors"
              />
            </div>
          ))}

          {displayError && (
            <div className="border-l-2 border-[#e8003d] pl-3 py-1">
              <p className="text-xs text-[#e8003d] dark:text-[#ff2d55]">{displayError}</p>
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="w-full py-3 bg-[#e8003d] dark:bg-[#ff2d55] text-white font-bold text-sm hover:bg-[#c20033] dark:hover:bg-[#e8003d] disabled:opacity-50 disabled:cursor-not-allowed transition-colors mt-2"
          >
            {loading ? '처리 중...' : '가입하기'}
          </button>
        </form>

        <div className="mt-6 pt-6 border-t border-[#e0e0e0] dark:border-[#2a2a2e]">
          <p className="text-sm text-[#8e8e93] text-center">
            이미 계정이 있으신가요?{' '}
            <Link to="/login" className="text-[#0a0a0a] dark:text-white font-semibold hover:text-[#e8003d] dark:hover:text-[#ff2d55] transition-colors">
              로그인
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
