import { useRef, useState, type KeyboardEvent, type ReactNode } from 'react';
import { ticketPrices, type Concert } from './concertExamples';
import Poster from './Poster';
import { VenueMap } from './VenuePicker';
import { totalSeats, venueLayout } from './venueSeats';
import './storefront.css';

type ScheduleProps = { concert: Concert; session: number; disabled: boolean; onSession: (index: number) => void };

const weekdays = ['일', '월', '화', '수', '목', '금', '토'];
const tabLabels = {
  nol: ['공연정보', '좌석배치도', '예매안내'],
  melon: ['상세정보', '공연장정보', '예매안내'],
  yes24: ['공연정보', '공연장정보', '예매안내'],
  link: ['상세정보', '좌석배치도', '예매안내'],
};

function Calendar({ concert, session, disabled, onSession }: ScheduleProps) {
  const [year, month] = concert.dates[0].split('.').map(Number);
  const lead = new Date(year, month - 1, 1).getDay();
  const days = new Date(year, month, 0).getDate();
  return (
    <fieldset className="store-calendar" disabled={disabled}>
      <legend>관람일</legend>
      <p className="calendar-month">{concert.dates[0].slice(0, 7)}</p>
      <div className="calendar-grid">
        {weekdays.map((day) => <span key={day} className="calendar-weekday" aria-hidden="true">{day}</span>)}
        {Array.from({ length: days }, (_, index) => {
          const day = String(index + 1).padStart(2, '0');
          const show = concert.dates.findIndex((date) => date.slice(8, 10) === day);
          const style = index === 0 ? { gridColumnStart: lead + 1 } : undefined;
          if (show < 0) return <span key={day} style={style} aria-hidden="true">{index + 1}</span>;
          return (
            <label key={day} style={style}>
              <input type="radio" name="show" aria-label={concert.dates[show].slice(5, 14)} checked={session === show}
                disabled={disabled} onChange={() => onSession(show)} />
              <span>{index + 1}</span>
            </label>
          );
        })}
      </div>
    </fieldset>
  );
}

function Schedule(props: ScheduleProps) {
  const { concert, session, disabled, onSession } = props;
  if (concert.id === 'link') return (
    <label className="store-select">
      관람 회차
      <select value={session} disabled={disabled} onChange={(event) => onSession(event.target.selectedIndex)}>
        {concert.dates.map((date, index) => <option key={date} value={index}>{date}</option>)}
      </select>
    </label>
  );
  if (concert.id === 'melon') return (
    <fieldset className="store-times" disabled={disabled}>
      <legend>날짜/시간 선택</legend>
      {concert.dates.map((date, index) => (
        <label key={date}>
          <input type="radio" name="show" checked={session === index} disabled={disabled} onChange={() => onSession(index)} />
          <span>{date.slice(5)}</span>
        </label>
      ))}
    </fieldset>
  );
  return <Calendar {...props} />;
}

