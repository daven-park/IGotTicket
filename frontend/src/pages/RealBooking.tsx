import { initialCheckout, PaymentOptions, siteNames } from '../features/ticket/TicketUI';
import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, Navigate, useLocation, useNavigate, useParams } from 'react-router-dom';
import { createBooking } from '../api/booking';
import { getSeats } from '../api/concert';
import { getRealErrorCode, getRealResult, getRealRoom } from '../api/real';
import { Captcha } from '../features/real/booking/Captcha';
import { RoundPicker } from '../features/real/booking/RoundPicker';
import { SeatMap, ZoneMap, gradeColor, seatLabel } from '../features/real/booking/SeatMaps';
import { formatDuration, realNumber, roundLine } from '../features/real/briefing';
import { useServerOffset } from '../hooks/useServerOffset';
import type { Seat } from '../types/concert';
import type { QueueToken } from '../types/queue';
import type { RealRound, RealRoom, RealZone } from '../types/real';

const steps = ['관람일 및 회차', '좌석 선택', '가격', '예매 확인'] as const;
type Step = 0 | 1 | 2 | 3;
const secondary = 'min-h-11 border border-[#c7c7cc] bg-white px-3 text-sm font-semibold disabled:text-[#76767a]';
const primary = 'ticket-primary';
const windowStyle = 'min-h-dvh bg-[var(--wash)] px-3 py-4 font-logo text-[#0a0a0a] sm:px-4 sm:py-8';
const stepColors = {
  current: 'bg-[var(--ticket)] font-extrabold text-white',
  done: 'bg-[var(--wash)] font-bold text-[var(--ticket)]',
  upcoming: 'bg-[#f5f5f7] text-[#666]',
};

