import { useState, useEffect, useCallback, useRef } from 'react';
import { useParams } from 'react-router-dom';
import { Concert, Seat, SeatGrade } from '../types/concert';
import { QueueEnterResponse, QueueStatus } from '../types/queue';
import { getConcertById, getSeats, checkAvailability } from '../api/concert';
import { enterQueue, getQueueToken, exitQueue, replaceQueue, takeOverQueue } from '../api/queue';
import { createBooking } from '../api/booking';
import { useQueueSSE } from '../hooks/useQueueSSE';
import {
  clearQueueTabSession,
  getQueueClientId,
  queueTabStorageKey,
  readQueueTabSession,
  saveQueueTabSession,
} from '../utils/queueTab';

type Step = 'CHECKING' | 'WAITING' | 'ADMISSION_IN_PROGRESS' | 'SEAT_SELECT' | 'PAYMENT' | 'COMPLETE';
type SectionId = 'A' | 'B' | 'C' | 'D';

// Dummy concert data fallback
const DUMMY_CONCERTS: Record<number, Concert> = {
  1: { id: 1, title: '아이유 콘서트 HEREH', artist: '아이유 (IU)', venue: '서울 올림픽주경기장', concertDate: '2026-07-12T19:00:00', totalSeats: 8000, availableSeats: 342, price: 154000, status: 'AVAILABLE' },
  2: { id: 2, title: 'BTS PERMISSION TO DANCE', artist: 'BTS', venue: '잠실 실내체육관', concertDate: '2026-08-05T18:00:00', totalSeats: 12000, availableSeats: 0, price: 198000, status: 'SOLD_OUT' },
  3: { id: 3, title: 'NewJeans 뉴진스 팬미팅', artist: '뉴진스 (NewJeans)', venue: 'KSPO DOME', concertDate: '2026-07-25T19:30:00', totalSeats: 6000, availableSeats: 1204, price: 132000, status: 'AVAILABLE' },
  4: { id: 4, title: 'BLACKPINK WORLD TOUR', artist: 'BLACKPINK', venue: '고척 스카이돔', concertDate: '2026-09-13T19:00:00', totalSeats: 15000, availableSeats: 2880, price: 176000, status: 'AVAILABLE' },
  5: { id: 5, title: 'Stray Kids DOMINÓ', artist: 'Stray Kids', venue: '수원월드컵경기장', concertDate: '2026-08-22T18:30:00', totalSeats: 9500, availableSeats: 560, price: 143000, status: 'AVAILABLE' },
  6: { id: 6, title: 'aespa MY WORLD TOUR', artist: 'aespa', venue: '인천 문학경기장', concertDate: '2026-10-04T19:00:00', totalSeats: 7000, availableSeats: 3100, price: 121000, status: 'AVAILABLE' },
  7: { id: 7, title: '임영웅 IM HERO CONCERT', artist: '임영웅', venue: '부산 사직야구장', concertDate: '2026-07-18T18:00:00', totalSeats: 20000, availableSeats: 0, price: 110000, status: 'SOLD_OUT' },
  8: { id: 8, title: 'EXO EXIST', artist: 'EXO', venue: '서울 올림픽공원 88잔디마당', concertDate: '2026-11-01T19:00:00', totalSeats: 5500, availableSeats: 4200, price: 165000, status: 'AVAILABLE' },
  9: { id: 9, title: 'SEVENTEEN FOLLOW AGAIN', artist: 'SEVENTEEN', venue: 'KSPO DOME', concertDate: '2026-08-30T18:00:00', totalSeats: 6800, availableSeats: 88, price: 139000, status: 'AVAILABLE' },
  10: { id: 10, title: 'TWICE READY TO BE', artist: 'TWICE', venue: '고척 스카이돔', concertDate: '2026-12-06T19:00:00', totalSeats: 10000, availableSeats: 5500, price: 132000, status: 'AVAILABLE' },
};

