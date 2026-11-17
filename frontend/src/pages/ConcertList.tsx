import { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { Concert } from '../types/concert';
import { getConcerts, deleteConcert } from '../api/concert';
import { useAuthStore } from '../store/authStore';

// Poster palettes: editorial dark backgrounds with single accent tone
const POSTER_PALETTES = [
  { bg: 'linear-gradient(150deg, #1a1f3a 0%, #2d1a3a 100%)', accent: '#c8a85a' },
  { bg: 'linear-gradient(150deg, #162b22 0%, #1a1f30 100%)', accent: '#5ecbb0' },
  { bg: 'linear-gradient(150deg, #2b1020 0%, #1a1030 100%)', accent: '#e87a9a' },
  { bg: 'linear-gradient(150deg, #0f1b35 0%, #1a1030 100%)', accent: '#5bafd6' },
  { bg: 'linear-gradient(150deg, #1c2314 0%, #2a1830 100%)', accent: '#86c460' },
  { bg: 'linear-gradient(150deg, #1a1613 0%, #2d1a0a 100%)', accent: '#d4915a' },
  { bg: 'linear-gradient(150deg, #211525 0%, #1a1f3a 100%)', accent: '#a87bc8' },
  { bg: 'linear-gradient(150deg, #171d28 0%, #0f1b35 100%)', accent: '#4fb8c0' },
  { bg: 'linear-gradient(150deg, #1f1a10 0%, #2b1020 100%)', accent: '#e8b84b' },
  { bg: 'linear-gradient(150deg, #160e1a 0%, #1a1f3a 100%)', accent: '#c46ae0' },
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
      <span className="inline-flex items-center px-2 py-0.5 bg-black/70 text-white/50 text-[10px] font-bold tracking-widest uppercase">
        SOLD OUT
      </span>
    );
  }
  if (status === 'ENDED') {
    return (
      <span className="inline-flex items-center px-2 py-0.5 bg-black/70 text-white/40 text-[10px] font-bold tracking-widest uppercase">
        종료
      </span>
    );
  }
  if (availableSeats < 200) {
    return (
      <span className="inline-flex items-center px-2 py-0.5 bg-[#e8003d] text-white text-[10px] font-bold tracking-widest uppercase">
        마감임박
      </span>
    );
  }
  return (
    <span className="inline-flex items-center px-2 py-0.5 bg-black/50 text-white/80 text-[10px] font-bold tracking-widest uppercase border border-white/25">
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
      {/* Hero — dark editorial */}
      <div className="bg-[#0a0a0b]">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 py-14 sm:py-20">
          <p className="text-[#e8003d] dark:text-[#ff2d55] text-[11px] font-bold tracking-[0.2em] uppercase mb-4">
            Live Concerts &amp; Events
          </p>
          <h1 className="font-display text-4xl sm:text-5xl lg:text-6xl font-bold text-white leading-[1.05] mb-8">
            지금 예매 가능한<br />공연
          </h1>
          {/* Underline search — no boxed input */}
          <div className="max-w-lg border-b border-white/20 flex items-center gap-3">
            <svg className="w-4 h-4 text-white/30 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M21 21l-4.35-4.35M17 11A6 6 0 1 1 5 11a6 6 0 0 1 12 0z" />
            </svg>
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="아티스트, 공연명 검색"
              className="flex-1 bg-transparent py-3 text-sm text-white placeholder-white/25 focus:outline-none"
            />
            {search && (
              <button onClick={() => setSearch('')} className="text-white/25 hover:text-white/60 transition-colors">
                <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
                </svg>
              </button>
            )}
          </div>
        </div>
      </div>

      {/* Content */}
      <div className="mx-auto max-w-7xl px-4 sm:px-6 py-10">
        {/* Section header */}
        <div className="mb-8 flex items-center justify-between">
          <div>
            <h2 className="text-sm font-bold text-[#0a0a0a] dark:text-white">
              {search ? `"${search}" 검색 결과` : '전체 공연'}
            </h2>
            <p className="text-xs text-[#8e8e93] mt-0.5">
              {loading ? '불러오는 중...' : `총 ${concerts.length}개`}
            </p>
          </div>
          {isAdmin && (
            <button
              onClick={() => navigate('/admin/concerts/new')}
              className="flex items-center gap-2 px-4 py-2 bg-[#e8003d] dark:bg-[#ff2d55] text-white text-xs font-bold hover:bg-[#c20033] dark:hover:bg-[#e8003d] transition-colors"
            >
              <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4v16m8-8H4" />
              </svg>
              콘서트 등록
            </button>
          )}
        </div>

        {/* States */}
        {error ? (
          <div className="flex flex-col items-center justify-center py-32 text-center">
            <p className="text-base text-[#8e8e93] font-medium mb-4">{error}</p>
            <button
              onClick={fetchConcerts}
              className="px-5 py-2 text-sm text-[#e8003d] dark:text-[#ff2d55] border border-[#e8003d] dark:border-[#ff2d55] hover:bg-[#e8003d] hover:text-white transition-all"
            >
              다시 시도
            </button>
          </div>
        ) : loading ? (
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5 gap-4 sm:gap-5">
            {Array.from({ length: 10 }).map((_, i) => (
              <div key={i} className="animate-pulse">
                <div className="aspect-[3/4] bg-[#f0f0f0] dark:bg-[#1c1c1f]" />
                <div className="mt-3 space-y-2">
                  <div className="h-3 bg-[#f0f0f0] dark:bg-[#1c1c1f] w-3/4" />
                  <div className="h-3 bg-[#f0f0f0] dark:bg-[#1c1c1f] w-1/2" />
                </div>
              </div>
            ))}
          </div>
        ) : concerts.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-32 text-center">
            <p className="text-lg text-[#8e8e93] font-medium mb-2">검색 결과가 없습니다</p>
            <p className="text-sm text-[#c8c8c8] dark:text-[#5a5a5e]">다른 키워드로 검색해보세요</p>
          </div>
        ) : (
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5 gap-4 sm:gap-6">
            {concerts.map((concert, idx) => {
              const palette = POSTER_PALETTES[idx % POSTER_PALETTES.length];
              const isDisabled = concert.status === 'SOLD_OUT' || concert.status === 'ENDED';
              return (
                <div key={concert.id} className="group">
                  <div
                    role="button"
                    tabIndex={0}
                    onClick={() => !isDisabled && navigate(`/concerts/${concert.id}`)}
                    onKeyDown={(e) => e.key === 'Enter' && !isDisabled && navigate(`/concerts/${concert.id}`)}
                    className={`block cursor-pointer ${isDisabled ? 'opacity-50 cursor-not-allowed' : ''}`}
                  >
                    {/* Poster thumbnail */}
                    <div
                      className="relative aspect-[3/4] overflow-hidden"
                      style={{ background: palette.bg }}
                    >
                      {/* Subtle grid texture */}
                      <div
                        className="absolute inset-0 opacity-[0.04]"
                        style={{
                          backgroundImage:
                            'linear-gradient(rgba(255,255,255,1) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,1) 1px, transparent 1px)',
                          backgroundSize: '24px 24px',
                        }}
                      />
                      {/* Large initial lettermark */}
                      <div className="absolute inset-0 flex items-center justify-center overflow-hidden">
                        <span
                          className="text-[8rem] font-black tracking-tighter opacity-[0.08] select-none leading-none"
                          style={{ color: palette.accent }}
                        >
                          {concert.artist.charAt(0)}
                        </span>
                      </div>
                      {/* Bottom gradient */}
                      <div className="absolute inset-0 bg-gradient-to-t from-black/85 via-black/5 to-transparent" />
                      {/* Status */}
                      <div className="absolute top-2.5 left-2.5">
                        <StatusBadge status={concert.status} availableSeats={concert.availableSeats} />
                      </div>
                      {/* Artist + title overlay */}
                      <div className="absolute bottom-3 left-3 right-3">
                        <p
                          className="text-[9px] font-bold tracking-[0.18em] uppercase mb-1"
                          style={{ color: palette.accent }}
                        >
                          {concert.artist}
                        </p>
                        <p className="text-white text-[11px] font-semibold leading-snug line-clamp-2">
                          {concert.title}
                        </p>
                      </div>
                      {/* Hover tint */}
                      {!isDisabled && (
                        <div className="absolute inset-0 bg-white/0 group-hover:bg-white/[0.04] transition-colors duration-200" />
                      )}
                    </div>

                    {/* Info row below poster */}
                    <div className="mt-2.5 space-y-1">
                      <div className="flex items-center gap-1.5 text-[11px] text-[#8e8e93]">
                        <svg className="w-3 h-3 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 7V3m8 4V3m-9 8h10M5 21h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z" />
                        </svg>
                        <span>{formatDate(concert.concertDate)}</span>
                      </div>
                      <div className="flex items-center gap-1.5 text-[11px] text-[#8e8e93]">
                        <svg className="w-3 h-3 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z" />
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 11a3 3 0 11-6 0 3 3 0 016 0z" />
                        </svg>
                        <span className="truncate">{concert.venue}</span>
                      </div>
                      <p className="text-sm font-bold text-[#e8003d] dark:text-[#ff2d55] pt-0.5">
                        {formatPrice(concert.price)}
                      </p>
                    </div>
                  </div>

                  {/* Admin actions */}
                  {isAdmin && (
                    <div className="flex gap-1.5 mt-2">
                      <button
                        onClick={() => navigate(`/admin/concerts/${concert.id}/edit`)}
                        className="flex-1 py-1.5 border border-[#e0e0e0] dark:border-[#2a2a2e] text-[10px] text-[#666666] dark:text-[#8e8e93] font-semibold hover:border-[#e8003d] hover:text-[#e8003d] transition-all"
                      >
                        수정
                      </button>
                      <button
                        onClick={(e) => handleDelete(e, concert)}
                        disabled={deletingId === concert.id}
                        className="flex-1 py-1.5 border border-[#e0e0e0] dark:border-[#2a2a2e] text-[10px] text-[#666666] dark:text-[#8e8e93] font-semibold hover:border-red-600 hover:text-red-600 disabled:opacity-50 transition-all"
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
