import { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { Concert } from '../types/concert';
import { getConcerts, deleteConcert } from '../api/concert';
import { useAuthStore } from '../store/authStore';

const GRADIENT_PALETTES = [
  'from-rose-500 via-pink-500 to-purple-600',
  'from-blue-500 via-indigo-500 to-violet-600',
  'from-emerald-400 via-teal-500 to-cyan-600',
  'from-amber-500 via-orange-500 to-red-500',
  'from-violet-500 via-purple-500 to-fuchsia-600',
  'from-sky-500 via-blue-500 to-indigo-600',
  'from-orange-500 via-amber-400 to-yellow-500',
  'from-teal-500 via-emerald-400 to-green-500',
  'from-pink-500 via-rose-500 to-red-600',
  'from-indigo-500 via-violet-500 to-purple-600',
];

function formatDate(dateStr: string) {
  const d = new Date(dateStr);
  return d.toLocaleDateString('ko-KR', {
    year: 'numeric',
    month: 'long',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

function formatPrice(price: number) {
  return price.toLocaleString('ko-KR') + '원';
}

function StatusBadge({ status, availableSeats }: { status: Concert['status']; availableSeats: number }) {
  if (status === 'SOLD_OUT') {
    return (
      <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-zinc-100 dark:bg-zinc-700 text-zinc-500 dark:text-zinc-400 text-xs font-semibold">
        매진
      </span>
    );
  }
  if (status === 'ENDED') {
    return (
      <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-zinc-100 dark:bg-zinc-800 text-zinc-400 dark:text-zinc-500 text-xs font-semibold">
        종료
      </span>
    );
  }
  if (availableSeats < 200) {
    return (
      <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-orange-100 dark:bg-red-500/20 text-orange-600 dark:text-red-400 text-xs font-semibold">
        마감임박
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-emerald-100 dark:bg-green-500/20 text-emerald-700 dark:text-green-400 text-xs font-semibold">
      예매가능
    </span>
  );
}

export default function ConcertList() {
  const navigate = useNavigate();
  const { isAdmin } = useAuthStore();
  const [search, setSearch] = useState('');
  const [debouncedSearch, setDebouncedSearch] = useState('');
  const [concerts, setConcerts] = useState<Concert[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<number | null>(null);

  // Debounce search input 300ms
  useEffect(() => {
    const timer = setTimeout(() => setDebouncedSearch(search), 300);
    return () => clearTimeout(timer);
  }, [search]);

  const fetchConcerts = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await getConcerts(debouncedSearch || undefined);
      setConcerts(res.content);
    } catch {
      setError('콘서트 목록을 불러오는데 실패했습니다.');
      setConcerts([]);
    } finally {
      setLoading(false);
    }
  }, [debouncedSearch]);

  useEffect(() => {
    fetchConcerts();
  }, [fetchConcerts]);

  const handleDelete = async (e: React.MouseEvent, concert: Concert) => {
    e.stopPropagation();
    if (!window.confirm(`"${concert.title}"을(를) 삭제하시겠습니까?`)) return;
    setDeletingId(concert.id);
    try {
      await deleteConcert(concert.id);
      setConcerts((prev) => prev.filter((c) => c.id !== concert.id));
    } catch {
      alert('삭제에 실패했습니다.');
    } finally {
      setDeletingId(null);
    }
  };

  return (
    <div>
      {/* NOL-style Hero Banner */}
      <div className="relative overflow-hidden bg-gradient-to-r from-indigo-600 via-blue-600 to-violet-700">
        {/* Decorative background elements */}
        <div className="absolute inset-0 opacity-20">
          <div className="absolute top-0 left-1/4 w-64 h-64 bg-white rounded-full blur-3xl" />
          <div className="absolute bottom-0 right-1/4 w-48 h-48 bg-purple-300 rounded-full blur-3xl" />
        </div>
        <div className="relative z-10 mx-auto max-w-7xl px-4 sm:px-6 py-12 sm:py-16">
          <div className="flex items-center justify-between gap-6">
            <div>
              <p className="text-indigo-200 text-sm font-medium mb-2 tracking-wide">🎵 TICKETVAULT</p>
              <h1 className="text-3xl sm:text-4xl font-bold text-white mb-3 leading-tight">
                지금 예매 가능한<br />
                <span className="text-indigo-100">콘서트</span>
              </h1>
              <p className="text-indigo-200 text-base">
                원하는 공연을 찾아 바로 예매하세요
              </p>
            </div>
            <div className="hidden sm:flex flex-col items-center gap-3">
              <span className="text-7xl opacity-80">🎤</span>
            </div>
          </div>
          {/* Search bar — inside hero like NOL */}
          <div className="mt-8 relative max-w-xl">
            <svg
              className="absolute left-4 top-1/2 -translate-y-1/2 w-5 h-5 text-indigo-400"
              fill="none" stroke="currentColor" viewBox="0 0 24 24"
            >
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 21l-4.35-4.35M17 11A6 6 0 1 1 5 11a6 6 0 0 1 12 0z" />
            </svg>
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="아티스트, 공연명, 장소 검색..."
              className="w-full bg-white/95 dark:bg-zinc-900 border-0 rounded-2xl pl-12 pr-10 py-4 text-sm text-zinc-800 dark:text-white placeholder-zinc-400 dark:placeholder-zinc-500 focus:outline-none focus:ring-2 focus:ring-white/60 shadow-lg transition-all duration-200"
            />
            {search && (
              <button
                onClick={() => setSearch('')}
                className="absolute right-4 top-1/2 -translate-y-1/2 text-zinc-400 hover:text-zinc-600 transition-colors"
              >
                <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                </svg>
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Content section */}
      <div className="mx-auto max-w-7xl px-4 sm:px-6 py-10">
        {/* Section header — NOL style */}
        <div className="mb-6 flex items-center justify-between">
          <div>
            <h2 className="text-lg font-bold text-zinc-900 dark:text-white">
              {search ? `"${search}" 검색 결과` : '전체 공연'}
            </h2>
            <p className="text-sm text-zinc-500 dark:text-zinc-400 mt-0.5">
              {loading ? '검색 중...' : `총 ${concerts.length}개의 공연`}
            </p>
          </div>
          {isAdmin && (
            <button
              onClick={() => navigate('/admin/concerts/new')}
              className="flex items-center gap-2 px-4 py-2 rounded-xl bg-indigo-600 text-white text-sm font-bold hover:bg-indigo-500 transition-all shadow-sm"
            >
              <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
              </svg>
              콘서트 등록
            </button>
          )}
        </div>

        {/* Grid */}
        {error ? (
          <div className="flex flex-col items-center justify-center py-32 text-center">
            <div className="text-5xl mb-4">⚠️</div>
            <p className="text-lg text-zinc-500 dark:text-zinc-400 font-medium mb-2">{error}</p>
            <button
              onClick={fetchConcerts}
              className="mt-4 px-5 py-2.5 text-sm text-indigo-600 dark:text-indigo-400 border border-indigo-200 dark:border-indigo-400/30 rounded-xl hover:bg-indigo-50 dark:hover:bg-indigo-400/10 transition-colors"
            >
              다시 시도
            </button>
          </div>
        ) : loading ? (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-5">
            {Array.from({ length: 8 }).map((_, i) => (
              <div key={i} className="bg-white dark:bg-zinc-900 border border-zinc-100 dark:border-zinc-800 rounded-2xl overflow-hidden animate-pulse shadow-sm">
                <div className="h-44 bg-zinc-100 dark:bg-zinc-800" />
                <div className="p-5 space-y-3">
                  <div className="h-4 bg-zinc-100 dark:bg-zinc-800 rounded w-3/4" />
                  <div className="h-3 bg-zinc-100 dark:bg-zinc-800 rounded w-1/2" />
                  <div className="h-3 bg-zinc-100 dark:bg-zinc-800 rounded w-2/3" />
                </div>
              </div>
            ))}
          </div>
        ) : concerts.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-32 text-center">
            <div className="text-6xl mb-4">🎵</div>
            <p className="text-xl text-zinc-500 dark:text-zinc-400 font-medium mb-2">검색 결과가 없습니다</p>
            <p className="text-sm text-zinc-400 dark:text-zinc-600">다른 키워드로 검색해보세요</p>
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-5">
            {concerts.map((concert, idx) => {
              const isDisabled = concert.status === 'SOLD_OUT' || concert.status === 'ENDED';
              return (
                <div
                  key={concert.id}
                  className="group relative bg-white dark:bg-zinc-900 border border-zinc-100 dark:border-zinc-800 rounded-2xl overflow-hidden shadow-sm hover:shadow-lg hover:shadow-indigo-500/10 hover:-translate-y-0.5 transition-all duration-300"
                >
                  {/* Clickable overlay (card navigation) */}
                  <div
                    role="button"
                    tabIndex={0}
                    onClick={() => !isDisabled && navigate(`/concerts/${concert.id}`)}
                    onKeyDown={(e) => e.key === 'Enter' && !isDisabled && navigate(`/concerts/${concert.id}`)}
                    className={`block cursor-pointer ${isDisabled ? 'opacity-60 cursor-not-allowed' : ''}`}
                  >
                    {/* Image area */}
                    <div className={`relative h-44 bg-gradient-to-br ${GRADIENT_PALETTES[idx % GRADIENT_PALETTES.length]} overflow-hidden`}>
                      <div className="absolute inset-0 flex items-center justify-center">
                        <span className="text-6xl opacity-20 group-hover:opacity-30 group-hover:scale-110 transition-all duration-500">🎤</span>
                      </div>
                      <div className="absolute inset-0 bg-gradient-to-t from-black/40 via-transparent to-transparent" />
                      {/* Status badge */}
                      <div className="absolute top-3 right-3">
                        <StatusBadge status={concert.status} availableSeats={concert.availableSeats} />
                      </div>
                      {/* Artist */}
                      <div className="absolute bottom-3 left-3">
                        <span className="text-xs text-white/80 font-semibold tracking-wide">
                          {concert.artist}
                        </span>
                      </div>
                    </div>

                    {/* Content */}
                    <div className="p-4">
                      <h3 className="font-bold text-zinc-900 dark:text-white text-sm leading-snug mb-3 group-hover:text-indigo-600 dark:group-hover:text-indigo-400 transition-colors duration-200 line-clamp-2">
                        {concert.title}
                      </h3>
                      <div className="space-y-1.5 text-xs text-zinc-500 dark:text-zinc-500">
                        <div className="flex items-center gap-2">
                          <svg className="w-3.5 h-3.5 flex-shrink-0 text-zinc-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 7V3m8 4V3m-9 8h10M5 21h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z" />
                          </svg>
                          <span>{formatDate(concert.concertDate)}</span>
                        </div>
                        <div className="flex items-center gap-2">
                          <svg className="w-3.5 h-3.5 flex-shrink-0 text-zinc-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z" />
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 11a3 3 0 11-6 0 3 3 0 016 0z" />
                          </svg>
                          <span className="truncate">{concert.venue}</span>
                        </div>
                      </div>
                      <div className="mt-4 pt-3 border-t border-zinc-100 dark:border-zinc-800 flex items-center justify-between">
                        <span className="text-indigo-600 dark:text-indigo-400 font-bold text-sm">
                          {formatPrice(concert.price)}
                        </span>
                        {concert.status === 'AVAILABLE' && (
                          <span className="text-xs text-zinc-400 dark:text-zinc-600">
                            잔여 {concert.availableSeats.toLocaleString()}석
                          </span>
                        )}
                      </div>
                    </div>
                  </div>

                  {/* Admin actions */}
                  {isAdmin && (
                    <div className="flex gap-1.5 px-4 pb-4">
                      <button
                        onClick={() => navigate(`/admin/concerts/${concert.id}/edit`)}
                        className="flex-1 py-1.5 rounded-lg bg-zinc-50 dark:bg-zinc-800 border border-zinc-200 dark:border-zinc-700 text-xs text-zinc-600 dark:text-zinc-300 font-semibold hover:border-indigo-400 hover:text-indigo-600 dark:hover:border-indigo-500 dark:hover:text-indigo-400 transition-all"
                      >
                        수정
                      </button>
                      <button
                        onClick={(e) => handleDelete(e, concert)}
                        disabled={deletingId === concert.id}
                        className="flex-1 py-1.5 rounded-lg bg-zinc-50 dark:bg-zinc-800 border border-zinc-200 dark:border-zinc-700 text-xs text-zinc-600 dark:text-zinc-300 font-semibold hover:border-red-400 hover:text-red-600 dark:hover:border-red-500 dark:hover:text-red-400 disabled:opacity-50 transition-all"
                      >
                        {deletingId === concert.id ? '삭제 중...' : '삭제'}
                      </button>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
