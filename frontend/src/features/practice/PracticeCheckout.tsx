import { useCallback, useEffect, useRef, useState } from 'react';
import { Captcha } from '../real/booking/Captcha';
import { PaymentOptions, QueueDisplay, initialCheckout } from '../ticket/TicketUI';
import { N } from './clickRank';
import { ticketGrade, type Concert } from './concertExamples';
import { available, seatName } from './competition';
import { GradeTable, SeatPicker, VenuePicker } from './VenuePicker';
import { venueSections, type Section } from './venueSeats';
import { CheckoutReport, type Times } from './CheckoutReport';
import './seatWindow.css';

type Props = { open: boolean; concert: Concert; session: number; rank: number; ms: number; onExit: () => void };
type Stage = 'queue' | 'verify' | 'zones' | 'seats' | 'price' | 'payment' | 'receipt';
const labels = ['좌석 선택', '가격 확인', '수령, 결제', '예매 완료'];
const stageIndex = { verify: 0, zones: 0, seats: 0, price: 1, payment: 2, receipt: 3 };
const number = new Intl.NumberFormat('ko-KR');
function SimulatedQueue({ open, rank, concert, ms, onReady }: Pick<Props, 'open' | 'rank' | 'concert' | 'ms'> & { onReady: () => void }) {
  const duration = 3000 + Math.round((rank - 1) / (N - 1) * 5000);
  const [remaining, setRemaining] = useState(duration);
  const left = useRef(duration);
  useEffect(() => {
    if (!open) return;
    const end = Date.now() + left.current;
    const timer = window.setInterval(() => setRemaining(Math.max(0, end - Date.now())), 100);
    const ready = window.setTimeout(onReady, left.current);
    return () => { left.current = Math.max(0, end - Date.now()); window.clearInterval(timer); window.clearTimeout(ready); };
  }, [open, onReady]);

  const fraction = remaining / duration;
  return (
    <div className="space-y-5">
      <QueueDisplay flow={concert.id} position={Math.ceil((rank - 1) * fraction) + 1}
        behind={N - rank} progress={Math.floor((1 - fraction) * 100)} seconds={Math.ceil(remaining / 1000)} />
      <div className="grid grid-cols-2 divide-x divide-slate-200 border-y border-slate-200 py-3 text-center text-sm">
        <p>예상 대기<strong className="block text-xl">{Math.ceil(remaining / 1000)}초</strong></p>
        <p>내 클릭<strong className="block text-xl">{(ms / 1000).toFixed(3)}초</strong></p>
      </div>
      <p className="text-center text-xs text-slate-500">클릭 순위로 만든 가상 대기열입니다. 대기 시간은 기록에 포함되지 않습니다.</p>
    </div>
  );
}