// Generate dummy seats for a section
function generateDummySeats(concertId: number, section: SectionId, basePrice: number): Seat[] {
  const gradeMap: Record<SectionId, SeatGrade> = { A: 'VIP', B: 'R', C: 'S', D: 'A' };
  const priceMap: Record<SectionId, number> = {
    A: basePrice,
    B: Math.round(basePrice * 0.8),
    C: Math.round(basePrice * 0.65),
    D: Math.round(basePrice * 0.5),
  };
  const seats: Seat[] = [];
  let id = (section.charCodeAt(0) - 65) * 100 + 1;
  for (let row = 1; row <= 5; row++) {
    for (let num = 1; num <= 10; num++) {
      const rand = Math.random();
      const status = rand < 0.35 ? 'SOLD' : rand < 0.5 ? 'RESERVED' : 'AVAILABLE';
      seats.push({
        id: id++,
        concertId,
        section,
        row: String(row),
        number: num,
        grade: gradeMap[section],
        price: priceMap[section],
        status,
      });
    }
  }
  return seats;
}

function formatSeconds(sec: number) {
  const m = Math.floor(sec / 60);
  const s = sec % 60;
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
}

// --- Sub-components ---

function CheckingStep() {
  return (
    <div className="flex flex-col items-center justify-center flex-1 gap-6 py-16">
      <div className="relative w-16 h-16">
        <div className="absolute inset-0 rounded-full border-4 border-zinc-700" />
        <div className="absolute inset-0 rounded-full border-4 border-t-amber-400 animate-spin" />
      </div>
      <div className="text-center">
        <p className="text-white font-semibold text-lg mb-1">트래픽 확인 중</p>
        <p className="text-zinc-500 text-sm">잠시만 기다려주세요...</p>
      </div>
    </div>
  );
}

