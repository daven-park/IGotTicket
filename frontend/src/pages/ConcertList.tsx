import { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { Concert } from '../types/concert';
import { getConcerts, deleteConcert } from '../api/concert';
import { useAuthStore } from '../store/authStore';

const GRADIENT_PALETTES = [
  'from-rose-900 via-pink-900 to-purple-900',
  'from-blue-900 via-indigo-900 to-violet-900',
  'from-emerald-900 via-teal-900 to-cyan-900',
  'from-amber-900 via-orange-900 to-red-900',
  'from-violet-900 via-purple-900 to-fuchsia-900',
  'from-sky-900 via-blue-900 to-indigo-900',
  'from-orange-900 via-amber-900 to-yellow-900',
  'from-teal-900 via-emerald-900 to-green-900',
  'from-pink-900 via-rose-900 to-red-900',
  'from-indigo-900 via-violet-900 to-purple-900',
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
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-zinc-700 text-zinc-400 text-xs font-semibold">
        매진
      </span>
    );
  }
  if (status === 'ENDED') {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-zinc-800 text-zinc-500 text-xs font-semibold">
        종료
      </span>
    );
  }
  if (availableSeats < 200) {
    return (
      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-red-500/20 text-red-400 text-xs font-semibold">
        마감임박
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-green-500/20 text-green-400 text-xs font-semibold">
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
    <div className="mx-auto max-w-7xl px-4 sm:px-6 py-12">
      {/* Hero header */}
      <div className="mb-12 flex items-start justify-between gap-4">
        <div>
          <h1 className="font-display text-5xl sm:text-6xl font-bold text-white mb-4 leading-tight">
            지금 예매 가능한<br />
            <span className="text-amber-400">콘서트</span>
          </h1>
          <p className="text-zinc-500 text-lg">
            원하는 공연을 찾아 바로 예매하세요
          </p>
        </div>
        {isAdmin && (
          <button
            onClick={() => navigate('/admin/concerts/new')}
            className="flex-shrink-0 flex items-center gap-2 px-4 py-2.5 rounded-xl bg-amber-500 text-black text-sm font-bold hover:bg-amber-400 transition-all"
          >
            <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
            </svg>
            콘서트 등록
          </button>
        )}
      </div>

      {/* Search bar */}
      <div className="mb-10">
        <div className="relative max-w-lg">
          <svg
            className="absolute left-4 top-1/2 -translate-y-1/2 w-5 h-5 text-zinc-500"
            fill="none"
            stroke="currentColor"
            viewBox="0 0 24 24"
          >
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 21l-4.35-4.35M17 11A6 6 0 1 1 5 11a6 6 0 0 1 12 0z" />
          </svg>
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="아티스트, 공연명, 장소 검색..."
            className="w-full bg-zinc-900 border border-zinc-700 rounded-2xl pl-12 pr-4 py-3.5 text-sm text-white placeholder-zinc-600 focus:outline-none focus:border-amber-500 focus:ring-1 focus:ring-amber-500/30 transition-all duration-200"
          />
          {search && (
            <button
              onClick={() => setSearch('')}
              className="absolute right-4 top-1/2 -translate-y-1/2 text-zinc-500 hover:text-white transition-colors"
            >
              <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
              </svg>
            </button>
          )}
        </div>
      </div>

      {/* Results count */}
      <div className="mb-6 flex items-center justify-between">
        <p className="text-sm text-zinc-500">
          {loading ? '검색 중...' : `총 ${concerts.length}개의 공연`}
        </p>
      </div>

      {/* Grid */}
      {error ? (
        <div className="flex flex-col items-center justify-center py-32 text-center">
          <div className="text-5xl mb-4">⚠️</div>
          <p className="text-lg text-zinc-400 font-medium mb-2">{error}</p>
          <button
            onClick={fetchConcerts}
            className="mt-4 px-4 py-2 text-sm text-amber-400 border border-amber-400/30 rounded-xl hover:bg-amber-400/10 transition-colors"
          >
            다시 시도
          </button>
        </div>
      ) : loading ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-5">
          {Array.from({ length: 8 }).map((_, i) => (
            <div key={i} className="bg-zinc-900 border border-zinc-800 rounded-2xl overflow-hidden animate-pulse">
              <div className="h-48 bg-zinc-800" />
              <div className="p-5 space-y-3">
                <div className="h-4 bg-zinc-800 rounded w-3/4" />
                <div className="h-3 bg-zinc-800 rounded w-1/2" />
                <div className="h-3 bg-zinc-800 rounded w-2/3" />
              </div>
            </div>
          ))}
        </div>
      ) : concerts.length === 0 ? (
        <div className="flex flex-col items-center justify-center py-32 text-center">
          <div className="text-6xl mb-4">🎵</div>
          <p className="text-xl text-zinc-400 font-medium mb-2">검색 결과가 없습니다</p>
          <p className="text-sm text-zinc-600">다른 키워드로 검색해보세요</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-5">
          {concerts.map((concert, idx) => {
            const isDisabled = concert.status === 'SOLD_OUT' || concert.status === 'ENDED';
            return (
              <div
                key={concert.id}
                className="group relative bg-zinc-900 border border-zinc-800 rounded-2xl overflow-hidden hover:border-zinc-600 hover:shadow-2xl hover:shadow-black/50 transition-all duration-300"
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
                  <div className={`relative h-48 bg-gradient-to-br ${GRADIENT_PALETTES[idx % GRADIENT_PALETTES.length]} overflow-hidden`}>
                    <div className="absolute inset-0 flex items-center justify-center">
                      <span className="text-6xl opacity-20 group-hover:opacity-30 transition-opacity duration-300">🎤</span>
                    </div>
                    <div className="absolute inset-0 bg-black/20 group-hover:bg-black/10 transition-colors duration-300" />
                    {/* Status badge */}
                    <div className="absolute top-3 right-3">
                      <StatusBadge status={concert.status} availableSeats={concert.availableSeats} />
                    </div>
                    {/* Artist */}
                    <div className="absolute bottom-3 left-3">
                      <span className="font-display text-xs text-white/60 font-bold tracking-widest uppercase">
                        {concert.artist}
                      </span>
                    </div>
                  </div>

                  {/* Content */}
                  <div className="p-5">
                    <h3 className="font-bold text-white text-sm leading-snug mb-3 group-hover:text-amber-400 transition-colors duration-200 line-clamp-2">
                      {concert.title}
                    </h3>
                    <div className="space-y-1.5 text-xs text-zinc-500">
                      <div className="flex items-center gap-2">
                        <svg className="w-3.5 h-3.5 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 7V3m8 4V3m-9 8h10M5 21h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z" />
                        </svg>
                        <span>{formatDate(concert.concertDate)}</span>
                      </div>
                      <div className="flex items-center gap-2">
                        <svg className="w-3.5 h-3.5 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z" />
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 11a3 3 0 11-6 0 3 3 0 016 0z" />
                        </svg>
                        <span className="truncate">{concert.venue}</span>
                      </div>
                    </div>
                    <div className="mt-4 flex items-center justify-between">
                      <span className="text-amber-400 font-bold text-sm">
                        {formatPrice(concert.price)}
                      </span>
                      {concert.status === 'AVAILABLE' && (
                        <span className="text-xs text-zinc-600">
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
                      className="flex-1 py-1.5 rounded-lg bg-zinc-800 border border-zinc-700 text-xs text-zinc-300 font-semibold hover:border-amber-500 hover:text-amber-400 transition-all"
                    >
                      수정
                    </button>
                    <button
                      onClick={(e) => handleDelete(e, concert)}
                      disabled={deletingId === concert.id}
                      className="flex-1 py-1.5 rounded-lg bg-zinc-800 border border-zinc-700 text-xs text-zinc-300 font-semibold hover:border-red-500 hover:text-red-400 disabled:opacity-50 transition-all"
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
  );
}
