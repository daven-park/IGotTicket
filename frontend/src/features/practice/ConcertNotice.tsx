import { memo, useState } from 'react';

const concerts = [
  {
    id: 'nol', site: 'NOL 티켓', artist: 'XIA', title: 'GRAVITY', venue: 'KSPO DOME',
    dates: ['2026.06.12 (금) 19:30', '2026.06.13 (토) 17:00', '2026.06.14 (일) 17:00'],
    prices: 'VIP석 165,000원 / R석 143,000원', total: 4,
    prepare: '별도 위버스 참여 신청 없이 NOL 티켓 공연 페이지에서 기간 내 멤버십을 인증하세요.',
    entry: '예매자, 관람자, 멤버십 명의가 모두 같아야 합니다. 공연 당일 멤버십 선예매 입장 게이트를 확인하세요.',
    tip: '접속이 몰리기 전에 로그인 상태와 인증 완료 여부를 확인하세요.',
    link: 'https://weverse.io/kimjunsu/notice/34498?hl=ko',
    color: '#3641bf',
  },
  {
    id: 'melon', site: '멜론티켓', artist: 'NCT WISH', title: 'INTO THE WISH', venue: '고척스카이돔',
    dates: ['2027.01.15 (금) 18:00', '2027.01.16 (토) 17:00'],
    prices: 'VIP석 220,000원 / 일반석 165,000원', total: 2,
    prepare: '본인 명의 ID에 위버스 계정 하나를 연결하세요. 국문, 글로벌 중 인증한 페이지에서만 선예매할 수 있고 재인증은 불가합니다.',
    entry: '공연 당일까지 멤버십을 유지하세요. 종료 후 출차가 지연될 수 있어 대중교통을 권합니다.',
    tip: '좌석 배치도에서 원하는 구역과 대안 구역을 미리 정해 두세요.',
    link: 'https://weverse.io/nctwish/notice/40039?hl=ko',
    color: '#00654f',
  },
];

const field = 'mt-1 block min-h-11 w-full rounded-lg border border-slate-300 bg-white px-2 text-sm font-bold text-slate-950';

function ConcertNotice({ playing }: { playing: boolean }) {
  const [concert, setConcert] = useState(concerts[0]);

  const [session, setSession] = useState(0);

  return (
    <section aria-label="공연 상세" className="min-w-0 rounded-2xl bg-white p-4 text-slate-950 sm:p-6">
      <label className="block text-xs font-bold text-slate-600">
        연습 공연
        <select className={field} disabled={playing} value={concert.id}
          onChange={(event) => {
            setConcert(concerts[event.target.selectedIndex]);
            setSession(0);
          }}>
          {concerts.map(({ id, site, artist, title }) =>
            <option key={id} value={id}>{site} / {artist} – {title}</option>)}
        </select>
      </label>
      <div className="my-4 flex items-center gap-4">
        <div aria-hidden="true" className="relative flex aspect-[3/4] w-1/4 shrink-0 flex-col justify-between overflow-hidden rounded-lg p-2 text-white"
          style={{ background: `radial-gradient(ellipse at 70% 56%, #fff 0%, ${concert.color} 27%, #131324 72%)` }}>
          <span className="text-xs font-black tracking-widest">SEOUL</span>
          <span className="absolute inset-x-0 top-1/3 h-1/3 -rotate-45 rounded-[100%] border-2 border-white/80" />
          <span className="text-xs font-black">{concert.artist}</span>
        </div>
        <div className="space-y-1 text-sm">
          <p className="font-bold" style={{ color: concert.color }}>{concert.site} / 팬클럽 선예매</p>
          <h2 className="text-xl font-black leading-tight">{concert.artist} – {concert.title}</h2>
          <p>{concert.venue}</p>
          <p className="text-slate-600">{concert.prices}</p>
        </div>
      </div>
      <label className="block text-xs font-bold text-slate-600">
        관람 회차
        <select value={session} onChange={(event) => setSession(event.target.selectedIndex)} className={field} disabled={playing}>
          {concert.dates.map((date, index) => <option key={date} value={index}>{date}</option>)}
        </select>
      </label>
      <div className="mt-4 rounded-xl bg-slate-100 p-4 text-sm leading-relaxed break-keep">
        <h3 className="mb-2 font-extrabold">예매 전 필독</h3>
        <ul className="space-y-2 text-slate-700">
          <li><strong>사전 인증　</strong>{concert.prepare}</li>
          <li><strong>매수 제한　</strong>회차당 선예매 1매, 일반 예매 포함 총 {concert.total}매</li>
          <li><strong>현장 안내　</strong>{concert.entry}</li>
          <li><strong>후기 팁　</strong>{concert.tip}</li>
        </ul>
        <a className="mt-3 inline-block font-bold text-blue-800 underline underline-offset-4" href={concert.link}
          target="_blank" rel="noreferrer">공연 공지 원문</a>
      </div>
      <p className="mt-3 text-xs leading-relaxed text-slate-600">해당 공연 공지를 활용한 연습입니다. 실제 판매 일정과 무관하며 인증, 결제는 진행하지 않습니다.</p>
    </section>
  );
}

export default memo(ConcertNotice);