function WaitingStep({
  queueStatus,
  countdown,
}: {
  queueStatus: QueueStatus | null;
  countdown: number;
}) {
  const position = queueStatus?.position ?? 0;
  const total = queueStatus?.totalWaiting ?? 1;
  const progress = total > 0 ? Math.max(0, Math.min(100, ((total - position) / total) * 100)) : 0;

  return (
    <div className="flex flex-col items-center justify-center flex-1 gap-8 py-8 px-6 text-center">
      {/* Queue number */}
      <div>
        <p className="text-xs font-bold text-zinc-500 uppercase tracking-widest mb-3">현재 대기 순번</p>
        <div className="relative inline-flex items-center justify-center">
          <div className="absolute inset-0 rounded-full bg-amber-500/10 animate-ping" />
          <div className="relative bg-zinc-900 border-2 border-amber-500/40 rounded-full w-40 h-40 flex items-center justify-center">
            <span className="font-mono text-6xl font-bold text-amber-400">
              {position.toLocaleString()}
            </span>
          </div>
        </div>
        <p className="text-sm text-zinc-500 mt-3">전체 {total.toLocaleString()}명 대기 중</p>
      </div>

      {/* Progress bar */}
      <div className="w-full max-w-sm">
        <div className="flex justify-between text-xs text-zinc-500 mb-2">
          <span>진행률</span>
          <span>{Math.round(progress)}%</span>
        </div>
        <div className="w-full h-2 bg-zinc-800 rounded-full overflow-hidden">
          <div
            className="h-full bg-gradient-to-r from-amber-500 to-amber-300 rounded-full transition-all duration-1000"
            style={{ width: `${progress}%` }}
          />
        </div>
      </div>

      {/* Countdown */}
      <div className="bg-zinc-900 border border-zinc-800 rounded-2xl px-8 py-5">
        <p className="text-xs text-zinc-500 mb-2">예상 대기 시간</p>
        <p className="font-mono text-4xl font-bold text-white">{formatSeconds(countdown)}</p>
      </div>

      <p className="text-xs text-zinc-600 max-w-xs">
        창을 닫지 마세요. 순서가 되면 자동으로 좌석 선택 화면으로 이동합니다.
      </p>
    </div>
  );
}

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

  const sections: { id: SectionId; label: string; grade: SeatGrade; color: string }[] = [
    { id: 'A', label: 'A구역', grade: 'VIP', color: 'border-amber-500 text-amber-400 bg-amber-500/10' },
    { id: 'B', label: 'B구역', grade: 'R', color: 'border-rose-500 text-rose-400 bg-rose-500/10' },
    { id: 'C', label: 'C구역', grade: 'S', color: 'border-blue-500 text-blue-400 bg-blue-500/10' },
    { id: 'D', label: 'D구역', grade: 'A', color: 'border-emerald-500 text-emerald-400 bg-emerald-500/10' },
  ];

  const handleSectionSelect = async (sectionId: SectionId) => {
    setSelectedSection(sectionId);
    setSelectedSeat(null);
    setLoadingSeats(true);
    try {
      // TODO: Phase 1 이후 실제 API 연동
      const data = await getSeats(concert.id);
      setSeats(data.filter((s) => s.section === sectionId));
    } catch {
      setSeats(generateDummySeats(concert.id, sectionId, concert.price));
    } finally {
      setLoadingSeats(false);
    }
  };

  const seatStatusColor = (seat: Seat) => {
    if (seat.status === 'SOLD') return 'bg-zinc-700 cursor-not-allowed opacity-40';
    if (seat.status === 'RESERVED') return 'bg-zinc-600 cursor-not-allowed opacity-50';
    if (selectedSeat?.id === seat.id) return 'bg-amber-500 text-black scale-110';
    return 'bg-zinc-800 hover:bg-amber-500/40 hover:scale-105 cursor-pointer';
  };

  return (
    <div className="flex flex-col flex-1 gap-4 py-4 px-4">
      <p className="text-xs font-bold text-zinc-500 uppercase tracking-widest text-center">구역 선택</p>

      {/* Section picker */}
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
              className={`border rounded-xl p-4 text-left transition-all duration-200 ${
                selectedSection === sec.id ? sec.color : 'border-zinc-700 hover:border-zinc-500'
              }`}
            >
              <div className="flex items-center justify-between mb-1">
                <span className="font-bold text-sm text-white">{sec.label}</span>
                <span className={`text-xs font-bold px-2 py-0.5 rounded-full ${
                  selectedSection === sec.id ? '' : 'text-zinc-500'
                }`}>{sec.grade}</span>
              </div>
              <p className="text-xs text-zinc-500">{price.toLocaleString()}원</p>
            </button>
          );
        })}
      </div>

      {/* Seat grid */}
      {selectedSection && (
        <div className="flex-1">
          <div className="bg-zinc-900 border border-zinc-800 rounded-2xl p-4">
            {/* Stage indicator */}
            <div className="text-center mb-4">
              <div className="inline-block bg-zinc-700 text-zinc-400 text-xs px-8 py-1.5 rounded-full font-semibold tracking-widest">
                STAGE
              </div>
            </div>

            {loadingSeats ? (
              <div className="flex justify-center py-8">
                <div className="w-8 h-8 rounded-full border-2 border-zinc-700 border-t-amber-400 animate-spin" />
              </div>
            ) : (
              <>
                <div className="grid gap-1.5" style={{ gridTemplateColumns: 'repeat(10, 1fr)' }}>
                  {seats.map((seat) => (
                    <button
                      key={seat.id}
                      disabled={seat.status !== 'AVAILABLE'}
                      onClick={() => seat.status === 'AVAILABLE' && setSelectedSeat(seat)}
                      className={`aspect-square rounded-md text-xs font-mono transition-all duration-150 ${seatStatusColor(seat)}`}
                      title={`${seat.row}행 ${seat.number}번 — ${seat.price.toLocaleString()}원`}
                    >
                      {seat.number}
                    </button>
                  ))}
                </div>

                {/* Legend */}
                <div className="flex gap-4 justify-center mt-4 text-xs text-zinc-500">
                  <div className="flex items-center gap-1.5"><div className="w-3 h-3 rounded bg-zinc-800" />가능</div>
                  <div className="flex items-center gap-1.5"><div className="w-3 h-3 rounded bg-amber-500" />선택</div>
                  <div className="flex items-center gap-1.5"><div className="w-3 h-3 rounded bg-zinc-700 opacity-50" />불가</div>
                </div>
              </>
            )}
          </div>

          {/* Selected seat info */}
          {selectedSeat && (
            <div className="mt-3 bg-amber-500/10 border border-amber-500/30 rounded-xl p-4 flex items-center justify-between">
              <div>
                <p className="text-sm font-bold text-white">
                  {selectedSection}구역 {selectedSeat.row}행 {selectedSeat.number}번
                </p>
                <p className="text-xs text-amber-400">{selectedSeat.price.toLocaleString()}원</p>
              </div>
              <button
                onClick={() => onSeatSelected(selectedSeat)}
                className="px-4 py-2 bg-amber-500 text-black text-sm font-bold rounded-xl hover:bg-amber-400 active:scale-95 transition-all"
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
}: {
  concert: Concert;
  seat: Seat;
  onConfirm: () => void;
  loading: boolean;
}) {
  return (
    <div className="flex flex-col flex-1 gap-5 py-4 px-4">
      <p className="text-xs font-bold text-zinc-500 uppercase tracking-widest text-center">결제 확인</p>

      {/* Order summary */}
      <div className="bg-zinc-900 border border-zinc-800 rounded-2xl p-5 space-y-4">
        <h3 className="font-bold text-white text-sm">{concert.title}</h3>
        <div className="space-y-2 text-sm">
          <div className="flex justify-between text-zinc-400">
            <span>아티스트</span>
            <span className="text-white">{concert.artist}</span>
          </div>
          <div className="flex justify-between text-zinc-400">
            <span>장소</span>
            <span className="text-white">{concert.venue}</span>
          </div>
          <div className="flex justify-between text-zinc-400">
            <span>좌석</span>
            <span className="text-white">{seat.section}구역 {seat.row}행 {seat.number}번 ({seat.grade})</span>
          </div>
        </div>
        <div className="border-t border-zinc-700 pt-4 flex justify-between items-center">
          <span className="text-sm text-zinc-400">결제 금액</span>
          <span className="text-xl font-bold text-amber-400">{seat.price.toLocaleString()}원</span>
        </div>
      </div>

      {/* Dummy payment notice */}
      <div className="bg-blue-500/10 border border-blue-500/20 rounded-xl px-4 py-3">
        <p className="text-xs text-blue-400">
          학습용 프로젝트 — 실제 결제가 발생하지 않습니다.
        </p>
      </div>

      <div className="mt-auto">
        <button
          onClick={onConfirm}
          disabled={loading}
          className="w-full py-4 rounded-xl bg-amber-500 text-black font-bold hover:bg-amber-400 disabled:opacity-50 disabled:cursor-not-allowed transition-all active:scale-95 shadow-lg shadow-amber-500/20"
        >
          {loading ? (
            <span className="flex items-center justify-center gap-2">
              <span className="w-4 h-4 rounded-full border-2 border-black/30 border-t-black animate-spin" />
              결제 처리 중...
            </span>
          ) : (
            '결제하기'
          )}
        </button>
      </div>
    </div>
  );
}

function CompleteStep({ bookingId, onClose }: { bookingId: number; onClose: () => void }) {
  return (
    <div className="flex flex-col items-center justify-center flex-1 gap-8 py-8 px-6 text-center">
      {/* Success animation */}
      <div className="relative">
        <div className="w-24 h-24 rounded-full bg-green-500/20 flex items-center justify-center">
          <svg className="w-12 h-12 text-green-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2.5} d="M5 13l4 4L19 7" />
          </svg>
        </div>
      </div>

      <div>
        <h2 className="text-2xl font-bold text-white mb-2">예매 완료!</h2>
        <p className="text-zinc-400 text-sm">티켓이 성공적으로 예매되었습니다</p>
      </div>

      <div className="bg-zinc-900 border border-zinc-800 rounded-2xl px-8 py-5 w-full max-w-xs">
        <p className="text-xs text-zinc-500 mb-2">예매 번호</p>
        <p className="font-mono text-2xl font-bold text-amber-400">#{String(bookingId).padStart(6, '0')}</p>
      </div>

      <button
        onClick={onClose}
        className="w-full max-w-xs py-4 rounded-xl bg-amber-500 text-black font-bold hover:bg-amber-400 active:scale-95 transition-all"
      >
        창 닫기
      </button>
    </div>
  );
}

function AdmissionInProgressStep({ onTakeOver, onReplace }: { onTakeOver: () => void; onReplace: () => void }) {
  return (
    <div className="flex flex-col items-center justify-center flex-1 gap-6 py-16 px-6 text-center">
      <div>
        <p className="text-white font-semibold text-lg mb-2">다른 탭에서 예매 진행 중</p>
        <p className="text-zinc-500 text-sm">같은 대기열의 입장 토큰은 한 탭에서만 사용할 수 있습니다.</p>
      </div>
      <button onClick={onTakeOver} className="w-full max-w-xs py-3 rounded-xl bg-amber-500 text-black font-bold">
        이 창에서 예매 이어서 진행
      </button>
      <button onClick={onReplace} className="text-sm text-zinc-400 underline underline-offset-4">
        기존 권한을 포기하고 새 대기열로 이동
      </button>
    </div>
  );
}

// --- Main BookingRoom ---
export default function BookingRoom() {
  const { concertId } = useParams<{ concertId: string }>();
  const id = Number(concertId);

  const [step, setStep] = useState<Step>('CHECKING');
  const [concert, setConcert] = useState<Concert | null>(null);
  const [queueUuid, setQueueUuid] = useState<string | null>(null);
  const [queueStatus, setQueueStatus] = useState<QueueStatus | null>(null);
  const [queueToken, setQueueToken] = useState<string | null>(null);
  const [selectedSeat, setSelectedSeat] = useState<Seat | null>(null);
  const [bookingId, setBookingId] = useState<number | null>(null);
  const [paymentLoading, setPaymentLoading] = useState(false);
  const [countdown, setCountdown] = useState(0);
  const countdownRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const queueChannelRef = useRef<BroadcastChannel | null>(null);
  const clientIdRef = useRef(getQueueClientId());
  const isQueueOwnerRef = useRef(false);
  const clientId = clientIdRef.current;

  const applyQueueEntry = useCallback((entry: QueueEnterResponse, broadcast = true) => {
    setQueueUuid(entry.uuid);
    setQueueStatus({
      uuid: entry.uuid,
      position: entry.position ?? 0,
      totalWaiting: entry.totalWaiting ?? 0,
      estimatedWaitSeconds: entry.estimatedWaitSeconds ?? 0,
      status: entry.status,
    });
    setCountdown(entry.estimatedWaitSeconds ?? 0);
    isQueueOwnerRef.current = entry.owner;
    saveQueueTabSession(id, { uuid: entry.uuid, ownerClientId: entry.ownerClientId });
    if (broadcast) {
      queueChannelRef.current?.postMessage({ type: 'QUEUE_SESSION_UPDATED', entry });
    }
  }, [id]);

  useEffect(() => {
    const channel = new BroadcastChannel(`ticketvault-queue:${id}`);
    queueChannelRef.current = channel;
    channel.onmessage = (event: MessageEvent<{ type: string; entry: QueueEnterResponse }>) => {
      if (event.data.type === 'QUEUE_SESSION_UPDATED') applyQueueEntry(event.data.entry, false);
    };

    const onStorage = (event: StorageEvent) => {
      if (event.key !== queueTabStorageKey(id)) return;
      const session = readQueueTabSession(id);
      if (!session) return;
      setQueueUuid(session.uuid);
      isQueueOwnerRef.current = session.ownerClientId === clientId;
    };
    window.addEventListener('storage', onStorage);
    return () => {
      channel.close();
      queueChannelRef.current = null;
      window.removeEventListener('storage', onStorage);
    };
  }, [applyQueueEntry, clientId, id]);

  // Load concert info
  useEffect(() => {
    if (!id) return;
    (async () => {
      try {
        const data = await getConcertById(id);
        setConcert(data);
      } catch {
        setConcert(DUMMY_CONCERTS[id] ?? null);
      }
    })();
  }, [id]);

  // Check availability on mount
  useEffect(() => {
    if (!id) return;
    (async () => {
      try {
        // TODO: Phase 4 이후 실제 availability check
        await checkAvailability(id);
        // If no 429, go straight to seat select
        setStep('SEAT_SELECT');
      } catch (err: unknown) {
        const status = (err as { response?: { status?: number } })?.response?.status;
        if (status === 429) {
          // Enter queue
          try {
            const qRes = await enterQueue({ concertId: id, clientId });
            applyQueueEntry(qRes);
            setStep('WAITING');
          } catch {
            setStep('SEAT_SELECT');
          }
        } else {
          setStep('SEAT_SELECT');
        }
      }
    })();
  }, [applyQueueEntry, clientId, id]);

  // SSE / polling for queue status
  const handleQueueUpdate = useCallback(async (status: QueueStatus) => {
    setQueueStatus(status);
    setCountdown(status.estimatedWaitSeconds);

    if (status.status === 'READY') {
      const storedSession = readQueueTabSession(id);
      const isOwner = isQueueOwnerRef.current
        || (storedSession?.uuid === status.uuid && storedSession.ownerClientId === clientId);
      if (!isOwner) {
        setStep('ADMISSION_IN_PROGRESS');
        return;
      }
      try {
        const tokenRes = await getQueueToken(status.uuid, clientId);
        setQueueToken(tokenRes.token);
        setStep('SEAT_SELECT');
      } catch {
        setStep('ADMISSION_IN_PROGRESS');
      }
    } else if (status.status === 'EXPIRED') {
      try {
        const qRes = await enterQueue({ concertId: id, clientId });
        applyQueueEntry(qRes);
      } catch {
        setStep('ADMISSION_IN_PROGRESS');
      }
    }
  }, [applyQueueEntry, clientId, id]);

  useQueueSSE(step === 'WAITING' ? queueUuid : null, handleQueueUpdate);

  // Countdown timer
  useEffect(() => {
    if (step !== 'WAITING') {
      if (countdownRef.current) clearInterval(countdownRef.current);
      return;
    }
    countdownRef.current = setInterval(() => {
      setCountdown((prev) => Math.max(0, prev - 1));
    }, 1000);
    return () => {
      if (countdownRef.current) clearInterval(countdownRef.current);
    };
  }, [step]);

  const handleSeatSelected = (seat: Seat) => {
    setSelectedSeat(seat);
    setStep('PAYMENT');
  };

  const handlePayment = async () => {
    if (!concert || !selectedSeat) return;
    setPaymentLoading(true);
    try {
      // Simulate 3-second payment processing
      await new Promise((resolve) => setTimeout(resolve, 3000));
      // TODO: Phase 1 이후 실제 API 연동
      const booking = await createBooking(
        { concertId: concert.id, seatId: selectedSeat.id },
        queueToken ?? undefined
      );
      setBookingId(booking.id);
      setStep('COMPLETE');
    } catch {
      // Dummy: use random booking id
      setBookingId(Math.floor(Math.random() * 900000) + 100000);
      setStep('COMPLETE');
    } finally {
      setPaymentLoading(false);
    }
  };

  const handleTakeOver = async () => {
    if (!queueUuid) return;
    const entry = await takeOverQueue({ uuid: queueUuid, clientId });
    applyQueueEntry(entry);
    if (entry.status === 'READY') {
      const token = await getQueueToken(entry.uuid, clientId);
      setQueueToken(token.token);
      setStep('SEAT_SELECT');
    }
  };

  const handleReplace = async () => {
    if (!queueUuid) return;
    if (!window.confirm('기존 입장 권한을 포기하고 새 대기열로 이동할까요? 기존 순번은 복구할 수 없습니다.')) return;
    const entry = await replaceQueue({ uuid: queueUuid, concertId: id, clientId });
    applyQueueEntry(entry);
    setStep('WAITING');
  };

  const handleClose = () => {
    // Notify opener window
    if (window.opener) {
      window.opener.postMessage(
        { type: 'BOOKING_COMPLETE', bookingId },
        window.location.origin
      );
    }
    // Exit queue if still in it
    if (queueUuid) {
      exitQueue(queueUuid).catch(() => {});
      clearQueueTabSession(id);
    }
    window.close();
  };

  const stepLabels: Record<Step, string> = {
    CHECKING: '확인 중',
    WAITING: '대기 중',
    ADMISSION_IN_PROGRESS: '다른 탭 진행 중',
    SEAT_SELECT: '좌석 선택',
    PAYMENT: '결제',
    COMPLETE: '완료',
  };

  const stepOrder: Step[] = ['WAITING', 'SEAT_SELECT', 'PAYMENT', 'COMPLETE'];
  const currentIdx = stepOrder.indexOf(step);

  return (
    <div className="min-h-screen bg-[#0a0a0f] flex flex-col">
      {/* Header */}
      <header className="border-b border-zinc-800 px-5 py-4">
        <div className="flex items-center justify-between">
          <span className="font-display text-sm font-bold text-white">
            TICKET<span className="text-amber-400">VAULT</span>
          </span>
          {concert && (
            <span className="text-xs text-zinc-500 truncate max-w-[200px]">{concert.title}</span>
          )}
        </div>

        {/* Step progress bar — only after CHECKING */}
        {step !== 'CHECKING' && (
          <div className="mt-4">
            <div className="flex items-center gap-0">
              {stepOrder.map((s, idx) => (
                <div key={s} className="flex items-center flex-1">
                  <div className="flex flex-col items-center">
                    <div className={`w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold transition-all ${
                      idx < currentIdx
                        ? 'bg-amber-500 text-black'
                        : idx === currentIdx
                        ? 'bg-amber-500 text-black ring-2 ring-amber-500/30 ring-offset-2 ring-offset-[#0a0a0f]'
                        : 'bg-zinc-800 text-zinc-600'
                    }`}>
                      {idx < currentIdx ? (
                        <svg className="w-3 h-3" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={3} d="M5 13l4 4L19 7" />
                        </svg>
                      ) : (
                        idx + 1
                      )}
                    </div>
                    <span className={`text-xs mt-1 ${idx === currentIdx ? 'text-amber-400' : 'text-zinc-600'}`}>
                      {stepLabels[s]}
                    </span>
                  </div>
                  {idx < stepOrder.length - 1 && (
                    <div className={`flex-1 h-0.5 mx-1 mb-4 transition-all ${idx < currentIdx ? 'bg-amber-500' : 'bg-zinc-800'}`} />
                  )}
                </div>
              ))}
            </div>
          </div>
        )}
      </header>

      {/* Content */}
      <div className="flex flex-col flex-1 overflow-y-auto">
        {step === 'CHECKING' && <CheckingStep />}
        {step === 'WAITING' && (
          <WaitingStep queueStatus={queueStatus} countdown={countdown} />
        )}
        {step === 'ADMISSION_IN_PROGRESS' && (
          <AdmissionInProgressStep onTakeOver={handleTakeOver} onReplace={handleReplace} />
        )}
        {step === 'SEAT_SELECT' && concert && (
          <SeatSelectStep concert={concert} onSeatSelected={handleSeatSelected} />
        )}
        {step === 'PAYMENT' && concert && selectedSeat && (
          <PaymentStep
            concert={concert}
            seat={selectedSeat}
            onConfirm={handlePayment}
            loading={paymentLoading}
          />
        )}
        {step === 'COMPLETE' && bookingId !== null && (
          <CompleteStep bookingId={bookingId} onClose={handleClose} />
        )}
      </div>
    </div>
  );
}
