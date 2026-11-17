import { useState, useEffect } from 'react';
import { useParams, useNavigate, useLocation } from 'react-router-dom';
import { Concert, Seat, SeatGrade } from '../types/concert';
import { getConcertById, getSeats } from '../api/concert';
import { createBooking } from '../api/booking';

type Step = 'SEAT_SELECT' | 'PAYMENT' | 'COMPLETE';
type SectionId = 'A' | 'B' | 'C' | 'D';

function SeatSelectStep({
  concert,
  onSeatSelected,
}: {
  concert: Concert;
  onSeatSelected: (seat: Seat) => void;
}) {
  const [selectedSection, setSelectedSection] = useState<SectionId | null>(null);
  const [seats, setSeats] = useState<Seat[]>([]);
  const [selectedSeat, setSelectedSeat] = useState<Seat | null>(null);
  const [loadingSeats, setLoadingSeats] = useState(false);
  const [seatError, setSeatError] = useState<string | null>(null);

  const sections: { id: SectionId; label: string; grade: SeatGrade; activeClass: string }[] = [
    { id: 'A', label: 'A구역', grade: 'VIP', activeClass: 'border-[#e8003d] text-[#e8003d] bg-[#e8003d]/10 dark:border-[#ff2d55] dark:text-[#ff2d55] dark:bg-[#ff2d55]/10' },
    { id: 'B', label: 'B구역', grade: 'R',   activeClass: 'border-rose-500 text-rose-500 bg-rose-500/10 dark:border-rose-400 dark:text-rose-400 dark:bg-rose-400/10' },
    { id: 'C', label: 'C구역', grade: 'S',   activeClass: 'border-blue-500 text-blue-500 bg-blue-500/10 dark:border-blue-400 dark:text-blue-400 dark:bg-blue-400/10' },
    { id: 'D', label: 'D구역', grade: 'A',   activeClass: 'border-emerald-500 text-emerald-500 bg-emerald-500/10 dark:border-emerald-400 dark:text-emerald-400 dark:bg-emerald-400/10' },
  ];

  const handleSectionSelect = async (sectionId: SectionId) => {
    setSelectedSection(sectionId);
    setSelectedSeat(null);
    setSeatError(null);
    setLoadingSeats(true);
    try {
      const data = await getSeats(concert.id);
      setSeats(data.filter((s) => s.section === sectionId));
    } catch {
      setSeats([]);
      setSeatError('좌석 정보를 불러오지 못했습니다. 잠시 후 다시 시도해 주세요.');
    } finally {
      setLoadingSeats(false);
    }
  };

  const seatStatusClass = (seat: Seat) => {
    if (seat.status === 'SOLD') return 'bg-[#eeeeee] dark:bg-[#1c1c1f] cursor-not-allowed opacity-40';
    if (seat.status === 'RESERVED') return 'bg-[#e0e0e0] dark:bg-[#2a2a2e] cursor-not-allowed opacity-50';
    if (selectedSeat?.id === seat.id) return 'bg-[#e8003d] dark:bg-[#ff2d55] text-white scale-110';
    return 'bg-[#f7f7f7] dark:bg-[#1c1c1f] hover:bg-[#e8003d]/20 dark:hover:bg-[#ff2d55]/20 hover:scale-105 cursor-pointer';
  };

  return (
    <div className="space-y-5">
      <p className="text-[10px] font-bold text-[#8e8e93] uppercase tracking-[0.2em] text-center">구역 선택</p>

      <div className="grid grid-cols-2 gap-3">
        {sections.map((sec) => {
          const price = sec.id === 'A' ? concert.price
            : sec.id === 'B' ? Math.round(concert.price * 0.8)
            : sec.id === 'C' ? Math.round(concert.price * 0.65)
            : Math.round(concert.price * 0.5);
          return (
            <button
              key={sec.id}
              onClick={() => handleSectionSelect(sec.id)}
              className={`border p-4 text-left transition-all duration-200 ${
                selectedSection === sec.id
                  ? sec.activeClass
                  : 'border-[#e0e0e0] dark:border-[#2a2a2e] hover:border-[#8e8e93] dark:hover:border-[#5a5a5e]'
              }`}
            >
              <div className="flex items-center justify-between mb-1">
                <span className="font-bold text-sm text-[#0a0a0a] dark:text-white">{sec.label}</span>
                <span className="text-xs font-bold text-[#8e8e93]">{sec.grade}</span>
              </div>
              <p className="text-xs text-[#8e8e93]">{price.toLocaleString()}원</p>
            </button>
          );
        })}
      </div>

      {selectedSection && (
        <div>
          <div className="border border-[#e0e0e0] dark:border-[#2a2a2e] p-4">
            <div className="text-center mb-4">
              <div className="inline-block bg-[#f0f0f0] dark:bg-[#1c1c1f] text-[#8e8e93] text-xs px-8 py-1.5 font-semibold tracking-widest">
                STAGE
              </div>
            </div>

            {loadingSeats ? (
              <div className="flex justify-center py-8">
                <div className="w-8 h-8 rounded-full border-2 border-[#e0e0e0] dark:border-[#2a2a2e] border-t-[#e8003d] dark:border-t-[#ff2d55] animate-spin" />
              </div>
            ) : seatError ? (
              <p className="py-8 text-center text-sm text-red-500">{seatError}</p>
            ) : (
              <>
                <div className="grid gap-1.5" style={{ gridTemplateColumns: 'repeat(10, 1fr)' }}>
                  {seats.map((seat) => (
                    <button
                      key={seat.id}
                      disabled={seat.status !== 'AVAILABLE'}
                      onClick={() => seat.status === 'AVAILABLE' && setSelectedSeat(seat)}
                      className={`aspect-square text-xs font-mono transition-all duration-150 ${seatStatusClass(seat)}`}
                      title={`${seat.row}행 ${seat.number}번 — ${seat.price.toLocaleString()}원`}
                    >
                      {seat.number}
                    </button>
                  ))}
                </div>
                <div className="flex gap-4 justify-center mt-4 text-xs text-[#8e8e93]">
                  <div className="flex items-center gap-1.5">
                    <div className="w-3 h-3 bg-[#f7f7f7] dark:bg-[#1c1c1f] border border-[#e0e0e0] dark:border-[#2a2a2e]" />
                    가능
                  </div>
                  <div className="flex items-center gap-1.5">
                    <div className="w-3 h-3 bg-[#e8003d] dark:bg-[#ff2d55]" />
                    선택
                  </div>
                  <div className="flex items-center gap-1.5">
                    <div className="w-3 h-3 bg-[#eeeeee] dark:bg-[#1c1c1f] opacity-40" />
                    불가
                  </div>
                </div>
              </>
            )}
          </div>

          {selectedSeat && (
            <div className="mt-3 bg-[#e8003d]/5 dark:bg-[#ff2d55]/10 border border-[#e8003d]/20 dark:border-[#ff2d55]/20 p-4 flex items-center justify-between">
              <div>
                <p className="text-sm font-bold text-[#0a0a0a] dark:text-white">
                  {selectedSection}구역 {selectedSeat.row}행 {selectedSeat.number}번
                </p>
                <p className="text-xs text-[#e8003d] dark:text-[#ff2d55] mt-0.5">{selectedSeat.price.toLocaleString()}원</p>
              </div>
              <button
                onClick={() => onSeatSelected(selectedSeat)}
                className="px-5 py-2 bg-[#e8003d] dark:bg-[#ff2d55] text-white text-sm font-bold hover:bg-[#c20033] dark:hover:bg-[#e8003d] active:scale-95 transition-all"
              >
                선택 완료
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function PaymentStep({
  concert,
  seat,
  onConfirm,
  loading,
  error,
}: {
  concert: Concert;
  seat: Seat;
  onConfirm: () => void;
  loading: boolean;
  error: string | null;
}) {
  return (
    <div className="space-y-5">
      <p className="text-[10px] font-bold text-[#8e8e93] uppercase tracking-[0.2em] text-center">결제 확인</p>

      <div className="border border-[#e0e0e0] dark:border-[#2a2a2e] p-5 space-y-4">
        <h3 className="font-bold text-[#0a0a0a] dark:text-white text-sm">{concert.title}</h3>
        <div className="space-y-2.5 text-sm">
          {[
            { label: '아티스트', value: concert.artist },
            { label: '장소', value: concert.venue },
            { label: '좌석', value: `${seat.section}구역 ${seat.row}행 ${seat.number}번 (${seat.grade})` },
          ].map(({ label, value }) => (
            <div key={label} className="flex justify-between">
              <span className="text-[#8e8e93]">{label}</span>
              <span className="text-[#0a0a0a] dark:text-white font-medium">{value}</span>
            </div>
          ))}
        </div>
        <div className="border-t border-[#e0e0e0] dark:border-[#2a2a2e] pt-4 flex justify-between items-center">
          <span className="text-sm text-[#8e8e93]">결제 금액</span>
          <span className="text-2xl font-black text-[#e8003d] dark:text-[#ff2d55]">{seat.price.toLocaleString()}원</span>
        </div>
      </div>

      <div className="border-l-2 border-blue-400 pl-3 py-1">
        <p className="text-xs text-[#8e8e93]">학습용 프로젝트 — 실제 결제가 발생하지 않습니다.</p>
      </div>

      {error && (
        <div className="border-l-2 border-[#e8003d] pl-3 py-1">
          <p className="text-xs text-[#e8003d] dark:text-[#ff2d55]">{error}</p>
        </div>
      )}

      <button
        onClick={onConfirm}
        disabled={loading}
        className="w-full py-4 bg-[#e8003d] dark:bg-[#ff2d55] text-white font-bold text-sm hover:bg-[#c20033] dark:hover:bg-[#e8003d] disabled:opacity-50 disabled:cursor-not-allowed transition-all active:scale-[0.98]"
      >
        {loading ? (
          <span className="flex items-center justify-center gap-2">
            <span className="w-4 h-4 rounded-full border-2 border-white/30 border-t-white animate-spin" />
            결제 처리 중...
          </span>
        ) : (
          '결제하기'
        )}
      </button>
    </div>
  );
}

function CompleteStep({ bookingId, onDone }: { bookingId: number; onDone: () => void }) {
  return (
    <div className="flex flex-col items-center gap-8 py-10 text-center">
      <div className="w-20 h-20 bg-green-500/10 dark:bg-green-500/20 flex items-center justify-center">
        <svg className="w-10 h-10 text-green-500 dark:text-green-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2.5} d="M5 13l4 4L19 7" />
        </svg>
      </div>

      <div>
        <h2 className="text-2xl font-bold text-[#0a0a0a] dark:text-white mb-2">예매 완료!</h2>
        <p className="text-[#8e8e93] text-sm">티켓이 성공적으로 예매되었습니다</p>
      </div>

      <div className="border border-[#e0e0e0] dark:border-[#2a2a2e] px-10 py-6 w-full max-w-xs">
        <p className="text-[10px] font-bold text-[#8e8e93] uppercase tracking-[0.2em] mb-2">예매 번호</p>
        <p className="font-mono text-2xl font-bold text-[#e8003d] dark:text-[#ff2d55]">
          #{String(bookingId).padStart(6, '0')}
        </p>
      </div>

      <button
        onClick={onDone}
        className="w-full max-w-xs py-3.5 bg-[#e8003d] dark:bg-[#ff2d55] text-white font-bold text-sm hover:bg-[#c20033] dark:hover:bg-[#e8003d] active:scale-[0.98] transition-all"
      >
        예매 내역 보기
      </button>
    </div>
  );
}

export default function BookingRoom() {
  const { concertId } = useParams<{ concertId: string }>();
  const navigate = useNavigate();
  const location = useLocation();
  const id = Number(concertId);

  const queueToken = (location.state as { queueToken?: string | null })?.queueToken ?? null;

  const [step, setStep] = useState<Step>('SEAT_SELECT');
  const [concert, setConcert] = useState<Concert | null>(null);
  const [loading, setLoading] = useState(true);
  const [selectedSeat, setSelectedSeat] = useState<Seat | null>(null);
  const [bookingId, setBookingId] = useState<number | null>(null);
  const [paymentLoading, setPaymentLoading] = useState(false);
  const [paymentError, setPaymentError] = useState<string | null>(null);

  useEffect(() => {
    if (!id) return;
    setLoading(true);
    getConcertById(id)
      .then(setConcert)
      .catch(() => setConcert(null))
      .finally(() => setLoading(false));
  }, [id]);

  const handleSeatSelected = (seat: Seat) => {
    setSelectedSeat(seat);
    setStep('PAYMENT');
  };

  const handlePayment = async () => {
    if (!concert || !selectedSeat) return;
    setPaymentError(null);
    setPaymentLoading(true);
    try {
      const booking = await createBooking(
        { concertId: concert.id, seatId: selectedSeat.id },
        queueToken ?? undefined
      );
      setBookingId(booking.id);
      setStep('COMPLETE');
    } catch {
      setPaymentError('예매 요청에 실패했습니다. 좌석 상태를 확인한 뒤 다시 시도해 주세요.');
    } finally {
      setPaymentLoading(false);
    }
  };

  const stepOrder: Step[] = ['SEAT_SELECT', 'PAYMENT', 'COMPLETE'];
  const stepLabels: Record<Step, string> = {
    SEAT_SELECT: '좌석 선택',
    PAYMENT: '결제',
    COMPLETE: '완료',
  };
  const currentIdx = stepOrder.indexOf(step);

  if (loading) {
    return (
      <div className="min-h-[calc(100vh-4rem)] flex items-center justify-center">
        <div className="relative w-12 h-12">
          <div className="absolute inset-0 rounded-full border-4 border-[#e0e0e0] dark:border-[#2a2a2e]" />
          <div className="absolute inset-0 rounded-full border-4 border-t-[#e8003d] dark:border-t-[#ff2d55] animate-spin" />
        </div>
      </div>
    );
  }

  if (!concert) {
    return (
      <div className="min-h-[calc(100vh-4rem)] flex flex-col items-center justify-center gap-4">
        <p className="text-[#8e8e93]">콘서트 정보를 불러오지 못했습니다</p>
        <button onClick={() => navigate('/')} className="text-[#e8003d] dark:text-[#ff2d55] text-sm hover:underline">
          목록으로 돌아가기
        </button>
      </div>
    );
  }

  return (
    <div className="min-h-[calc(100vh-4rem)] bg-white dark:bg-[#0a0a0b]">
      <div className="mx-auto max-w-2xl px-4 sm:px-6 py-10">
        {/* Page header */}
        <div className="mb-8">
          <button
            onClick={() => navigate(`/concerts/${id}`)}
            className="flex items-center gap-1.5 text-xs text-[#8e8e93] hover:text-[#0a0a0a] dark:hover:text-white transition-colors group mb-5"
          >
            <svg className="w-3.5 h-3.5 group-hover:-translate-x-0.5 transition-transform" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 19l-7-7 7-7" />
            </svg>
            {concert.title}
          </button>

          <h1 className="font-display text-2xl font-bold text-[#0a0a0a] dark:text-white mb-5">예매</h1>

          {/* Step progress */}
          <div className="flex items-center">
            {stepOrder.map((s, idx) => (
              <div key={s} className="flex items-center flex-1">
                <div className="flex flex-col items-center">
                  <div className={`w-7 h-7 flex items-center justify-center text-xs font-bold transition-all ${
                    idx < currentIdx
                      ? 'bg-[#e8003d] dark:bg-[#ff2d55] text-white'
                      : idx === currentIdx
                      ? 'bg-[#e8003d] dark:bg-[#ff2d55] text-white ring-2 ring-[#e8003d]/30 dark:ring-[#ff2d55]/30 ring-offset-2 ring-offset-white dark:ring-offset-[#0a0a0b]'
                      : 'bg-[#f0f0f0] dark:bg-[#1c1c1f] text-[#8e8e93]'
                  }`}>
                    {idx < currentIdx ? (
                      <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={3} d="M5 13l4 4L19 7" />
                      </svg>
                    ) : (
                      idx + 1
                    )}
                  </div>
                  <span className={`text-xs mt-1.5 font-medium ${
                    idx === currentIdx
                      ? 'text-[#e8003d] dark:text-[#ff2d55]'
                      : idx < currentIdx
                      ? 'text-[#8e8e93]'
                      : 'text-[#c8c8c8] dark:text-[#3a3a3e]'
                  }`}>
                    {stepLabels[s]}
                  </span>
                </div>
                {idx < stepOrder.length - 1 && (
                  <div className={`flex-1 h-0.5 mx-2 mb-5 transition-all ${
                    idx < currentIdx
                      ? 'bg-[#e8003d] dark:bg-[#ff2d55]'
                      : 'bg-[#e0e0e0] dark:bg-[#2a2a2e]'
                  }`} />
                )}
              </div>
            ))}
          </div>
        </div>

        {/* Step content */}
        {step === 'SEAT_SELECT' && (
          <SeatSelectStep concert={concert} onSeatSelected={handleSeatSelected} />
        )}
        {step === 'PAYMENT' && selectedSeat && (
          <PaymentStep
            concert={concert}
            seat={selectedSeat}
            onConfirm={handlePayment}
            loading={paymentLoading}
            error={paymentError}
          />
        )}
        {step === 'COMPLETE' && bookingId !== null && (
          <CompleteStep bookingId={bookingId} onDone={() => navigate('/bookings')} />
        )}
      </div>
    </div>
  );
}