function DetailTabs({ concert }: { concert: Concert }) {
  const [tab, setTab] = useState(0);
  const buttons = useRef<(HTMLButtonElement | null)[]>([]);
  const labels = tabLabels[concert.id];
  const zoneFirst = concert.id === 'melon' || concert.id === 'link';
  const steps = ['예매하기', '대기열', ...(zoneFirst ? ['구역 선택', '보안문자'] : ['보안문자', '구역 선택']), '좌석 선택', '가격 확인', '수령, 결제'];

  function move(event: KeyboardEvent) {
    const next = { ArrowLeft: (tab + 2) % 3, ArrowRight: (tab + 1) % 3, Home: 0, End: 2 }[event.key];
    if (next === undefined) return;
    event.preventDefault();
    setTab(next);
    buttons.current[next]!.focus();
  }

  const panels = [
    <dl className="store-notes">
      <dt>사전 인증</dt><dd>{concert.prepare}</dd>
      <dt>현장 안내</dt><dd>{concert.entry}</dd>
    </dl>,
    <div className="store-venue">
      <VenueMap concert={concert} />
      <div>
        <h3>{concert.venue}</h3>
        <p>전체 {totalSeats(concert.venue).toLocaleString('ko-KR')}석</p>
        <ul>
          {ticketPrices(concert).map(({ grade }, index) => <li key={grade}><i data-grade={index} aria-hidden="true" />{grade}석</li>)}
        </ul>
        <p className="store-small">{venueLayout(concert.venue).note}</p>
      </div>
    </div>,
    <div className="store-guide">
      <ol>{steps.map((step) => <li key={step}>{step}</li>)}</ol>
      <p>이 연습에서는 한 번에 한 자리만 예매합니다. 좌석을 선점하면 60초 안에 결제 단계까지 마쳐야 합니다.</p>
      <p>공연 정보는 <a href={concert.link} target="_blank" rel="noreferrer">공개된 공연 공지</a>를 옮긴 것으로, 현재 판매 여부와 다를 수 있습니다.</p>
    </div>,
  ];

  return (
    <section className="store-tabs" aria-label="상세 안내">
      <div role="tablist" aria-label="상세 안내 메뉴">
        {labels.map((label, index) => (
          <button key={label} ref={(element) => { buttons.current[index] = element; }} type="button" role="tab"
            id={`store-tab-${index}`} aria-controls={`store-panel-${index}`} aria-selected={tab === index}
            tabIndex={tab === index ? 0 : -1} onClick={() => setTab(index)} onKeyDown={move}>{label}</button>
        ))}
      </div>
      {panels.map((panel, index) => (
        <div key={labels[index]} role="tabpanel" id={`store-panel-${index}`} aria-labelledby={`store-tab-${index}`}
          tabIndex={0} hidden={tab !== index}>{panel}</div>
      ))}
    </section>
  );
}

const limits = {
  nol: '선예매 1매, 일반 예매 포함 총 ',
  melon: '선예매 1매, 일반 예매 포함 총 ',
  yes24: '',
  link: '선예매 2매, 일반 예매 포함 총 ',
};

export default function Storefront({ concert, session, disabled, onSession, children }: ScheduleProps & { children: ReactNode }) {
  const last = concert.dates[concert.dates.length - 1];
  return (
    <article className="storefront" data-ticket={concert.id} aria-label={`${concert.site} 공연 상세`}>
      <div className="store-top">
        <strong>{concert.site}</strong>
        <p aria-hidden="true"><b>콘서트</b><span>뮤지컬</span><span>연극</span><span>클래식</span><span>전시</span></p>
      </div>
      <div className="store-body">
        <header className="store-title">
          <p><span>인증예매</span><span>팬클럽 선예매</span></p>
          <h2>{concert.artist} – {concert.title}</h2>
        </header>
        <Poster concert={concert} />
        <dl className="store-facts">
          <dt>공연기간</dt><dd>{concert.dates[0].slice(0, 10)} ~ {last.slice(0, 10)}</dd>
          <dt>공연장</dt><dd>{concert.venue}</dd>
          <dt>장르</dt><dd>콘서트</dd>
          <dt>예매제한</dt><dd>회차당 {limits[concert.id]}{concert.total}매</dd>
          <dt>가격</dt>
          <dd><ul>{ticketPrices(concert).map(({ grade, price }) => <li key={grade}>{grade}석 {price.toLocaleString('ko-KR')}원</li>)}</ul></dd>
        </dl>
        <section className="store-book" aria-label="예매">
          <Schedule concert={concert} session={session} disabled={disabled} onSession={onSession} />
          <div className="store-round">
            <h3>선택한 회차</h3>
            <p aria-label="예매 대상">{concert.dates[session]}</p>
          </div>
          <div className="store-action">{children}</div>
        </section>
        <DetailTabs key={concert.id} concert={concert} />
      </div>
      <p className="store-foot">연습용 가상 예매처입니다. 예매와 결제가 실제로 이루어지지 않습니다.</p>
    </article>
  );
}
