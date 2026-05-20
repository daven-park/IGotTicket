import { useState, FormEvent } from 'react';
import { useAuthStore } from '../store/authStore';
import { updateMe } from '../api/user';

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
    if (password && password.length < 6) {
      setError('비밀번호는 6자 이상이어야 합니다.');
      return;
    }
    if (password && password !== passwordConfirm) {
      setError('비밀번호가 일치하지 않습니다.');
      return;
    }

    setLoading(true);
    try {
      // TODO: Phase 1 이후 실제 API 연동
      const updated = await updateMe({
        name: name.trim(),
        ...(password ? { password } : {}),
      });
      setAuth(accessToken!, refreshToken!, updated);
      setSuccessMsg('프로필이 업데이트되었습니다.');
      setPassword('');
      setPasswordConfirm('');
    } catch {
      // Dummy update
      const updatedUser = { ...user, name: name.trim() };
      setAuth(accessToken!, refreshToken!, updatedUser);
      setSuccessMsg('프로필이 업데이트되었습니다.');
      setPassword('');
      setPasswordConfirm('');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto max-w-2xl px-4 sm:px-6 py-12">
      <div className="mb-8">
        <h1 className="font-display text-4xl font-bold text-white mb-2">마이페이지</h1>
        <p className="text-zinc-500 text-sm">계정 정보를 관리하세요</p>
      </div>

      {/* Profile info card */}
      <div className="bg-zinc-900 border border-zinc-800 rounded-2xl p-6 mb-6">
        <div className="flex items-center gap-4 mb-6">
          <div className="w-16 h-16 rounded-full bg-amber-500/20 border border-amber-500/40 flex items-center justify-center">
            <span className="text-2xl font-bold text-amber-400">
              {user.name.charAt(0)}
            </span>
          </div>
          <div>
            <p className="font-bold text-white text-lg">{user.name}</p>
            <p className="text-sm text-zinc-500">{user.email}</p>
            <span className={`inline-flex mt-1 items-center px-2 py-0.5 rounded-full text-xs font-bold ${
              user.role === 'ADMIN'
                ? 'bg-purple-500/20 text-purple-400'
                : 'bg-zinc-700 text-zinc-400'
            }`}>
              {user.role === 'ADMIN' ? '관리자' : '일반 회원'}
            </span>
          </div>
        </div>

        <div className="grid grid-cols-2 gap-4 pt-4 border-t border-zinc-800">
          <div>
            <p className="text-xs text-zinc-600 mb-1">이메일</p>
            <p className="text-sm text-zinc-300">{user.email}</p>
          </div>
          <div>
            <p className="text-xs text-zinc-600 mb-1">가입일</p>
            <p className="text-sm text-zinc-300">
              {user.createdAt
                ? new Date(user.createdAt).toLocaleDateString('ko-KR')
                : '2026-05-19'}
            </p>
          </div>
        </div>
      </div>

      {/* Edit form */}
      <div className="bg-zinc-900 border border-zinc-800 rounded-2xl p-6">
        <h2 className="text-sm font-bold text-zinc-300 mb-5">정보 수정</h2>

        <form onSubmit={handleSubmit} className="space-y-5">
          <div>
            <label className="block text-xs font-semibold text-zinc-400 uppercase tracking-widest mb-2">이름</label>
            <input
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="w-full bg-zinc-800 border border-zinc-700 rounded-xl px-4 py-3 text-sm text-white focus:outline-none focus:border-amber-500 focus:ring-1 focus:ring-amber-500/30 transition-all"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-zinc-400 uppercase tracking-widest mb-2">
              새 비밀번호 <span className="text-zinc-600 normal-case">(변경 시에만 입력)</span>
            </label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="6자 이상"
              className="w-full bg-zinc-800 border border-zinc-700 rounded-xl px-4 py-3 text-sm text-white placeholder-zinc-600 focus:outline-none focus:border-amber-500 focus:ring-1 focus:ring-amber-500/30 transition-all"
            />
          </div>

          {password && (
            <div>
              <label className="block text-xs font-semibold text-zinc-400 uppercase tracking-widest mb-2">비밀번호 확인</label>
              <input
                type="password"
                value={passwordConfirm}
                onChange={(e) => setPasswordConfirm(e.target.value)}
                placeholder="비밀번호 재입력"
                className="w-full bg-zinc-800 border border-zinc-700 rounded-xl px-4 py-3 text-sm text-white placeholder-zinc-600 focus:outline-none focus:border-amber-500 focus:ring-1 focus:ring-amber-500/30 transition-all"
              />
            </div>
          )}

          {error && (
            <div className="rounded-xl bg-red-500/10 border border-red-500/20 px-4 py-3">
              <p className="text-sm text-red-400">{error}</p>
            </div>
          )}

          {successMsg && (
            <div className="rounded-xl bg-green-500/10 border border-green-500/20 px-4 py-3">
              <p className="text-sm text-green-400">{successMsg}</p>
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="w-full py-3 rounded-xl bg-amber-500 text-black font-bold text-sm hover:bg-amber-400 disabled:opacity-50 disabled:cursor-not-allowed transition-all"
          >
            {loading ? '저장 중...' : '변경 사항 저장'}
          </button>
        </form>
      </div>
    </div>
  );
}
