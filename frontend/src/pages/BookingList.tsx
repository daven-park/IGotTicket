import { useState, useEffect } from 'react';
import { Booking } from '../types/booking';
import { getMyBookings, cancelBooking } from '../api/booking';

// Dummy data — TODO: Phase 1 이후 실제 API 연동
const DUMMY_BOOKINGS: Booking[] = [
  {
    id: 100001,
    userId: 1,
    concert: {
      id: 1, title: '아이유 콘서트 HEREH', artist: '아이유 (IU)',
      venue: '서울 올림픽주경기장', concertDate: '2026-07-12T19:00:00',
      totalSeats: 8000, availableSeats: 342, price: 154000, status: 'AVAILABLE',
    },
    seat: {
      id: 42, concertId: 1, section: 'A', row: '3', number: 7,
      grade: 'VIP', price: 154000, status: 'SOLD',
    },
    status: 'CONFIRMED',
    bookedAt: '2026-05-19T10:30:00',
    totalPrice: 154000,
  },
  {
    id: 100002,
    userId: 1,
    concert: {
      id: 3, title: 'NewJeans 뉴진스 팬미팅', artist: '뉴진스 (NewJeans)',
      venue: 'KSPO DOME', concertDate: '2026-07-25T19:30:00',
      totalSeats: 6000, availableSeats: 1204, price: 132000, status: 'AVAILABLE',
    },
    seat: {
      id: 88, concertId: 3, section: 'B', row: '5', number: 12,
      grade: 'R', price: 105600, status: 'SOLD',
    },
    status: 'CONFIRMED',
    bookedAt: '2026-05-15T14:20:00',
    totalPrice: 105600,
  },
  {
    id: 100003,
    userId: 1,
    concert: {
      id: 5, title: 'Stray Kids DOMINÓ', artist: 'Stray Kids',
      venue: '수원월드컵경기장', concertDate: '2026-08-22T18:30:00',
      totalSeats: 9500, availableSeats: 560, price: 143000, status: 'AVAILABLE',
    },
    seat: {
      id: 215, concertId: 5, section: 'C', row: '8', number: 3,
      grade: 'S', price: 92950, status: 'SOLD',
    },
    status: 'CANCELLED',
    bookedAt: '2026-05-10T09:15:00',
    totalPrice: 92950,
  },
];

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

  useEffect(() => {
    (async () => {
      try {
        // TODO: Phase 1 이후 실제 API 연동
        const data = await getMyBookings();
        setBookings(data);
      } catch {
        setBookings(DUMMY_BOOKINGS);
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  const handleCancel = async (id: number) => {
    if (!window.confirm('예매를 취소하시겠습니까?')) return;
    setCancellingId(id);
    try {
      // TODO: Phase 1 이후 실제 API 연동
      await cancelBooking(id);
      setBookings((prev) =>
        prev.map((b) => (b.id === id ? { ...b, status: 'CANCELLED' as const } : b))
      );
    } catch {
      // Dummy: update locally
      setBookings((prev) =>
        prev.map((b) => (b.id === id ? { ...b, status: 'CANCELLED' as const } : b))
      );
    } finally {
      setCancellingId(null);
    }
  };

  if (loading) {
    return (
      <div className="mx-auto max-w-3xl px-4 sm:px-6 py-12 space-y-4">
        {[1, 2, 3].map((i) => (
          <div key={i} className="bg-white dark:bg-zinc-900 border border-zinc-100 dark:border-zinc-800 rounded-2xl p-6 animate-pulse shadow-sm">
            <div className="h-5 bg-zinc-100 dark:bg-zinc-800 rounded w-2/3 mb-3" />
            <div className="h-4 bg-zinc-100 dark:bg-zinc-800 rounded w-1/3 mb-2" />
            <div className="h-4 bg-zinc-100 dark:bg-zinc-800 rounded w-1/2" />
          </div>
        ))}
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-3xl px-4 sm:px-6 py-12">
      <div className="mb-8">
        <h1 className="font-display text-4xl font-bold text-zinc-900 dark:text-white mb-2">예매 내역</h1>
        <p className="text-zinc-500 text-sm">총 {bookings.length}건의 예매 내역</p>
      </div>

      {bookings.length === 0 ? (
        <div className="flex flex-col items-center justify-center py-32 text-center">
          <p className="text-xl text-zinc-400 font-medium mb-2">예매 내역이 없습니다</p>
          <p className="text-sm text-zinc-400 dark:text-zinc-600">콘서트를 예매하면 여기에 표시됩니다</p>
        </div>
      ) : (
        <div className="space-y-4">
          {bookings.map((booking) => (
            <div
              key={booking.id}
              className={`bg-white dark:bg-zinc-900 border rounded-2xl overflow-hidden shadow-sm transition-all ${
                booking.status === 'CANCELLED'
                  ? 'border-zinc-100 dark:border-zinc-800 opacity-60'
                  : 'border-zinc-100 dark:border-zinc-800 hover:shadow-md hover:shadow-indigo-500/10 hover:border-indigo-100 dark:hover:border-zinc-700'
              }`}
            >
              <div className="p-6">
                <div className="flex items-start justify-between gap-4">
                  <div className="flex-1 min-w-0">
                    {/* Status badge */}
                    <div className="mb-3">
                      {booking.status === 'CONFIRMED' ? (
                        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-emerald-100 dark:bg-green-500/15 text-emerald-700 dark:text-green-400 text-xs font-bold">
                          <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 dark:bg-green-400" />
                          예매 완료
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-zinc-100 dark:bg-zinc-700/50 text-zinc-500 dark:text-zinc-500 text-xs font-bold">
                          <span className="w-1.5 h-1.5 rounded-full bg-zinc-400 dark:bg-zinc-500" />
                          취소됨
                        </span>
                      )}
                    </div>

                    <h3 className="font-bold text-zinc-900 dark:text-white text-base mb-1 truncate">
                      {booking.concert.title}
                    </h3>
                    <p className="text-sm text-zinc-500 mb-3">{booking.concert.artist}</p>

                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs text-zinc-500">
                      <div className="flex items-center gap-2">
                        <svg className="w-3.5 h-3.5 flex-shrink-0 text-zinc-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 7V3m8 4V3m-9 8h10M5 21h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z" />
                        </svg>
                        {formatDate(booking.concert.concertDate)}
                      </div>
                      <div className="flex items-center gap-2">
                        <svg className="w-3.5 h-3.5 flex-shrink-0 text-zinc-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z" />
                        </svg>
                        {booking.concert.venue}
                      </div>
                      <div className="flex items-center gap-2">
                        <svg className="w-3.5 h-3.5 flex-shrink-0 text-zinc-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 5v2m0 4v2m0 4v2M5 5a2 2 0 00-2 2v3a2 2 0 110 4v3a2 2 0 002 2h14a2 2 0 002-2v-3a2 2 0 110-4V7a2 2 0 00-2-2H5z" />
                        </svg>
                        {booking.seat.section}구역 {booking.seat.row}행 {booking.seat.number}번 ({booking.seat.grade})
                      </div>
                      <div className="flex items-center gap-2">
                        <svg className="w-3.5 h-3.5 flex-shrink-0 text-zinc-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z" />
                        </svg>
                        예매일: {formatDate(booking.bookedAt)}
                      </div>
                    </div>
                  </div>

                  {/* Price & action */}
                  <div className="flex flex-col items-end gap-3 flex-shrink-0">
                    <p className="text-lg font-bold text-indigo-600 dark:text-indigo-400">
                      {booking.totalPrice.toLocaleString()}원
                    </p>
                    <p className="text-xs text-zinc-400 dark:text-zinc-600 font-mono">
                      #{String(booking.id).padStart(6, '0')}
                    </p>
                    {booking.status === 'CONFIRMED' && (
                      <button
                        onClick={() => handleCancel(booking.id)}
                        disabled={cancellingId === booking.id}
                        className="px-3 py-1.5 text-xs rounded-lg border border-red-200 dark:border-red-500/40 text-red-600 dark:text-red-400 hover:bg-red-50 dark:hover:bg-red-500/10 disabled:opacity-50 disabled:cursor-not-allowed transition-all"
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