export default function RealBooking() {
  const { roomId } = useParams();
  const location = useLocation();
  const admission: QueueToken | undefined = location.state?.admission;
  // The previous queue API serialized UTC as a local date-time without a suffix.
  const timestamp = admission?.expiresAt?.replace(/(T\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?)$/, '$1Z');
  const admissionDeadline = Date.parse(timestamp ?? '');

  if (!admission?.token || !Number.isFinite(admissionDeadline)) {
    return <BookingMessage label="대기열 입장 권한이 필요합니다." roomId={Number(roomId)} />;
  }
  return <BookingLoader key={roomId} roomId={Number(roomId)} admission={admission} admissionDeadline={admissionDeadline} />;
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

function BookingLoader({ roomId, admission, admissionDeadline }: { roomId: number; admission: QueueToken; admissionDeadline: number }) {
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
  return <BookingWindow room={room} token={admission.token} expiresAt={Math.min(admissionDeadline, Date.parse(room.expiresAt))} />;
}

function BookingWindow({ room, token, expiresAt }: { room: Exclude<RealRoom, { status: 'CLOSED' }>; token: string; expiresAt: number }) {
  const { briefing, concertId, roomId } = room;
  const navigate = useNavigate();
  const { offset, failed: clockFailed } = useServerOffset();
  const [now, setNow] = useState(Date.now);
  const [checkout, setCheckout] = useState(initialCheckout);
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
  const stageRef = useRef<HTMLDivElement>(null);
  const focusExpiry = useCallback((heading: HTMLHeadingElement | null) => { heading?.focus(); }, []);
  const resultPath = `/real/${roomId}/result`;
  const clockPending = offset === null && !clockFailed;
  const clockOffset = offset ?? 0;
  const remaining = Math.max(0, Math.ceil((expiresAt - now - clockOffset) / 1000));
  const expired = remaining === 0;
  const canBook = !clockPending && !expired;
  const needsCaptcha = canBook && step === 1 && !verified && (briefing.flow !== 'melon' || zone !== undefined);
  const inventory = loadingSeats || seatLoadFailed ? undefined : seats;
  const selectedSeatLabel = seat ? `${seat.grade}석 ${seatLabel(seat)}` : '—';
  const displayPrice = seat ? `${realNumber.format(seat.price)}원` : '';

  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; };
  }, []);

  useEffect(() => {
    if (!needsCaptcha) stageRef.current?.focus();
  }, [step, zone, needsCaptcha, canBook]);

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

  function selectRound(value: RealRound | undefined) {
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
    if (submitting.current || !seat || step !== 3 || !verified || Date.now() + clockOffset >= expiresAt) return;
    submitting.current = true;
    setSubmission(true);
    setError('');
    try {
      const booking = await createBooking({ concertId, seatId: seat.id }, token);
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

  const header = (
    <header className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 ticket-mast px-4 py-2.5 text-sm">
      <strong>{siteNames[briefing.flow]}</strong>
      <h1 className="min-w-0 [overflow-wrap:anywhere] font-bold">예매, {briefing.title}</h1>
      <div className="flex items-center gap-2 text-sm">
        <span id="remaining-label">예매 가능 시간</span>
        <span role="timer" aria-labelledby="remaining-label" className="ticket-timer font-mono font-bold">{clockPending ? '—' : formatDuration(remaining * 1000)}</span>
      </div>
    </header>
  );

  if (!canBook) {
    return (
      <main data-ticket={briefing.flow} data-real-theme="" className={windowStyle}>
        <div className="mx-auto max-w-[1040px] bg-white shadow-[0_16px_48px_#0007]">
          {header}
          {clockPending ? (
            <p role="status" className="p-6 text-sm">서버 시각을 확인하는 중입니다.</p>
          ) : (
            <section className="space-y-4 p-5 sm:p-8">
              {submission ? (
                <p role="status">예매 확정 결과를 확인하는 중입니다.</p>
              ) : (
                <>
                  <h2 ref={focusExpiry} role="alert" tabIndex={-1} className="text-lg font-extrabold text-rose-700">예매 가능 시간이 지났습니다.</h2>
                  <p className="text-sm text-[#555]">다시 시도하려면 공연 상세에서 예매 가능 여부를 확인해 주세요.</p>
                  <div className="flex flex-wrap gap-2">
                    <Link to={resultPath} replace className={`${primary} inline-flex items-center text-sm`}>결과 보기</Link>
                    <Link to={`/real/${roomId}`} replace className={`${secondary} inline-flex items-center`}>공연 상세로 돌아가기</Link>
                  </div>
                </>
              )}
            </section>
          )}
        </div>
      </main>
    );
  }

  return (
    <main data-ticket={briefing.flow} data-real-theme="" className={windowStyle}>
      <div className="mx-auto max-w-[1040px]" inert={needsCaptcha}>
        <div className="bg-white shadow-[0_16px_48px_#0007]">
          {header}
          <nav aria-label="예매 단계">
            <ol className="grid grid-cols-4 border-b border-[#e0e0e0] text-center">
              {steps.map((label, index) => (
                <li key={label} aria-current={index === step ? 'step' : undefined}
                  className={`flex min-w-0 flex-wrap items-center justify-center gap-x-1 px-1 py-3.5 text-xs sm:text-sm ${stepColors[index === step ? 'current' : index < step ? 'done' : 'upcoming']}`}>
                  <span>{index + 1}</span> <span>{label}</span>
                  {index !== step && <span className="sr-only">{index < step ? '완료' : '예정'}</span>}
                </li>
              ))}
            </ol>
          </nav>
          <div className="grid md:min-h-[640px] md:grid-cols-[minmax(0,1fr)_minmax(248px,29%)]">
            <div ref={stageRef} tabIndex={-1} role="group" aria-label={steps[step]} className="min-w-0 space-y-4 p-4 focus:outline-none sm:p-7">
              <p className="border-l-2 border-[var(--ticket)] bg-[var(--wash)] px-3 py-2 text-sm font-semibold">남은 시간 안에 예매 확정까지 완료해 주세요.</p>
              {error && <p role="alert" className="rounded bg-rose-50 p-3 text-sm text-rose-800">{error}</p>}
              <div>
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
                  <section className="space-y-5">
                    <h2 className="text-lg font-extrabold">가격을 선택하세요</h2>
                    <table className="w-full border border-[#e0e0e0] text-left text-sm">
                      <thead className="bg-[#f5f5f7] text-[#555]">
                        <tr>
                          <th scope="col" className="px-3 py-3">권종</th>
                          <th scope="col" className="px-3 py-3">가격</th>
                          <th scope="col" className="px-3 py-3">매수</th>
                        </tr>
                      </thead>
                      <tbody>
                        <tr>
                          <td className="px-3 py-4">일반, {seat.grade}석</td>
                          <td className="px-3 py-4">{displayPrice}</td>
                          <td className="px-3 py-4"><span className="border border-[#c7c7cc] px-2 py-1.5">1매</span></td>
                        </tr>
                      </tbody>
                    </table>
                    <p className="text-sm text-[#666]">연습 서비스라 결제는 없습니다. 가격은 표시용입니다.</p>
                  </section>
                )}
                {step === 3 && round && seat && (
                  <section aria-labelledby="booking-confirmation" className="space-y-5">
                    <h2 id="booking-confirmation" className="text-lg font-extrabold">예매 내용을 확인하세요</h2>
                    <dl className="border-t border-[#0a0a0a] text-sm [&>div]:grid [&>div]:grid-cols-[5rem_minmax(0,1fr)] [&>div]:border-b [&>div]:border-[#e0e0e0] [&>div]:py-3 [&_dd]:[overflow-wrap:anywhere] [&_dt]:text-[#666]">
                      <div><dt>공연</dt><dd>{briefing.title}</dd></div>
                      <div><dt>일시</dt><dd>{roundLine(round)}</dd></div>
                      <div><dt>좌석</dt><dd>{selectedSeatLabel}</dd></div>
                      <div><dt>가격</dt><dd>일반 1매, {displayPrice}</dd></div>
                    </dl>
                    {briefing.flow !== 'yes24' && <PaymentOptions value={checkout} onChange={setCheckout} />}
                    <p className="text-sm text-[#666]">예매 확정을 누르면 좌석이 확정되고 결과가 나옵니다.</p>
                  </section>
                )}
              </div>
            </div>

            <aside aria-label="예매 정보" className="flex min-w-0 flex-col gap-[18px] border-t border-[#e0e0e0] bg-[#f9f9fb] p-4 md:border-l md:border-t-0 sm:p-6">
              <div className="flex items-start gap-3">
                <div aria-hidden="true"
                  className="flex aspect-[3/4] w-[72px] shrink-0 items-end break-all bg-[var(--ticket)] p-2 text-xs font-extrabold leading-tight text-white">
                  {briefing.title}
                </div>
                <div className="min-w-0 [overflow-wrap:anywhere]">
                  <h2 className="text-sm font-extrabold">{briefing.title}</h2>
                  <p className="mt-1 text-sm text-[#666]">{briefing.venue}</p>
                </div>
              </div>
              <div className="border-t border-[#e0e0e0] pt-3.5">
                <h3 className="mb-2 text-sm font-extrabold">좌석 등급 / 잔여석</h3>
                <dl className="space-y-2 text-sm">
                  {(['VIP', 'R', 'S'] as const).map((grade) => {
                    const entries = inventory?.filter((entry) => entry.grade === grade);
                    const available = entries?.filter((entry) => entry.status === 'AVAILABLE').length;
                    const prices = [...new Set(entries?.map((entry) => `${realNumber.format(entry.price)}원`))].join(', ');
                    return (
                      <div key={grade} className="flex justify-between gap-2">
                        <dt>
                          <span aria-hidden="true" className={`mr-1.5 inline-block size-2.5 ${gradeColor[grade]}`} />
                          {grade}석 <span>{prices || '—'}</span>
                        </dt>
                        <dd className="shrink-0 font-bold">{available === undefined ? '—' : `${realNumber.format(available)}석`}</dd>
                      </div>
                    );
                  })}
                </dl>
              </div>
              <dl className="grid grid-cols-[4.5rem_minmax(0,1fr)] gap-2 border-t border-[#e0e0e0] pt-3.5 text-sm [&_dd]:font-bold [&_dt]:text-[#666]">
                <dt>일시</dt><dd>{round ? roundLine(round) : '—'}</dd>
                <dt>선택 좌석</dt><dd>{selectedSeatLabel}</dd>
              </dl>
              <div className="mt-auto grid grid-cols-[1fr_2fr] gap-2">
                <button type="button" className={secondary} onClick={previous} disabled={step === 0 || submission || loadingSeats}>이전</button>
                {step === 3 ? (
                  <button type="button" className={primary} onClick={() => void confirm()} disabled={submission}>
                    {submission ? '예매 확인 중' : '예매 확정'}
                  </button>
                ) : (
                  <button type="button" className={primary} onClick={next} disabled={submission || (step === 0 && !round) || (step === 1 && (!seat || loadingSeats || seatLoadFailed))}>{step === 1 ? '좌석 선택 완료' : '다음 단계'}</button>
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
