import { useCallback, useEffect, useRef, useState } from 'react';
import { Captcha } from '../real/booking/Captcha';
import { PaymentOptions, QueueDisplay, initialCheckout } from '../ticket/TicketUI';
import { N } from './clickRank';
import type { concerts } from './concertExamples';

type Concert = typeof concerts[number];
type Props = { concert: Concert; session: number; rank: number; ms: number; onExit: () => void };
type Stage = 'queue' | 'verify' | 'zones' | 'seats' | 'price' | 'payment' | 'receipt';
const labels = ['좌석 선택', '가격 확인', '수령, 결제', '예매 완료'];
const stageIndex = { verify: 0, zones: 0, seats: 0, price: 1, payment: 2, receipt: 3 };
const number = new Intl.NumberFormat('ko-KR');
const zones = ['A', 'VIP', 'B'] as const;
const rows = [1, 2, 3, 4];
const seats = [1, 2, 3, 4, 5, 6];

function SimulatedQueue({ rank, concert, ms, onReady }: Pick<Props, 'rank' | 'concert' | 'ms'> & { onReady: () => void }) {
  const duration = 3000 + Math.round((rank - 1) / (N - 1) * 5000);
  const [remaining, setRemaining] = useState(duration);
  useEffect(() => {
    const end = Date.now() + duration;
    const timer = window.setInterval(() => setRemaining(Math.max(0, end - Date.now())), 100);
    const ready = window.setTimeout(onReady, duration);
    return () => { window.clearInterval(timer); window.clearTimeout(ready); };
  }, [duration, onReady]);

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

export default function PracticeCheckout({ concert, session, rank, ms, onExit }: Props) {
  const melon = concert.id === 'melon';
  const [stage, setStage] = useState<Stage>('queue');
  const [zone, setZone] = useState('');
  const [seat, setSeat] = useState('');
  const [captcha, setCaptcha] = useState(false);
  const [checkout, setCheckout] = useState(initialCheckout);
  const dialog = useRef<HTMLDialogElement>(null);
  const panel = useRef<HTMLDivElement>(null);
  const price = zone === 'VIP' ? concert.vip : concert.standard;
  const grade = zone === 'VIP' ? 'VIP' : concert.grade;
  const date = concert.dates[session];

  useEffect(() => {
    const element = dialog.current!;
    element.showModal();
    return () => element.close();
  }, []);

  useEffect(() => {
    if (!captcha) panel.current?.focus({ preventScroll: true });
  }, [stage, captcha]);

  const admit = useCallback(() => {
    setStage(melon ? 'zones' : 'verify');
    setCaptcha(!melon);
  }, [melon]);

  function chooseZone(next: string) {
    setZone(next);
    setSeat('');
    setStage('seats');
    setCaptcha(melon);
  }

  return (
    <dialog ref={dialog} data-ticket={concert.id} aria-label="모의 예매" onCancel={onExit}
      className={`practice-checkout ${stage === 'queue' ? 'max-w-[470px]' : 'max-w-[680px]'}`}>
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
          {stage === 'queue' && <SimulatedQueue rank={rank} concert={concert} ms={ms}
            onReady={admit} />}
          {stage === 'verify' && <button className="ticket-primary w-full" onClick={() => setCaptcha(true)}>보안문자 입력하기</button>}
          {stage === 'zones' && (
            <section aria-label="구역 미니맵">
              <h2 className="text-lg font-extrabold">관람할 구역을 선택하세요</h2>
              <p className="mt-1 text-sm text-slate-600">{melon ? '구역을 고르면 보안문자를 입력합니다.' : '보안문자 확인 완료'}</p>
              <div className="ticket-stage">STAGE</div>
              <div className="grid grid-cols-[1fr_1.4fr_1fr] gap-2">
                {zones.map(name => <button key={name} aria-label={name + ' 구역'} className="practice-zone"
                  onClick={() => chooseZone(name)}>
                  <b>{name}</b><span>{name === 'VIP' ? 'VIP' : concert.grade}석</span>
                  <span>{number.format(name === 'VIP' ? concert.vip : concert.standard)}원</span>
                </button>)}
              </div>
              <p className="mt-4 text-xs text-slate-500">연습용 배치도입니다. 실제 공연장과 구역, 잔여석이 다릅니다.</p>
            </section>
          )}
          {stage === 'seats' && !captcha && (
            <section aria-label="좌석 배치도">
              <div className="flex flex-wrap items-center justify-between">
                <h2 className="text-lg font-extrabold">{zone} 구역 / {grade}석</h2>
                <button className="min-h-11 text-sm underline" onClick={() => setStage('zones')}>구역 다시 선택</button>
              </div>
              <div className="ticket-stage">STAGE</div>
              <div className="mx-auto grid max-w-[420px] grid-cols-6 gap-1.5">
                {rows.flatMap(row => seats.map(n => {
                  const name = `${zone} 구역 ${row}행 ${n}번`;
                  return <button key={name} className="practice-seat" aria-label={name} aria-pressed={seat === name}
                    disabled={(row + n) % 3 === 0} onClick={() => setSeat(seat === name ? '' : name)}>{n}</button>;
                }))}
              </div>
              <p className="my-3 text-center text-sm text-slate-600">{seat || '한 좌석을 선택하세요. 회색은 매진입니다.'}</p>
              <button className="ticket-primary w-full" disabled={!seat} onClick={() => setStage('price')}>좌석 선택 완료</button>
            </section>
          )}
          {(stage === 'price' || stage === 'payment' || stage === 'receipt') && (
            <section className="space-y-4">
              <h2 className="text-xl font-extrabold">{stage === 'receipt'
                ? melon ? 'meron 예매 내역' : 'nar티켓 예매 확인서'
                : stage === 'payment' ? '수령과 결제 방법을 선택하세요' : '선예매 가격을 확인하세요'}</h2>
              <div className="practice-order">
                <p>{seat}</p>
                <p className="flex flex-wrap justify-between gap-2"><span>{grade}석 1매</span><b>{number.format(price)}원</b></p>
              </div>
              {stage === 'receipt' ? (
                <>
                  <p>{checkout.delivery} / {checkout.payment}</p>
                  <p>처음 대기 순번 {number.format(rank)}번 / 클릭 {(ms / 1000).toFixed(3)}초</p>
                  <p className="font-bold">연습 완료. 실제 결제나 입장 권한은 없습니다.</p>
                  <button className="ticket-primary w-full" onClick={onExit}>결과로 돌아가기</button>
                </>
              ) : (
                <>
                  {stage === 'payment' && <PaymentOptions value={checkout} onChange={setCheckout} />}
                  <div className="grid grid-cols-[1fr_2fr] gap-3">
                    <button className="border border-slate-300" onClick={() => setStage(stage === 'price' ? 'seats' : 'price')}>이전</button>
                    <button className="ticket-primary" onClick={() => setStage(stage === 'price' ? 'payment' : 'receipt')}>
                      {stage === 'price' ? '다음 단계' : '모의 결제 완료'}
                    </button>
                  </div>
                </>
              )}
            </section>
          )}
        </div>
      </div>
      {captcha && <Captcha onVerified={() => { setCaptcha(false); setStage(melon ? 'seats' : 'zones'); }}
        onBack={() => { setCaptcha(false); setStage(melon ? 'zones' : 'verify'); }} />}
    </dialog>
  );
}
