import { memo } from 'react';
import BookingGuide from './BookingGuide';
import { concerts } from './concertExamples';

type Props = {
  site: number;
  session: number;
  playing: boolean;
  onSite: (index: number) => void;
  onSession: (index: number) => void;
};

const field = 'mt-1 block min-h-11 w-full rounded-lg border border-slate-300 bg-white px-2 text-sm font-bold text-slate-950';

function ConcertNotice({ site, session, playing, onSite, onSession }: Props) {
  const concert = concerts[site];
  const meron = concert.id === 'melon';
  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-4 lg:col-span-2">
        <fieldset className="flex flex-wrap gap-2">
          <legend className="sr-only">연습 예매처</legend>
          {concerts.map(({ id, site: name, color }, index) => (
            <label key={id} className="cursor-pointer">
              <input type="radio" name="site" className="peer sr-only" checked={site === index}
                disabled={playing} onChange={() => onSite(index)} />
              <span style={{ backgroundColor: site === index ? color : 'white', color: site === index ? 'white' : color }}
                className="block rounded-lg px-5 py-3 text-lg font-black peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-blue-700">
                {name}
              </span>
            </label>
          ))}
        </fieldset>
        <BookingGuide key={site} site={site} playing={playing} />
        <label className="min-w-0 text-xs font-bold text-slate-600">
          연습 공연
          <select className={field} disabled={playing} value={concert.id}
            onChange={(event) => onSite(event.target.selectedIndex)}>
            {concerts.map(({ id, artist, title }) =>
              <option key={id} value={id}>{artist} – {title}</option>)}
          </select>
        </label>
      </div>
      <section aria-label="공연 상세" className={meron
        ? 'grid min-w-0 gap-4 bg-white p-4 sm:grid-cols-2 lg:grid-cols-1'
        : 'min-w-0 space-y-4 rounded-xl bg-white p-5'}>
        <div className="flex items-center gap-4">
          <div aria-hidden="true" className="relative flex aspect-[3/4] w-1/4 shrink-0 flex-col justify-between overflow-hidden rounded-lg p-2 text-xs font-black text-white"
            style={{ background: `radial-gradient(ellipse at 70% 56%, #fff 0%, ${concert.color} 27%, #131324 72%)` }}>
            <span>{concert.id === 'yes24' ? 'INCHEON' : 'SEOUL'}</span>
            <span className="absolute inset-x-0 top-1/3 h-1/3 -rotate-45 rounded-[100%] border-2 border-white/80" />
            <span>{concert.artist}</span>
          </div>
          <div className="space-y-1 text-sm">
            <p className="font-bold text-[var(--brand)]">팬클럽 선예매 연습</p>
            <h2 className="text-xl font-black leading-tight">{concert.artist} – {concert.title}</h2>
            <p>{concert.venue}</p>
            <p className="text-slate-600">{concert.id === 'link' ? 'R' : 'VIP'}석 {concert.vip.toLocaleString('ko-KR')}원 / {concert.grade}석 {concert.standard.toLocaleString('ko-KR')}원{concert.id === 'link' && ' / A석 121,000원'}</p>
          </div>
        </div>
        <div>
          <fieldset>
            <legend className="mb-2 text-sm font-black">{meron ? '공연 시간표' : '관람일 선택'}</legend>
            <div className={meron ? 'grid gap-1' : 'grid grid-cols-3 gap-1'}>
              {concert.dates.map((date, index) => (
                <label key={date} className="cursor-pointer">
                  <input type="radio" name="show" className="peer sr-only" disabled={playing}
                    checked={session === index} onChange={() => onSession(index)} />
                  <span className={`block border border-slate-200 px-1 py-3 text-center text-sm font-bold peer-checked:border-[var(--brand)] peer-checked:bg-[var(--tint)] peer-checked:text-[var(--brand)] peer-focus-visible:outline-2 ${meron ? '' : 'rounded-xl'}`}>
                    {meron ? date.slice(5) : date.slice(5, -6)}
                  </span>
                </label>
              ))}
            </div>
          </fieldset>
          <label className="mt-3 block text-xs font-bold text-slate-600">
            관람 회차
            <select value={session} onChange={(event) => onSession(event.target.selectedIndex)} className={field} disabled={playing}>
              {concert.dates.map((date, index) => <option key={date} value={index}>{date}</option>)}
            </select>
          </label>
        </div>
        <div className="space-y-2 border-t border-slate-200 pt-4 text-sm leading-relaxed lg:col-span-full">
          <h3 className="font-black text-[var(--brand)]">공연 공지 요약</h3>
          <p><strong>사전 인증　</strong>{concert.prepare}</p>
          <p><strong>매수 제한　</strong>회차당 {concert.id === 'yes24' ? '' : concert.id === 'link' ? '선예매 2매, 일반 예매 포함 총 ' : '선예매 1매, 일반 예매 포함 총 '}{concert.total}매</p>
          <p><strong>현장 안내　</strong>{concert.entry}</p>
        </div>
      </section>
    </>
  );
}

export default memo(ConcertNotice);
