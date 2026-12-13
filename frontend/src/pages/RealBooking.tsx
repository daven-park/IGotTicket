import { useEffect, useRef, useState, type CSSProperties } from 'react';
import { Link, Navigate, useLocation, useNavigate, useParams } from 'react-router-dom';
import { createBooking } from '../api/booking';
import { getSeats } from '../api/concert';
import { getRealErrorCode, getRealResult, getRealRoom } from '../api/real';
import { Captcha } from '../features/real/booking/Captcha';
import { RoundPicker } from '../features/real/booking/RoundPicker';
import { SeatMap, ZoneMap, seatLabel } from '../features/real/booking/SeatMaps';
import { formatDuration, posterHue, realNumber, roundLine } from '../features/real/briefing';
import { useServerOffset } from '../hooks/useServerOffset';
import type { Seat } from '../types/concert';
import type { QueueToken } from '../types/queue';
import type { RealRound, RealRoom, RealZone } from '../types/real';

const steps = ['관람일 및 회차', '좌석 선택', '가격', '예매 확인'] as const;
type Step = 0 | 1 | 2 | 3;
const secondary = 'rounded border border-slate-300 px-4 py-2 text-sm font-semibold disabled:opacity-50';
const primary = 'rounded bg-indigo-700 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-800 disabled:opacity-50';

export default function RealBooking() {
  const { roomId } = useParams();
  const location = useLocation();
  const admission: QueueToken | undefined = location.state?.admission;

  if (!admission?.token || !Number.isFinite(Date.parse(admission.expiresAt))) {
    return <BookingMessage label="대기열 입장 권한이 필요합니다." roomId={Number(roomId)} />;
  }
  return <BookingLoader key={roomId} roomId={Number(roomId)} admission={admission} />;
}

function BookingMessage({ label, roomId }: { label: string; roomId: number }) {
  return (
    <main className="mx-auto max-w-4xl p-6">
      <p role="alert">{label}</p>
      <Link className="mt-4 inline-block underline" to={Number.isSafeInteger(roomId) && roomId > 0 ? `/real/${roomId}` : '/real'}>
        공연 상세로
      </Link>
    </main>
  );
}

function BookingLoader({ roomId, admission }: { roomId: number; admission: QueueToken }) {
  const [room, setRoom] = useState<RealRoom>();
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    if (!Number.isSafeInteger(roomId) || roomId <= 0) return;
    let active = true;
    getRealRoom(roomId).then((value) => { if (active) setRoom(value); })
      .catch(() => { if (active) setFailed(true); });
    return () => { active = false; };
  }, [roomId]);

  if (failed || !Number.isSafeInteger(roomId) || roomId <= 0) {
    return <BookingMessage label="공연 정보를 불러오지 못했습니다." roomId={roomId} />;
  }
  if (!room) return <main className="p-6"><p role="status">예매 정보를 불러오는 중입니다.</p></main>;
  if (room.concertId !== admission.concertId) return <BookingMessage label="이 공연의 대기열 입장 권한이 필요합니다." roomId={roomId} />;
  if (room.status === 'CLOSED') return <Navigate to={`/real/${roomId}/result`} replace />;
  return <BookingWindow room={room} admission={admission} />;
}

