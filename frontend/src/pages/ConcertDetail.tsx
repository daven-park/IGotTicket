import { useState, useEffect, useCallback, useRef } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { Concert } from '../types/concert';
import { checkAvailability, getConcertById, deleteConcert } from '../api/concert';
import { useAuthStore } from '../store/authStore';
import { useSeatPricing } from '../hooks/useSeatPricing';
import SeatPriceLabel from '../components/SeatPriceLabel';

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
    year: 'numeric', month: 'long', day: 'numeric',
    weekday: 'long', hour: '2-digit', minute: '2-digit',
  });
}

export default function ConcertDetail() {
  const { id } = useParams<{ id: string }>();
  const pricing = useSeatPricing(Number(id));
  const navigate = useNavigate();
  const { user, isAdmin } = useAuthStore();
  const [concert, setConcert] = useState<Concert | null>(null);
  const [loading, setLoading] = useState(true);
  const [availableSeats, setAvailableSeats] = useState<number>(0);
  const [deleting, setDeleting] = useState(false);
  const admissionRequest = useRef<AbortController | null>(null);
  const clearAdmissionTimers = useRef<() => void>(() => {});
  const [checkingAdmission, setCheckingAdmission] = useState(false);
  const [slowAdmission, setSlowAdmission] = useState(false);
  const [admissionError, setAdmissionError] = useState('');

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

  useEffect(() => {
    setCheckingAdmission(false);
    setSlowAdmission(false);
    setAdmissionError('');
    return () => {
      admissionRequest.current?.abort();
      admissionRequest.current = null;
      clearAdmissionTimers.current();
    };
  }, [id, user]);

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

  const handleBooking = async () => {
    if (!user) {
      navigate('/login', { state: { from: { pathname: `/concerts/${id}` } } });
      return;
    }
    if (admissionRequest.current) return;
    const request = new AbortController();
    admissionRequest.current = request;
    setCheckingAdmission(true);
    setAdmissionError('');
    const delayedLabel = window.setTimeout(() => { if (!request.signal.aborted) setSlowAdmission(true); }, 300);
    const fail = () => {
      setAdmissionError('입장 가능 여부를 확인하지 못했습니다. 잠시 후 다시 시도해 주세요.');
      setCheckingAdmission(false);
      setSlowAdmission(false);
    };
    const deadline = window.setTimeout(() => {
      request.abort();
      if (admissionRequest.current === request) {
        admissionRequest.current = null;
        window.clearTimeout(delayedLabel);
        fail();
      }
    }, 5000);
    clearAdmissionTimers.current = () => {
      window.clearTimeout(delayedLabel);
      window.clearTimeout(deadline);
    };
    try {
      const decision = await checkAvailability(Number(id), request.signal);
      if (request.signal.aborted) return;
      if (decision?.queueRequired !== false) throw new Error('Invalid availability response');
      navigate(`/booking-room/${id}`);
    } catch (error) {
      if (request.signal.aborted) return;
      if ((error as { response?: { status?: number } })?.response?.status === 429) {
        navigate(`/queue/${id}`, { state: { queueRequiredFor: Number(id) } });
      } else fail();
    } finally {
      window.clearTimeout(delayedLabel);
      window.clearTimeout(deadline);
      if (admissionRequest.current === request) {
        admissionRequest.current = null;
        setCheckingAdmission(false);
        setSlowAdmission(false);
      }
    }
  };

  if (loading) {
    return (
      <div className="animate-pulse">
        <div className="h-80 bg-[#f0f0f0] dark:bg-[#1c1c1f]" />
        <div className="mx-auto max-w-6xl px-4 sm:px-6 py-10 space-y-4">
          <div className="h-7 bg-[#f0f0f0] dark:bg-[#1c1c1f] w-2/3" />
          <div className="h-4 bg-[#f0f0f0] dark:bg-[#1c1c1f] w-1/3" />
        </div>
      </div>
    );
  }

  if (!concert) {
    return (
      <div className="flex flex-col items-center justify-center py-32 text-center">
        <p className="text-xl text-[#8e8e93]">콘서트를 찾을 수 없습니다</p>
        <button onClick={() => navigate('/bookings')} className="mt-4 text-[#e8003d] dark:text-[#ff2d55] text-sm hover:underline">
          예매내역으로
        </button>
      </div>
    );
  }

  const palette = POSTER_PALETTES[(concert.id - 1) % POSTER_PALETTES.length];
  const isSoldOut = concert.status === 'SOLD_OUT' || availableSeats === 0;
  const isLowStock = !isSoldOut && availableSeats < 200;

  return (
    <div>
      {/* Full-width hero */}
      <div
        className="relative h-72 sm:h-[400px] overflow-hidden"
        style={{ background: palette.bg }}
      >
        <div
          className="absolute inset-0 opacity-[0.04]"
          style={{
            backgroundImage:
              'linear-gradient(rgba(255,255,255,1) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,1) 1px, transparent 1px)',
            backgroundSize: '32px 32px',
          }}
        />
        {/* Giant lettermark */}
        <div className="absolute inset-0 flex items-center justify-end pr-16 overflow-hidden pointer-events-none">
          <span
            className="text-[20rem] font-black tracking-tighter opacity-[0.06] select-none leading-none"
            style={{ color: palette.accent }}
          >
            {concert.artist.charAt(0)}
          </span>
        </div>
        <div className="absolute inset-0 bg-gradient-to-t from-black/90 via-black/20 to-transparent" />
        <div className="absolute bottom-8 left-6 sm:left-10 max-w-2xl">
          <p
            className="text-[10px] font-bold tracking-[0.22em] uppercase mb-2.5"
            style={{ color: palette.accent }}
          >
            {concert.artist}
          </p>
          <h1 className="font-display text-3xl sm:text-5xl font-bold text-white leading-[1.1]">
            {concert.title}
          </h1>
        </div>
      </div>

      {/* Breadcrumb / Admin bar */}
      <div className="border-b border-[#e0e0e0] dark:border-[#2a2a2e] bg-white dark:bg-[#0a0a0b]">
        <div className="mx-auto max-w-6xl px-4 sm:px-6 py-3 flex items-center justify-between">
          <button
            onClick={() => navigate('/bookings')}
            className="flex items-center gap-1.5 text-xs text-[#8e8e93] hover:text-[#0a0a0a] dark:hover:text-white transition-colors group"
          >
            <svg className="w-3.5 h-3.5 group-hover:-translate-x-0.5 transition-transform" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 19l-7-7 7-7" />
            </svg>
            예매내역으로
          </button>
          {isAdmin && (
            <div className="flex items-center gap-2">
              <span className="px-2 py-0.5 bg-[#f0f0f0] dark:bg-[#1c1c1f] text-[#666666] dark:text-[#8e8e93] text-[9px] font-bold tracking-widest uppercase">
                ADMIN
              </span>
              <button
                onClick={() => navigate(`/admin/concerts/${concert.id}/edit`)}
                className="px-3 py-1 border border-[#e0e0e0] dark:border-[#2a2a2e] text-xs text-[#666666] dark:text-[#8e8e93] font-semibold hover:border-[#e8003d] hover:text-[#e8003d] transition-all"
              >
                수정
              </button>
              <button
                onClick={handleDelete}
                disabled={deleting}
                className="px-3 py-1 border border-[#e0e0e0] dark:border-[#2a2a2e] text-xs text-[#666666] dark:text-[#8e8e93] font-semibold hover:border-red-600 hover:text-red-600 disabled:opacity-50 transition-all"
              >
                {deleting ? '삭제 중...' : '삭제'}
              </button>
            </div>
          )}
        </div>
      </div>

      {/* Content */}
      <div className="mx-auto max-w-6xl px-4 sm:px-6 py-10">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-10 lg:gap-14">

          {/* Left: Info */}
          <div className="md:col-span-2 space-y-8">
            <div>
              <h2 className="text-[10px] font-bold text-[#8e8e93] tracking-[0.2em] uppercase mb-5">공연 정보</h2>
              <table className="w-full">
                <tbody className="divide-y divide-[#e0e0e0] dark:divide-[#2a2a2e]">
                  {[
                    { label: '일시', value: formatDate(concert.concertDate) },
                    { label: '장소', value: concert.venue },
                    { label: '총 좌석', value: `${concert.totalSeats.toLocaleString()}석` },
                    {
                      label: '잔여석',
                      value: isSoldOut
                        ? '매진'
                        : `${availableSeats.toLocaleString()}석${isLowStock ? ' — 마감 임박' : ''}`,
                      color: isSoldOut
                        ? '#8e8e93'
                        : isLowStock
                        ? '#e8003d'
                        : undefined,
                    },
                  ].map(({ label, value, color }) => (
                    <tr key={label}>
                      <td className="py-3.5 pr-6 text-sm text-[#8e8e93] w-24 align-top whitespace-nowrap">{label}</td>
                      <td
                        className="py-3.5 text-sm font-medium text-[#0a0a0a] dark:text-white align-top"
                        style={color ? { color } : undefined}
                      >
                        {value}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* Seat grades */}
            <div>
              <h2 className="text-[10px] font-bold text-[#8e8e93] tracking-[0.2em] uppercase mb-5">좌석 등급</h2>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                {(['VIP', 'R', 'S', 'A'] as const).map(grade => (
                  <div
                    key={grade}
                    className="border border-[#e0e0e0] dark:border-[#2a2a2e] p-4"
                  >
                    <p className="text-base font-black text-[#0a0a0a] dark:text-white">{grade}</p>
                    <p className="text-xs text-[#8e8e93] mt-1">
                      <SeatPriceLabel seats={pricing.seats?.filter(seat => seat.grade === grade) ?? null} failed={pricing.failed} />
                    </p>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* Right: Booking card */}
          <div className="md:col-span-1">
            <div className="sticky top-16 border border-[#e0e0e0] dark:border-[#2a2a2e] p-6">
              <p className="text-[10px] font-bold text-[#8e8e93] tracking-[0.2em] uppercase mb-4">예매</p>
              <p className="text-3xl font-black text-[#0a0a0a] dark:text-white mb-0.5">
                <SeatPriceLabel seats={pricing.seats} failed={pricing.failed} />
              </p>
              <p className="text-xs text-[#8e8e93] mb-6">좌석 최저가</p>

              {isSoldOut ? (
                <button
                  disabled
                  className="w-full py-3.5 bg-[#f0f0f0] dark:bg-[#1c1c1f] text-[#8e8e93] font-bold text-sm cursor-not-allowed"
                >
                  매진
                </button>
              ) : (
                <button
                  onClick={handleBooking}
                  disabled={checkingAdmission}
                  className="w-full py-3.5 bg-[#e8003d] dark:bg-[#ff2d55] text-white font-bold text-sm hover:bg-[#c20033] dark:hover:bg-[#e8003d] active:scale-[0.98] transition-all"
                >
                  {slowAdmission ? '입장 확인 중…' : '예매하기'}
                </button>
              )}

              {admissionError && <p role="alert" className="mt-3 text-sm text-red-500">{admissionError}</p>}
              {!user && !isSoldOut && (
                <p className="text-[11px] text-center text-[#8e8e93] mt-3">
                  예매하려면 로그인이 필요합니다
                </p>
              )}

              <div className="mt-6 pt-5 border-t border-[#e0e0e0] dark:border-[#2a2a2e] space-y-3">
                <div className="flex justify-between text-xs text-[#8e8e93]">
                  <span>예매 수수료</span>
                  <span>없음</span>
                </div>
                <div className="flex justify-between text-xs text-[#8e8e93]">
                  <span>취소 수수료</span>
                  <span>7일 전까지 무료</span>
                </div>
              </div>
            </div>
          </div>

        </div>
      </div>
    </div>
  );
}