export default function PracticeCheckout({ open, concert, session, rank, ms, onExit }: Props) {
  const melon = concert.id === 'melon';
  const zoneFirst = melon || concert.id === 'link';
  const [stage, setStage] = useState<Stage>('queue');
  const [zone, setZone] = useState<Section>(() => venueSections(concert.venue)[0]);
  const [selected, setSelected] = useState(0);
  const [message, setMessage] = useState('');
  const [losses, setLosses] = useState(0);
  const [now, setNow] = useState(Date.now);
  const [deadline, setDeadline] = useState(0);
  const clock = useRef({ start: 0, mark: 0, times: { verification: 0, seats: 0, payment: 0 } as Times });
  const elapsed = (now - clock.current.start) / 1000;
  const stock = { rank, elapsed };
  const seat = selected ? `${zone.level} ${seatName(zone, selected)}` : '';
  function count(key: keyof Times) {
    const time = Date.now();
    clock.current.times[key] += time - clock.current.mark;
    clock.current.mark = time;
  }
  const [captcha, setCaptcha] = useState(false);
  const [checkout, setCheckout] = useState(initialCheckout);
  const dialog = useRef<HTMLDialogElement>(null);
  const panel = useRef<HTMLDivElement>(null);
  const { price, grade } = ticketGrade(concert, zone);
  const date = concert.dates[session];

  useEffect(() => {
    if (!open) return;
    const element = dialog.current!;
    element.showModal();
    return () => element.close();
  }, [open]);

  useEffect(() => {
    if (open && !captcha) {
      dialog.current!.scrollTop = 0;
      panel.current?.focus({ preventScroll: true });
    }
  }, [open, stage, captcha]);

  const release = useCallback((reason: string) => {
    const time = Date.now();
    clock.current.times.payment += time - clock.current.mark;
    clock.current.mark = time;
    setDeadline(0);
    if (reason) setSelected(0);
    setMessage(reason);
    setStage('seats');
  }, []);

  useEffect(() => {
    if (stage === 'queue' || stage === 'receipt') return;
    function tick() {
      const time = Date.now();
      setNow(time);
      if (deadline && time >= deadline) release('선점 시간이 만료되었습니다. 좌석을 다시 선택해 주세요.');
    }
    tick();
    const timer = window.setInterval(tick, 1000);
    return () => window.clearInterval(timer);
  }, [stage, deadline, release, open]);

  const admit = useCallback(() => {
    clock.current.start = clock.current.mark = Date.now();
    setStage(zoneFirst ? 'zones' : 'verify');
    setCaptcha(!zoneFirst);
  }, [zoneFirst]);

  function chooseZone(next: Section) {
    count('seats');
    setZone(next);
    setSelected(0);
    setStage('seats');
    setCaptcha(zoneFirst);
  }

  function confirm() {
    count('seats');
    const time = Date.now();
    setNow(time);
    if (!available(zone, rank, (time - clock.current.start) / 1000).includes(selected)) {
      setSelected(0);
      setLosses(value => value + 1);
      setMessage('이미 선택된 좌석입니다. 다른 좌석을 선택해 주세요.');
      return;
    }
    setDeadline(time + 60000);
    setStage('price');
  }

  function next() {
    if (Date.now() >= deadline) return release('선점 시간이 만료되었습니다. 좌석을 다시 선택해 주세요.');
    if (stage === 'price') return setStage('payment');
    count('payment');
    setDeadline(0);
    setStage('receipt');
  }

  const report = <CheckoutReport times={clock.current.times} ms={ms} losses={losses} />;
  if (!open && stage !== 'queue') return stage === 'receipt' ? report : null;

  return (
    <dialog ref={dialog} data-ticket={concert.id} aria-label="모의 예매" onCancel={onExit}
      className={`practice-checkout ${stage === 'queue' ? 'max-w-[470px]' : 'seat-window'}`}>
      <div inert={captcha}>
        <header className="ticket-mast flex items-center justify-between gap-2 px-4 py-3">
          <strong className="text-lg">{concert.site}</strong>
          <span className="text-sm">{stage === 'queue' ? '접속 대기 중' : '모의 예매'}</span>
          <button type="button" className="min-h-10 px-1 text-sm underline underline-offset-4" onClick={onExit}>클릭 기록 보기</button>
        </header>
        <div className="border-b border-slate-200 px-4 py-3 text-sm">
          <b>{concert.artist} – {concert.title}</b>
          <div className="mt-1 flex flex-wrap justify-between gap-x-3 text-slate-600"><span>{concert.venue}</span><span>{date}</span></div>
        </div>
        {stage !== 'queue' && <ol className="ticket-path">
          {labels.map((label, i) => <li key={label} aria-current={stageIndex[stage] === i ? 'step' : undefined}>{label}</li>)}
        </ol>}
        <div key={stage} ref={panel} tabIndex={-1} className="ticket-enter p-4 focus:outline-none sm:p-6">
          <div className={stage === 'queue' || stage === 'verify' || stage === 'receipt' ? '' : 'booking-layout'}>
            <div className="min-w-0">
              {message && <p role="alert" className="mb-3 bg-rose-50 p-3 text-sm text-rose-900">{message}</p>}
              {stage === 'queue' && <SimulatedQueue open={open} rank={rank} concert={concert} ms={ms}
                onReady={admit} />}
              {stage === 'verify' && <button className="ticket-primary w-full" onClick={() => setCaptcha(true)}>보안문자 입력하기</button>}
              {stage === 'zones' && <VenuePicker concert={concert} stock={stock} choose={chooseZone} />}
              {stage === 'seats' && !captcha && <SeatPicker concert={concert} stock={stock} section={zone}
                selected={selected} onSelect={id => { setMessage(''); setSelected(id); }}
                back={() => { setMessage(''); setSelected(0); setStage('zones'); }} />}
              {(stage === 'price' || stage === 'payment' || stage === 'receipt') && (
                <section className="space-y-4">
                  <h2 className="text-xl font-extrabold">{stage === 'receipt'
                    ? melon ? 'meron 예매 내역' : concert.site + ' 예매 확인서'
                    : stage === 'payment' ? '수령 방법과 결제 수단' : '가격 확인'}</h2>
                  {stage === 'receipt' ? (
                    <>
                      <table className="receipt-table">
                        <tbody>
                          <tr><th scope="row">좌석</th><td>{seat}</td></tr>
                          <tr><th scope="row">{grade}석 1매</th><td>{number.format(price)}원</td></tr>
                          <tr><th scope="row">수령 / 결제</th><td>{checkout.delivery} / {checkout.payment}</td></tr>
                          <tr><th scope="row">대기 순번</th><td>{number.format(rank)}번</td></tr>
                        </tbody>
                      </table>
                      <p className="text-sm">연습 예매입니다. 결제되지 않았고 입장권으로 쓸 수 없습니다.</p>
                      {report}
                      <button className="ticket-primary w-full" onClick={onExit}>결과로 돌아가기</button>
                    </>
                  ) : (
                    <>
                      {stage === 'price' && <p className="practice-order">관람일과 좌석, 금액을 확인해 주세요. 이전으로 돌아가면 선점한 좌석이 해제됩니다.</p>}
                      {stage === 'payment' && <PaymentOptions value={checkout} onChange={setCheckout} />}
                      <div className="grid grid-cols-[1fr_2fr] gap-3">
                        <button className="border border-slate-300" onClick={() => stage === 'price' ? release('') : setStage('price')}>이전</button>
                        <button className="ticket-primary" onClick={next}>
                          {stage === 'price' ? '다음 단계' : '모의 결제 완료'}
                        </button>
                      </div>
                    </>
                  )}
                </section>
              )}
            </div>
            {stage !== 'queue' && stage !== 'verify' && stage !== 'receipt' && (
              <aside className="booking-summary" data-stage={stage} aria-label="선택 내역">
                {(stage === 'zones' || stage === 'seats') && <GradeTable concert={concert} stock={stock} />}
                <div className="summary-seat">
                  <strong>선택 좌석</strong>
                  <p>{seat || '선택한 좌석이 없습니다'}</p>
                  {seat && <p>{grade}석 1매　<b>{number.format(price)}원</b></p>}
                </div>
                {deadline > 0 && <>
                  <strong role="timer">선점 잔여 {Math.max(0, Math.ceil((deadline - now) / 1000))}초</strong>
                  <small>60초 안에 결제하지 않으면 좌석이 풀립니다.</small>
                </>}
                {stage === 'seats' && <button className="ticket-primary" disabled={!selected} onClick={confirm}>좌석 선택 완료</button>}
              </aside>
            )}
          </div>
        </div>
      </div>
      {open && captcha && <Captcha onVerified={() => {
        if (!zoneFirst) clock.current.start = Date.now();
        count('verification');
        setCaptcha(false);
        setStage(zoneFirst ? 'seats' : 'zones');
      }}
        onBack={() => { count('verification'); setCaptcha(false); setStage(zoneFirst ? 'zones' : 'verify'); }} />}
    </dialog>
  );
}