function BookingWindow({ room, admission }: { room: Exclude<RealRoom, { status: 'CLOSED' }>; admission: QueueToken }) {
  const { briefing, concertId, roomId } = room;
  const navigate = useNavigate();
  const { offset } = useServerOffset();
  const [now, setNow] = useState(Date.now);
  const [step, setStep] = useState<Step>(0);
  const [round, setRound] = useState<RealRound>();
  const [zone, setZone] = useState<RealZone>();
  const [seat, setSeat] = useState<Seat>();
  const [seats, setSeats] = useState<Seat[]>();
  const [loadingSeats, setLoadingSeats] = useState(false);
  const [seatLoadFailed, setSeatLoadFailed] = useState(false);
  const [verified, setVerified] = useState(false);
  const [error, setError] = useState('');
  const [submission, setSubmission] = useState(false);
  const submitting = useRef(false);
  const mounted = useRef(false);
  const resultPath = `/real/${roomId}/result`;
  const expiresAt = Date.parse(admission.expiresAt);
  const remaining = Math.max(0, Math.ceil((expiresAt - now - (offset ?? 0)) / 1000));
  const expired = remaining === 0;
  const needsCaptcha = step === 1 && !verified && (briefing.flow !== 'melon' || zone !== undefined) && !expired;

  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; };
  }, []);

  useEffect(() => {
    const tick = () => setNow(Date.now());
    tick();
    const interval = window.setInterval(tick, 250);
    return () => window.clearInterval(interval);
  }, []);

  async function loadSeats() {
    setLoadingSeats(true);
    setSeatLoadFailed(false);
    try {
      const inventory = await getSeats(concertId);
      if (!mounted.current) return;
      if (!inventory.some((entry) => entry.status === 'AVAILABLE')) {
        const result = await getRealResult(roomId);
        if (!mounted.current) return;
        if (result.outcome !== 'NOT_FINISHED') {
          navigate(resultPath, { replace: true });
          return;
        }
      }
      setSeats(inventory);
    } catch {
      if (mounted.current) setSeatLoadFailed(true);
    } finally {
      if (mounted.current) setLoadingSeats(false);
    }
  }

  function selectRound(value: RealRound) {
    setRound(value);
    setError('');
    setSeat(undefined);
    setZone(undefined);
  }

  function previous() {
    setError('');
    if (step === 1) setStep(0);
    if (step === 2) {
      setStep(1);
      setSeat(undefined);
      void loadSeats();
    }
    if (step === 3) setStep(2);
  }

  function next() {
    setError('');
    if (step === 0 && round) {
      if (round.round !== briefing.targetRound) {
        setError('선택한 회차의 좌석이 없습니다');
        return;
      }
      setStep(1);
      void loadSeats();
    }
    if (step === 1 && seat && verified) setStep(2);
    if (step === 2) setStep(3);
  }

  async function confirm() {
    if (submitting.current || !seat || step !== 3 || !verified || Date.now() + (offset ?? 0) >= expiresAt) return;
    submitting.current = true;
    setSubmission(true);
    setError('');
    try {
      const booking = await createBooking({ concertId, seatId: seat.id }, admission.token);
      if (mounted.current) navigate(resultPath, { state: { bookingId: booking.id }, replace: true });
    } catch (failure) {
      if (!mounted.current) return;
      if (getRealErrorCode(failure) === 'REAL_ROOM_CLOSED') {
        navigate(resultPath, { replace: true });
        return;
      }
      const response = (failure as { response?: { status?: number; data?: { message?: string } } } | null)?.response;
      if (response?.status === 409) {
        setError(response.data?.message ?? '선택한 좌석이 이미 선점되었습니다. 다른 좌석을 선택해 주세요.');
        setSeat(undefined);
        setStep(1);
        await loadSeats();
      } else {
        setError(response?.data?.message ?? '예매를 확정하지 못했습니다. 다시 시도해 주세요.');
      }
    } finally {
      submitting.current = false;
      if (mounted.current) setSubmission(false);
    }
  }

  return (
    <main className="min-h-dvh bg-slate-100 text-slate-900">
      <div className="mx-auto max-w-5xl sm:p-4" inert={needsCaptcha}>
        <div className="bg-white shadow-sm sm:overflow-hidden sm:rounded-lg sm:border sm:border-slate-200">
          <header className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 bg-slate-900 px-4 py-4 text-white sm:px-6">
            <h1 className="min-w-0 break-words text-lg font-bold">{briefing.title}</h1>
            <div className="flex items-center gap-2 text-xs">
              <span id="remaining-label">예매 가능 시간</span>
              <span role="timer" aria-labelledby="remaining-label" className="font-mono text-base font-bold text-amber-200">{formatDuration(remaining * 1000)}</span>
            </div>
          </header>
          <nav aria-label="예매 단계">
            <ol className="grid grid-cols-4 border-b border-slate-200 bg-slate-50 text-center">
              {steps.map((label, index) => (
                <li key={label} aria-current={index === step ? 'step' : undefined}
                  className="flex min-w-0 flex-wrap items-center justify-center gap-x-1 border-b-2 border-transparent px-1 py-3 text-xs font-semibold text-slate-600 aria-[current=step]:border-indigo-600 aria-[current=step]:bg-indigo-50 aria-[current=step]:text-indigo-900">
                  <span>{index + 1}</span> <span>{label}</span>
                </li>
              ))}
            </ol>
          </nav>
          <div className="grid md:grid-cols-[minmax(0,1fr)_16rem]">
            <div className="min-w-0 space-y-4 p-4 sm:p-6">
              {expired && (
                <div className="space-y-2">
                  <p role="alert" className="font-semibold text-rose-700">예매 가능 시간이 지났습니다.</p>
                  <Link to={resultPath} className="text-sm underline">결과 보기</Link>
                </div>
              )}
              {error && <p role="alert" className="rounded bg-rose-50 p-3 text-sm text-rose-800">{error}</p>}
              <div inert={expired}>
                {step === 0 && <RoundPicker rounds={briefing.rounds} selected={round} onSelect={selectRound} />}
                {step === 1 && (
                  <>
                    {loadingSeats && <p role="status">좌석을 불러오는 중입니다.</p>}
                    {seatLoadFailed && !loadingSeats && (
                      <div className="space-y-2">
                        <p role="alert">좌석을 불러오지 못했습니다.</p>
                        <button type="button" className={secondary} onClick={() => void loadSeats()}>다시 시도</button>
                      </div>
                    )}
                    {seats && !needsCaptcha && !loadingSeats && !seatLoadFailed && (
                      <>
                        {zone ? (
                          <SeatMap seats={seats} zone={zone} selected={seat} onSelect={setSeat}
                            onZones={() => { setZone(undefined); setSeat(undefined); setError(''); }} />
                        ) : <ZoneMap seats={seats} onChoose={setZone} />}
                        <button type="button" className={`mt-4 ${secondary}`} onClick={() => { setSeat(undefined); void loadSeats(); }}>잔여석 새로고침</button>
                      </>
                    )}
                  </>
                )}
                {step === 2 && seat && (
                  <section className="space-y-4">
                    <h2 className="text-lg font-bold">가격 선택</h2>
                    <div className="flex flex-wrap justify-between gap-2 rounded border border-slate-200 p-4">
                      <span>{seat.grade}석</span>
                      <span>일반 1매</span>
                      <strong>{realNumber.format(seat.price)}원</strong>
                    </div>
                    <p className="text-sm text-slate-600">결제는 없습니다</p>
                  </section>
                )}
                {step === 3 && round && seat && (
                  <section className="space-y-4">
                    <h2 className="text-lg font-bold">예매 확인</h2>
                    <dl className="space-y-3 rounded border border-slate-200 p-4 text-sm">
                      <div><dt className="text-slate-600">관람 일시</dt><dd>{roundLine(round)}</dd></div>
                      <div><dt className="text-slate-600">좌석</dt><dd>{seat.grade}석 {seatLabel(seat)}</dd></div>
                      <div><dt className="text-slate-600">가격</dt><dd>일반 1매, {realNumber.format(seat.price)}원</dd></div>
                    </dl>
                  </section>
                )}
              </div>
            </div>

            <aside aria-label="예매 정보" className="min-w-0 space-y-4 border-t border-slate-200 bg-slate-50 p-4 md:border-l md:border-t-0">
              <div className="flex items-start gap-3">
                <div aria-hidden="true" style={{ '--poster-hue': posterHue(briefing.title) } as CSSProperties}
                  className="flex aspect-[3/4] w-16 shrink-0 items-end break-all rounded bg-[linear-gradient(145deg,hsl(var(--poster-hue)_65%_40%),#0f172a_75%)] p-1.5 text-[9px] font-bold leading-tight text-white">
                  {briefing.title}
                </div>
                <div className="min-w-0 break-words">
                  <h2 className="text-sm font-bold">{briefing.title}</h2>
                  <p className="mt-1 text-xs text-slate-600">{briefing.venue}</p>
                </div>
              </div>
              <div className="border-y border-slate-200 py-3">
                <h3 className="mb-2 text-sm font-bold">등급별 잔여석</h3>
                <dl className="grid grid-cols-3 gap-2 text-xs">
                  {(['VIP', 'R', 'S'] as const).map((grade) => (
                    <div key={grade}>
                      <dt className="font-semibold">{grade}석</dt>
                      <dd>{seats && !loadingSeats && !seatLoadFailed ? `${realNumber.format(seats.filter((entry) => entry.grade === grade && entry.status === 'AVAILABLE').length)}석` : '—'}</dd>
                    </div>
                  ))}
                </dl>
              </div>
              <dl className="space-y-2 text-sm">
                <div><dt className="font-semibold">선택 일시</dt><dd>{round ? roundLine(round) : '—'}</dd></div>
                <div><dt className="font-semibold">선택 좌석</dt><dd>{seat ? seatLabel(seat) : '—'}</dd></div>
              </dl>
              <div className="grid grid-cols-[auto_1fr] gap-2">
                <button type="button" className={secondary} onClick={previous} disabled={step === 0 || expired || submission || loadingSeats}>이전</button>
                {step === 3 ? (
                  <button type="button" className={primary} onClick={() => void confirm()} disabled={expired || submission}>
                    {submission ? '예매 확인 중' : '예매 확정'}
                  </button>
                ) : (
                  <button type="button" className={primary} onClick={next} disabled={expired || submission || (step === 0 && !round) || (step === 1 && (!seat || loadingSeats || seatLoadFailed))}>다음</button>
                )}
              </div>
            </aside>
          </div>
        </div>
      </div>
      {needsCaptcha && (
        <Captcha onVerified={() => setVerified(true)} onBack={() => {
          if (briefing.flow === 'melon') setZone(undefined);
          else setStep(0);
        }} />
      )}
    </main>
  );
}
