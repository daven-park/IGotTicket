import { useState, FormEvent } from 'react';
import { useAuthStore } from '../store/authStore';
import { updateMe } from '../api/user';
import { passwordValidationError } from '../features/auth/validation';

export default function MyPage() {
  const { user, setAuth, accessToken, refreshToken } = useAuthStore();
  const [name, setName] = useState(user?.name ?? '');
  const [password, setPassword] = useState('');
  const [passwordConfirm, setPasswordConfirm] = useState('');
  const [loading, setLoading] = useState(false);
  const [successMsg, setSuccessMsg] = useState('');
  const [error, setError] = useState('');

  if (!user) return null;

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError('');
    setSuccessMsg('');

    if (name.trim().length < 2) {
      setError('이름은 2자 이상이어야 합니다.');
      return;
    }
    const passwordError = password ? passwordValidationError(password) : null;
    if (passwordError) {
      setError(passwordError);
      return;
    }
    if (password && password !== passwordConfirm) {
      setError('비밀번호가 일치하지 않습니다.');
      return;
    }
    if (!accessToken || !refreshToken) {
      setError('로그인 세션을 확인할 수 없습니다. 다시 로그인해주세요.');
      return;
    }

    setLoading(true);
    try {
      const updated = await updateMe({
        name: name.trim(),
        ...(password ? { password } : {}),
      });
      setAuth(accessToken, refreshToken, updated);
      setSuccessMsg('프로필이 업데이트되었습니다.');
      setPassword('');
      setPasswordConfirm('');
    } catch {
      setError('프로필 업데이트에 실패했습니다. 잠시 후 다시 시도해주세요.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto max-w-2xl px-4 sm:px-6 py-12">
      <div className="mb-10">
        <p className="text-[11px] font-bold tracking-[0.2em] text-[#e8003d] dark:text-[#ff2d55] uppercase mb-3">
          IGoTT icket
        </p>
        <h1 className="font-display text-4xl font-bold text-[#0a0a0a] dark:text-white mb-1">마이페이지</h1>
        <p className="text-sm text-[#8e8e93]">계정 정보를 관리하세요</p>
      </div>

      {/* Profile card */}
      <div className="border border-[#e0e0e0] dark:border-[#2a2a2e] p-6 mb-6">
        <div className="flex items-center gap-4 mb-6">
          <div className="w-14 h-14 bg-[#0a0a0b] dark:bg-[#1c1c1f] flex items-center justify-center flex-shrink-0">
            <span className="text-xl font-black text-white">
              {user.name.charAt(0)}
            </span>
          </div>
          <div>
            <p className="font-bold text-[#0a0a0a] dark:text-white text-base">{user.name}</p>
            <p className="text-sm text-[#8e8e93]">{user.email}</p>
            <span className={`inline-flex mt-1.5 px-2 py-0.5 text-[10px] font-bold tracking-widest uppercase border ${
              user.role === 'ADMIN'
                ? 'border-[#e8003d] text-[#e8003d] dark:border-[#ff2d55] dark:text-[#ff2d55]'
                : 'border-[#e0e0e0] dark:border-[#2a2a2e] text-[#8e8e93]'
            }`}>
              {user.role === 'ADMIN' ? 'ADMIN' : 'MEMBER'}
            </span>
          </div>
        </div>

        <div className="grid grid-cols-2 gap-4 pt-5 border-t border-[#e0e0e0] dark:border-[#2a2a2e]">
          <div>
            <p className="text-[10px] text-[#8e8e93] font-bold uppercase tracking-widest mb-1.5">이메일</p>
            <p className="text-sm text-[#0a0a0a] dark:text-white">{user.email}</p>
          </div>
          <div>
            <p className="text-[10px] text-[#8e8e93] font-bold uppercase tracking-widest mb-1.5">가입일</p>
            <p className="text-sm text-[#0a0a0a] dark:text-white">
              {user.createdAt
                ? new Date(user.createdAt).toLocaleDateString('ko-KR')
                : '—'}
            </p>
          </div>
        </div>
      </div>

      {/* Edit form */}
      <div className="border border-[#e0e0e0] dark:border-[#2a2a2e] p-6">
        <h2 className="text-[10px] font-bold text-[#8e8e93] uppercase tracking-[0.2em] mb-6">정보 수정</h2>

        <form onSubmit={handleSubmit} className="space-y-5">
          <div>
            <label className="block text-[10px] font-bold text-[#8e8e93] uppercase tracking-[0.15em] mb-2">이름</label>
            <input
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="w-full border-b border-[#e0e0e0] dark:border-[#2a2a2e] bg-transparent px-0 py-2.5 text-sm text-[#0a0a0a] dark:text-white focus:outline-none focus:border-[#e8003d] dark:focus:border-[#ff2d55] transition-colors"
            />
          </div>

          <div>
            <label className="block text-[10px] font-bold text-[#8e8e93] uppercase tracking-[0.15em] mb-2">
              새 비밀번호 <span className="normal-case font-normal">(변경 시에만 입력)</span>
            </label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="8~100자"
              className="w-full border-b border-[#e0e0e0] dark:border-[#2a2a2e] bg-transparent px-0 py-2.5 text-sm text-[#0a0a0a] dark:text-white placeholder-[#c8c8c8] dark:placeholder-[#5a5a5e] focus:outline-none focus:border-[#e8003d] dark:focus:border-[#ff2d55] transition-colors"
            />
          </div>

          {password && (
            <div>
              <label className="block text-[10px] font-bold text-[#8e8e93] uppercase tracking-[0.15em] mb-2">비밀번호 확인</label>
              <input
                type="password"
                value={passwordConfirm}
                onChange={(e) => setPasswordConfirm(e.target.value)}
                placeholder="비밀번호 재입력"
                className="w-full border-b border-[#e0e0e0] dark:border-[#2a2a2e] bg-transparent px-0 py-2.5 text-sm text-[#0a0a0a] dark:text-white placeholder-[#c8c8c8] dark:placeholder-[#5a5a5e] focus:outline-none focus:border-[#e8003d] dark:focus:border-[#ff2d55] transition-colors"
              />
            </div>
          )}

          {error && (
            <div className="border-l-2 border-[#e8003d] pl-3 py-1">
              <p className="text-xs text-[#e8003d] dark:text-[#ff2d55]">{error}</p>
            </div>
          )}

          {successMsg && (
            <div className="border-l-2 border-green-500 pl-3 py-1">
              <p className="text-xs text-green-600 dark:text-green-400">{successMsg}</p>
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="w-full py-3 bg-[#e8003d] dark:bg-[#ff2d55] text-white font-bold text-sm hover:bg-[#c20033] dark:hover:bg-[#e8003d] disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
          >
            {loading ? '저장 중...' : '변경 사항 저장'}
          </button>
        </form>
      </div>
    </div>
  );
}
