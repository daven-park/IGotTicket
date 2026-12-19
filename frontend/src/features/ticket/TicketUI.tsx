import type { RealFlow } from '../../types/real';
import './ticket.css';

export const siteNames = { nol: 'nar티켓', melon: 'meron', yes24: '실전 예매' };
const number = new Intl.NumberFormat('ko-KR');

export function QueueDisplay({ flow, position, behind, progress, seconds }: {
  flow: RealFlow | 'link'; position: number; behind: number; progress: number; seconds: number;
}) {
  const melon = flow === 'melon';
  return (
    <div data-ticket={flow} className="ticket-wait">
      {flow === 'yes24' && <p className="ticket-step">01　입장 대기　→　02　좌석 선택</p>}
      {flow === 'link' && <p className="ticket-step">자동 입장까지 약 {seconds}초</p>}
      {melon && <div className="ticket-path"><b>회차</b><span>좌석</span><span>가격</span><span>수령, 결제</span></div>}
      <div className="ticket-rank">
        <p>{{ melon: '내 대기 순서', nol: '고객님의 대기순서', yes24: '입장 번호', link: '접속 순번' }[flow]}</p>
        <div><strong>{number.format(position)}</strong>{melon && '번째'}</div>
        {melon && <p>뒤에 {number.format(behind)}명</p>}
      </div>
      <div role="progressbar" aria-label="진행률" aria-valuenow={progress} className="ticket-track">
        <i style={{ width: progress + '%' }} />
      </div>
      <div className="flex flex-wrap justify-between gap-2 text-sm tabular-nums">
        <span>앞 {number.format(Math.max(0, position - 1))}명</span>
        {melon ? <span>약 {seconds}초 후 자동 연결</span> : <span>뒤 {number.format(behind)}명</span>}
      </div>
      <p className="ticket-hint">{melon
        ? '내 순서가 되면 좌석 선택으로 연결돼요. 이 창을 닫거나 뒤로 가지 마세요.'
        : '기기나 브라우저를 바꾸지 말고 기다려 주세요. 순서가 되면 예매창으로 이동합니다.'}</p>
    </div>
  );
}

export const initialCheckout = { delivery: '모바일 티켓', payment: '신용카드' };
export type Checkout = typeof initialCheckout;

export function PaymentOptions({ value, onChange }: {
  value: Checkout; onChange: (next: Checkout) => void;
}) {
  return (
    <div className="ticket-payment">
      <fieldset>
        <legend>수령 방법</legend>
        {['모바일 티켓', '현장 수령'].map(option =>
          <label key={option}>
            <input type="radio" name="delivery" checked={value.delivery === option}
              onChange={() => onChange({ ...value, delivery: option })} />{option}
          </label>)}
      </fieldset>
      <fieldset>
        <legend>모의 결제 수단</legend>
        {['신용카드', '간편결제'].map(option =>
          <label key={option}>
            <input type="radio" name="payment" checked={value.payment === option}
              onChange={() => onChange({ ...value, payment: option })} />{option}
          </label>)}
      </fieldset>
      <p className="text-xs text-slate-600">연습용 선택지입니다. 개인정보를 입력하거나 실제로 결제하지 않습니다.</p>
    </div>
  );
}
