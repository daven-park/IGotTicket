import { useState, useEffect, useCallback } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { Concert } from '../types/concert';
import { getConcertById, deleteConcert } from '../api/concert';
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
        <div className="h-72 bg-zinc-800 rounded-3xl mb-8" />
        <div className="space-y-4">
          <div className="h-8 bg-zinc-800 rounded w-2/3" />
          <div className="h-4 bg-zinc-800 rounded w-1/3" />
        </div>
      </div>
    );
  }

  if (!concert) {
    return (
      <div className="flex flex-col items-center justify-center py-32 text-center">
        <p className="text-xl text-zinc-400">콘서트를 찾을 수 없습니다</p>
        <button onClick={() => navigate('/')} className="mt-4 text-amber-400 hover:text-amber-300 text-sm">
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
          className="flex items-center gap-2 text-sm text-zinc-500 hover:text-white transition-colors group"
        >
          <svg className="w-4 h-4 group-hover:-translate-x-1 transition-transform" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 19l-7-7 7-7" />
          </svg>
          콘서트 목록
        </button>
        {isAdmin && concert && (
          <div className="flex items-center gap-2">
            <span className="px-2 py-0.5 rounded-md bg-amber-500/20 text-amber-400 text-xs font-bold tracking-widest uppercase">
              Admin
            </span>
            <button
              onClick={() => navigate(`/admin/concerts/${concert.id}/edit`)}
              className="px-3 py-1.5 rounded-lg border border-zinc-700 text-xs text-zinc-300 font-semibold hover:border-amber-500 hover:text-amber-400 transition-all"
            >
              수정
            </button>
            <button
              onClick={handleDelete}
              disabled={deleting}
              className="px-3 py-1.5 rounded-lg border border-zinc-700 text-xs text-zinc-300 font-semibold hover:border-red-500 hover:text-red-400 disabled:opacity-50 transition-all"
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
        <div className="md:col-span-2 space-y-6">
          <div className="bg-zinc-900 border border-zinc-800 rounded-2xl p-6">
            <h2 className="text-xs font-bold text-zinc-500 uppercase tracking-widest mb-4">공연 정보</h2>
            <dl className="space-y-4">
              <div className="flex gap-4">
                <dt className="text-sm text-zinc-500 w-20 flex-shrink-0">일시</dt>
                <dd className="text-sm text-white font-medium">{formatDate(concert.concertDate)}</dd>
              </div>
              <div className="flex gap-4">
                <dt className="text-sm text-zinc-500 w-20 flex-shrink-0">장소</dt>
                <dd className="text-sm text-white font-medium">{concert.venue}</dd>
              </div>
              <div className="flex gap-4">
                <dt className="text-sm text-zinc-500 w-20 flex-shrink-0">총 좌석</dt>
                <dd className="text-sm text-white font-medium">{concert.totalSeats.toLocaleString()}석</dd>
              </div>
              <div className="flex gap-4">
                <dt className="text-sm text-zinc-500 w-20 flex-shrink-0">잔여석</dt>
                <dd className="text-sm font-bold">
                  {isSoldOut ? (
                    <span className="text-zinc-500">매진</span>
                  ) : (
                    <span className={isLowStock ? 'text-red-400' : 'text-green-400'}>
                      {availableSeats.toLocaleString()}석 {isLowStock && '(마감 임박)'}
                    </span>
                  )}
                </dd>
              </div>
            </dl>
          </div>

          {/* Seat grade info */}
          <div className="bg-zinc-900 border border-zinc-800 rounded-2xl p-6">
            <h2 className="text-xs font-bold text-zinc-500 uppercase tracking-widest mb-4">좌석 등급</h2>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
              {[
                { grade: 'VIP', color: 'border-amber-500 text-amber-400', price: concert.price },
                { grade: 'R', color: 'border-rose-500 text-rose-400', price: Math.round(concert.price * 0.8) },
                { grade: 'S', color: 'border-blue-500 text-blue-400', price: Math.round(concert.price * 0.65) },
                { grade: 'A', color: 'border-emerald-500 text-emerald-400', price: Math.round(concert.price * 0.5) },
              ].map(({ grade, color, price }) => (
                <div key={grade} className={`border ${color} rounded-xl p-3 text-center`}>
                  <p className={`text-lg font-bold ${color.split(' ')[1]}`}>{grade}</p>
                  <p className="text-xs text-zinc-400 mt-1">{price.toLocaleString()}원</p>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Booking card */}
        <div className="md:col-span-1">
          <div className="sticky top-20 bg-zinc-900 border border-zinc-800 rounded-2xl p-6">
            <p className="text-xs font-bold text-zinc-500 uppercase tracking-widest mb-4">예매</p>
            <p className="text-3xl font-bold text-amber-400 mb-1">{formatPrice(concert.price)}</p>
            <p className="text-xs text-zinc-600 mb-6">VIP 기준</p>

            {isSoldOut ? (
              <button disabled className="w-full py-4 rounded-xl bg-zinc-800 text-zinc-600 font-bold cursor-not-allowed">
                매진
              </button>
            ) : (
              <button
                onClick={handleBooking}
                className="w-full py-4 rounded-xl bg-amber-500 text-black font-bold hover:bg-amber-400 active:scale-95 transition-all duration-200 shadow-lg shadow-amber-500/20"
              >
                예매하기
              </button>
            )}

            {!user && !isSoldOut && (
              <p className="text-xs text-center text-zinc-600 mt-3">
                예매하려면 로그인이 필요합니다
              </p>
            )}

            <div className="mt-6 pt-5 border-t border-zinc-800 space-y-2">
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
