import { memo, useState } from 'react';
import { concerts } from './concertExamples';

type Props = {
  site: number;
  session: number;
  playing: boolean;
  onSite: (index: number) => void;
  onSession: (index: number) => void;
};

function Checklist({ site, playing }: Pick<Props, 'site' | 'playing'>) {
  const concert = concerts[site];
  const [checked, setChecked] = useState<number[]>([]);
  const items = [
    concert.verify, concert.membership,
    '실물 배송이면 주소, 수령인, 연락처 확인. 현장 수령이면 신분증 요건 확인',
    'PC 예매창이 팝업이면 예매처의 팝업 허용 여부 확인',
  ];

  return (
    <section aria-label="예매 준비 점검" className="rounded-xl bg-white p-5 text-sm leading-relaxed text-slate-800">
      <div className="flex items-center justify-between">
        <h3 className="text-base font-black">시작 전 체크</h3>
        <span className="font-bold text-[var(--brand)]">{checked.length} / {items.length}</span>
      </div>
      <p className="mb-2 text-xs text-slate-500">선택 사항입니다. 실제 인증이나 정보 입력은 필요 없어요.</p>
      {items.map((item, index) => (
        <label key={item} className="flex min-h-11 cursor-pointer items-center gap-3 border-b border-slate-100 py-2">
          <input type="checkbox" disabled={playing} checked={checked.includes(index)}
            className="size-4 shrink-0 accent-[var(--brand)]"
            onChange={(event) => setChecked(event.target.checked
              ? [...checked, index] : checked.filter((value) => value !== index))} />
          {item}
        </label>
      ))}
      <div className="mt-4 space-y-2 rounded-lg bg-[var(--tint)] p-4">
        <h3 className="font-black text-[var(--brand)]">오픈 전과 대기 중</h3>
        <p>{concert.advice}</p>
        <p>대기번호가 뜨면 새로고침이나 뒤로 가기를 피하고 대기창의 안내를 따르세요.</p>
        <ul><li><strong>후기 팁　</strong>{concert.tip}</li></ul>
      </div>
      <p className="mt-3 text-xs text-slate-600">참고한 예매처 / {concert.source}</p>
      <div className="mt-2 flex flex-wrap gap-x-4 gap-y-2 text-xs font-bold text-[var(--brand)] underline underline-offset-4">
        <a href={concert.link} target="_blank" rel="noreferrer">공연 공지 원문</a>
        <a href={concert.evidence} target="_blank" rel="noreferrer">{concert.evidenceName}</a>
        <a href={concert.review} target="_blank" rel="noreferrer">이용 후기</a>
      </div>
    </section>
  );
}

const field = 'mt-1 block min-h-11 w-full rounded-lg border border-slate-300 bg-white px-2 text-sm font-bold text-slate-950';

function ConcertNotice({ site, session, playing, onSite, onSession }: Props) {
  const concert = concerts[site];
  const meron = concert.id === 'melon';
  return (
    <>
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 pb-4 lg:col-span-2">
        <fieldset className="flex gap-2">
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
        ? 'grid min-w-0 gap-4 bg-white p-4 lg:col-span-2 lg:grid-cols-2'
        : 'min-w-0 space-y-4 rounded-xl bg-white p-5'}>
        <div className="flex items-center gap-4">
          <div aria-hidden="true" className="relative flex aspect-[3/4] w-1/4 shrink-0 flex-col justify-between overflow-hidden rounded-lg p-2 text-xs font-black text-white"
            style={{ background: `radial-gradient(ellipse at 70% 56%, #fff 0%, ${concert.color} 27%, #131324 72%)` }}>
            <span>SEOUL</span>
            <span className="absolute inset-x-0 top-1/3 h-1/3 -rotate-45 rounded-[100%] border-2 border-white/80" />
            <span>{concert.artist}</span>
          </div>
          <div className="space-y-1 text-sm">
            <p className="font-bold text-[var(--brand)]">팬클럽 선예매 연습</p>
            <h2 className="text-xl font-black leading-tight">{concert.artist} – {concert.title}</h2>
            <p>{concert.venue}</p>
            <p className="text-slate-600">{concert.prices}</p>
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
          <p><strong>매수 제한　</strong>회차당 선예매 1매, 일반 예매 포함 총 {concert.total}매</p>
          <p><strong>현장 안내　</strong>{concert.entry}</p>
        </div>
      </section>
      <Checklist key={site} site={site} playing={playing} />
    </>
  );
}

export default memo(ConcertNotice);
