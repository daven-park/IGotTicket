import { useState, useEffect, useCallback } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { Concert } from '../types/concert';
import { getConcertById, deleteConcert } from '../api/concert';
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
    year: 'numeric', month: 'long', day: 'numeric',
    weekday: 'long', hour: '2-digit', minute: '2-digit',
  });
}

function formatPrice(price: number) {
  return price.toLocaleString('ko-KR') + '원';
}

export default function ConcertDetail() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { user, isAdmin } = useAuthStore();
  const [concert, setConcert] = useState<Concert | null>(null);
  const [loading, setLoading] = useState(true);
  const [availableSeats, setAvailableSeats] = useState<number>(0);
  const [bookingComplete, setBookingComplete] = useState(false);
  const [deleting, setDeleting] = useState(false);

  const fetchConcert = useCallback(async () => {
    if (!id) return;
    setLoading(true);
    try {
      const data = await getConcertById(Number(id));
      setConcert(data);
      setAvailableSeats(data.availableSeats);
    } catch {
      setConcert(null);
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    fetchConcert();
  }, [fetchConcert]);

  // Listen for postMessage from booking window
  useEffect(() => {
    const handler = (e: MessageEvent) => {
      if (e.data?.type === 'BOOKING_COMPLETE') {
        setBookingComplete(true);
        setAvailableSeats((prev) => Math.max(0, prev - 1));
        // Auto-hide after 5s
        setTimeout(() => setBookingComplete(false), 5000);
      }
    };
    window.addEventListener('message', handler);
    return () => window.removeEventListener('message', handler);
  }, []);

  const handleDelete = async () => {
    if (!concert) return;
    if (!window.confirm(`"${concert.title}"을(를) 삭제하시겠습니까?`)) return;
    setDeleting(true);
    try {
      await deleteConcert(concert.id);
      navigate('/');
    } catch {
      alert('삭제에 실패했습니다.');
      setDeleting(false);
    }
  };

  const handleBooking = () => {
    if (!user) {
      navigate('/login', { state: { from: { pathname: `/concerts/${id}` } } });
      return;
    }
    // Popup blocker: must be called synchronously in click handler
    window.open(
      `/booking-room/${id}`,
      'booking_room',
      'width=560,height=820,resizable=no,scrollbars=yes'
    );
  };

  if (loading) {
    return (
      <div className="mx-auto max-w-4xl px-4 sm:px-6 py-12 animate-pulse">
        <div className="h-72 bg-zinc-100 dark:bg-zinc-800 rounded-3xl mb-8" />
        <div className="space-y-4">
          <div className="h-8 bg-zinc-100 dark:bg-zinc-800 rounded w-2/3" />
          <div className="h-4 bg-zinc-100 dark:bg-zinc-800 rounded w-1/3" />
        </div>
      </div>
    );
  }

  if (!concert) {
    return (
      <div className="flex flex-col items-center justify-center py-32 text-center">
        <p className="text-xl text-zinc-400">콘서트를 찾을 수 없습니다</p>
        <button onClick={() => navigate('/')} className="mt-4 text-indigo-600 dark:text-indigo-400 hover:text-indigo-500 text-sm">
          목록으로 돌아가기
        </button>
      </div>
    );
  }

  const gradient = GRADIENT_PALETTES[(concert.id - 1) % GRADIENT_PALETTES.length];
  const isSoldOut = concert.status === 'SOLD_OUT' || availableSeats === 0;
  const isLowStock = !isSoldOut && availableSeats < 200;

  return (
    <div className="mx-auto max-w-4xl px-4 sm:px-6 py-10">
      {/* Booking success toast */}
      {bookingComplete && (
        <div className="fixed top-20 right-6 z-50 bg-green-500 text-black font-bold px-5 py-3 rounded-2xl shadow-2xl animate-bounce">
          예매가 완료되었습니다!
        </div>
      )}

      {/* Back button + admin actions */}
      <div className="flex items-center justify-between mb-8">
        <button
          onClick={() => navigate('/')}
          className="flex items-center gap-2 text-sm text-zinc-500 hover:text-zinc-900 dark:hover:text-white transition-colors group"
        >
          <svg className="w-4 h-4 group-hover:-translate-x-1 transition-transform" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 19l-7-7 7-7" />
          </svg>
          콘서트 목록
        </button>
        {isAdmin && concert && (
          <div className="flex items-center gap-2">
            <span className="px-2 py-0.5 rounded-md bg-indigo-100 dark:bg-indigo-500/20 text-indigo-600 dark:text-indigo-400 text-xs font-bold tracking-widest uppercase">
              Admin
            </span>
            <button
              onClick={() => navigate(`/admin/concerts/${concert.id}/edit`)}
              className="px-3 py-1.5 rounded-lg border border-zinc-200 dark:border-zinc-700 text-xs text-zinc-600 dark:text-zinc-300 font-semibold hover:border-indigo-400 hover:text-indigo-600 dark:hover:border-indigo-500 dark:hover:text-indigo-400 transition-all"
            >
              수정
            </button>
            <button
              onClick={handleDelete}
              disabled={deleting}
              className="px-3 py-1.5 rounded-lg border border-zinc-200 dark:border-zinc-700 text-xs text-zinc-600 dark:text-zinc-300 font-semibold hover:border-red-400 hover:text-red-600 dark:hover:border-red-500 dark:hover:text-red-400 disabled:opacity-50 transition-all"
            >
              {deleting ? '삭제 중...' : '삭제'}
            </button>
          </div>
        )}
      </div>

      {/* Hero banner */}
      <div className={`relative h-72 sm:h-96 rounded-3xl bg-gradient-to-br ${gradient} overflow-hidden mb-10`}>
        <div className="absolute inset-0 flex items-center justify-center">
          <span className="text-9xl opacity-10">🎤</span>
        </div>
        <div className="absolute inset-0 bg-gradient-to-t from-black/70 via-transparent to-transparent" />
        <div className="absolute bottom-6 left-8">
          <p className="text-xs text-white/60 font-bold tracking-widest uppercase mb-2">{concert.artist}</p>
          <h1 className="font-display text-3xl sm:text-4xl font-bold text-white leading-tight">{concert.title}</h1>
        </div>
      </div>

      {/* Content grid */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-8">
        {/* Info */}
        <div className="md:col-span-2 space-y-5">
          <div className="bg-white dark:bg-zinc-900 border border-zinc-100 dark:border-zinc-800 rounded-2xl p-6 shadow-sm">
            <h2 className="text-xs font-bold text-zinc-400 dark:text-zinc-500 uppercase tracking-widest mb-5">공연 정보</h2>
            <dl className="space-y-4">
              <div className="flex gap-4">
                <dt className="text-sm text-zinc-400 dark:text-zinc-500 w-20 flex-shrink-0">일시</dt>
                <dd className="text-sm text-zinc-900 dark:text-white font-medium">{formatDate(concert.concertDate)}</dd>
              </div>
              <div className="flex gap-4">
                <dt className="text-sm text-zinc-400 dark:text-zinc-500 w-20 flex-shrink-0">장소</dt>
                <dd className="text-sm text-zinc-900 dark:text-white font-medium">{concert.venue}</dd>
              </div>
              <div className="flex gap-4">
                <dt className="text-sm text-zinc-400 dark:text-zinc-500 w-20 flex-shrink-0">총 좌석</dt>
                <dd className="text-sm text-zinc-900 dark:text-white font-medium">{concert.totalSeats.toLocaleString()}석</dd>
              </div>
              <div className="flex gap-4">
                <dt className="text-sm text-zinc-400 dark:text-zinc-500 w-20 flex-shrink-0">잔여석</dt>
                <dd className="text-sm font-bold">
                  {isSoldOut ? (
                    <span className="text-zinc-400">매진</span>
                  ) : (
                    <span className={isLowStock ? 'text-orange-500 dark:text-red-400' : 'text-emerald-600 dark:text-green-400'}>
                      {availableSeats.toLocaleString()}석 {isLowStock && '(마감 임박)'}
                    </span>
                  )}
                </dd>
              </div>
            </dl>
          </div>

          {/* Seat grade info */}
          <div className="bg-white dark:bg-zinc-900 border border-zinc-100 dark:border-zinc-800 rounded-2xl p-6 shadow-sm">
            <h2 className="text-xs font-bold text-zinc-400 dark:text-zinc-500 uppercase tracking-widest mb-5">좌석 등급</h2>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              {[
                { grade: 'VIP', bg: 'bg-indigo-50 dark:bg-indigo-500/10', border: 'border-indigo-200 dark:border-indigo-500', text: 'text-indigo-700 dark:text-indigo-400', price: concert.price },
                { grade: 'R', bg: 'bg-rose-50 dark:bg-rose-500/10', border: 'border-rose-200 dark:border-rose-500', text: 'text-rose-600 dark:text-rose-400', price: Math.round(concert.price * 0.8) },
                { grade: 'S', bg: 'bg-sky-50 dark:bg-blue-500/10', border: 'border-sky-200 dark:border-blue-500', text: 'text-sky-700 dark:text-blue-400', price: Math.round(concert.price * 0.65) },
                { grade: 'A', bg: 'bg-emerald-50 dark:bg-emerald-500/10', border: 'border-emerald-200 dark:border-emerald-500', text: 'text-emerald-700 dark:text-emerald-400', price: Math.round(concert.price * 0.5) },
              ].map(({ grade, bg, border, text, price }) => (
                <div key={grade} className={`${bg} border ${border} rounded-xl p-3 text-center`}>
                  <p className={`text-lg font-bold ${text}`}>{grade}</p>
                  <p className="text-xs text-zinc-500 dark:text-zinc-400 mt-1">{price.toLocaleString()}원</p>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Booking card */}
        <div className="md:col-span-1">
          <div className="sticky top-20 bg-white dark:bg-zinc-900 border border-zinc-100 dark:border-zinc-800 rounded-2xl p-6 shadow-sm">
            <p className="text-xs font-bold text-zinc-400 dark:text-zinc-500 uppercase tracking-widest mb-4">예매</p>
            <p className="text-3xl font-bold text-indigo-600 dark:text-indigo-400 mb-1">{formatPrice(concert.price)}</p>
            <p className="text-xs text-zinc-400 dark:text-zinc-600 mb-6">VIP 기준</p>

            {isSoldOut ? (
              <button disabled className="w-full py-4 rounded-xl bg-zinc-100 dark:bg-zinc-800 text-zinc-400 dark:text-zinc-600 font-bold cursor-not-allowed">
                매진
              </button>
            ) : (
              <button
                onClick={handleBooking}
                className="w-full py-4 rounded-xl bg-indigo-600 text-white font-bold hover:bg-indigo-500 active:scale-95 transition-all duration-200 shadow-md shadow-indigo-500/25"
              >
                예매하기
              </button>
            )}

            {!user && !isSoldOut && (
              <p className="text-xs text-center text-zinc-400 dark:text-zinc-600 mt-3">
                예매하려면 로그인이 필요합니다
              </p>
            )}

            <div className="mt-6 pt-5 border-t border-zinc-100 dark:border-zinc-800 space-y-2">
              <div className="flex justify-between text-xs text-zinc-500">
                <span>예매 수수료</span>
                <span>없음</span>
              </div>
              <div className="flex justify-between text-xs text-zinc-500">
                <span>취소 수수료</span>
                <span>공연 7일 전까지 무료</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
