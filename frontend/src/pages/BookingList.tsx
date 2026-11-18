import { useState, useEffect } from 'react';
import { Booking } from '../types/booking';
import { getMyBookings, cancelBooking } from '../api/booking';

function formatDate(dateStr: string) {
  return new Date(dateStr).toLocaleDateString('ko-KR', {
    year: 'numeric', month: 'long', day: 'numeric',
    hour: '2-digit', minute: '2-digit',
  });
}

export default function BookingList() {
  const [bookings, setBookings] = useState<Booking[]>([]);
  const [loading, setLoading] = useState(true);
  const [cancellingId, setCancellingId] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    (async () => {
      try {
        const data = await getMyBookings();
        setBookings(data);
        setError(null);
      } catch {
        setError('예매 내역을 불러오지 못했습니다. 잠시 후 다시 시도해 주세요.');
        setBookings([]);
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  const handleCancel = async (id: number) => {
    if (!window.confirm('예매를 취소하시겠습니까?')) return;
    setCancellingId(id);
    try {
      await cancelBooking(id);
      setBookings((prev) =>
        prev.map((b) => (b.id === id ? { ...b, status: 'CANCELLED' as const } : b))
      );
      setError(null);
    } catch {
      setError('예매 취소에 실패했습니다. 잠시 후 다시 시도해 주세요.');
    } finally {
      setCancellingId(null);
    }
  };

  if (loading) {
    return (
      <div className="mx-auto max-w-3xl px-4 sm:px-6 py-12 space-y-4">
        {[1, 2, 3].map((i) => (
          <div key={i} className="border border-[#e0e0e0] dark:border-[#2a2a2e] p-6 animate-pulse">
            <div className="h-4 bg-[#f0f0f0] dark:bg-[#1c1c1f] w-2/3 mb-3" />
            <div className="h-3 bg-[#f0f0f0] dark:bg-[#1c1c1f] w-1/3 mb-2" />
            <div className="h-3 bg-[#f0f0f0] dark:bg-[#1c1c1f] w-1/2" />
          </div>
        ))}
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-3xl px-4 sm:px-6 py-12">
      <div className="mb-10">
        <p className="text-[11px] font-bold tracking-[0.2em] text-[#e8003d] dark:text-[#ff2d55] uppercase mb-3">
          My Tickets
        </p>
        <h1 className="font-display text-4xl font-bold text-[#0a0a0a] dark:text-white mb-1">예매 내역</h1>
        <p className="text-sm text-[#8e8e93]">총 {bookings.length}건</p>
      </div>

      {error && (
        <div className="mb-6 border-l-2 border-[#e8003d] pl-4 py-2">
          <p className="text-sm text-[#e8003d] dark:text-[#ff2d55]">{error}</p>
        </div>
      )}

      {bookings.length === 0 ? (
        <div className="flex flex-col items-center justify-center py-32 text-center">
          <p className="text-lg text-[#8e8e93] font-medium mb-2">예매 내역이 없습니다</p>
          <p className="text-sm text-[#c8c8c8] dark:text-[#5a5a5e]">콘서트를 예매하면 여기에 표시됩니다</p>
        </div>
      ) : (
        <div className="space-y-3">
          {bookings.map((booking) => (
            <div
              key={booking.id}
              className={`border border-[#e0e0e0] dark:border-[#2a2a2e] overflow-hidden transition-all ${
                booking.status === 'CANCELLED' ? 'opacity-50' : ''
              }`}
            >
              <div className="p-5 sm:p-6">
                <div className="flex items-start justify-between gap-4">
                  <div className="flex-1 min-w-0">
                    {/* Status */}
                    <div className="mb-3">
                      {booking.status === 'CONFIRMED' ? (
                        <span className="inline-flex items-center gap-1.5 px-2 py-0.5 bg-[#f0fff4] dark:bg-green-500/10 text-green-700 dark:text-green-400 text-[10px] font-bold tracking-widest uppercase border border-green-200 dark:border-green-500/20">
                          <span className="w-1.5 h-1.5 rounded-full bg-green-500 dark:bg-green-400" />
                          예매 완료
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1.5 px-2 py-0.5 bg-[#f0f0f0] dark:bg-[#1c1c1f] text-[#8e8e93] text-[10px] font-bold tracking-widest uppercase border border-[#e0e0e0] dark:border-[#2a2a2e]">
                          <span className="w-1.5 h-1.5 rounded-full bg-[#8e8e93]" />
                          취소됨
                        </span>
                      )}
                    </div>

                    <h3 className="font-bold text-[#0a0a0a] dark:text-white text-base mb-0.5 truncate">
                      {booking.concert.title}
                    </h3>
                    <p className="text-sm text-[#8e8e93] mb-4">{booking.concert.artist}</p>

                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs text-[#8e8e93]">
                      <div className="flex items-center gap-2">
                        <svg className="w-3 h-3 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 7V3m8 4V3m-9 8h10M5 21h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z" />
                        </svg>
                        {formatDate(booking.concert.concertDate)}
                      </div>
                      <div className="flex items-center gap-2">
                        <svg className="w-3 h-3 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z" />
                        </svg>
                        {booking.concert.venue}
                      </div>
                      <div className="flex items-center gap-2">
                        <svg className="w-3 h-3 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 5v2m0 4v2m0 4v2M5 5a2 2 0 00-2 2v3a2 2 0 110 4v3a2 2 0 002 2h14a2 2 0 002-2v-3a2 2 0 110-4V7a2 2 0 00-2-2H5z" />
                        </svg>
                        {booking.seat.section}구역 {booking.seat.row}행 {booking.seat.number}번 ({booking.seat.grade})
                      </div>
                      <div className="flex items-center gap-2">
                        <svg className="w-3 h-3 flex-shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
                        </svg>
                        예매일: {formatDate(booking.bookedAt)}
                      </div>
                    </div>
                  </div>

                  {/* Price + action */}
                  <div className="flex flex-col items-end gap-3 flex-shrink-0">
                    <p className="text-lg font-bold text-[#e8003d] dark:text-[#ff2d55]">
                      {booking.totalPrice.toLocaleString()}원
                    </p>
                    <p className="text-[11px] text-[#8e8e93] font-mono">
                      #{String(booking.id).padStart(6, '0')}
                    </p>
                    {booking.status === 'CONFIRMED' && (
                      <button
                        onClick={() => handleCancel(booking.id)}
                        disabled={cancellingId === booking.id}
                        className="px-3 py-1.5 text-xs border border-[#e0e0e0] dark:border-[#2a2a2e] text-[#666666] dark:text-[#8e8e93] hover:border-red-600 hover:text-red-600 disabled:opacity-50 disabled:cursor-not-allowed transition-all"
                      >
                        {cancellingId === booking.id ? '취소 중...' : '예매 취소'}
                      </button>
                    )}
                  </div>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
