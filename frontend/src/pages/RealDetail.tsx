import { useEffect, useRef, useState, type CSSProperties, type KeyboardEvent } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { enterQueue } from '../api/queue';
import { getRealErrorCode, getRealRoom } from '../api/real';
import BetBox from '../features/real/bet/BetBox';
import { formatDuration, formatOpenTime, formatServerClock, posterHue, realNumber, roundDate, roundLine } from '../features/real/briefing';
import RoundCalendar from '../features/real/RoundCalendar';
import { useServerOffset } from '../hooks/useServerOffset';
import type { RealGrade, RealPublicDetail, RealRoom, RealRound, RealZone } from '../types/real';
import { getQueueClientId, saveQueueTabSession } from '../utils/queueTab';

const tabs = ['공연정보', '좌석배치도', '예매안내'] as const;
const muted = 'text-neutral-600 dark:text-neutral-300';
const rule = 'border-neutral-200 dark:border-neutral-700';
const link = 'inline-flex min-h-11 items-center underline-offset-4 hover:underline focus-visible:underline';
const performanceDate = new Intl.DateTimeFormat('sv-SE', { timeZone: 'Asia/Seoul', dateStyle: 'short' });
const grades = {
  VIP: { price: 165_000, color: 'bg-[#7b2ff7]', description: '무대 앞 플로어' },
  R: { price: 143_000, color: 'bg-[#e8003d]', description: 'A~D 구역' },
  S: { price: 121_000, color: 'bg-[#176eb8]', description: 'E~F 구역' },
};
const zones = {
  VIP: { grade: 'VIP', position: 'col-span-2 col-start-2 row-start-2' },
  A: { grade: 'R', position: 'col-start-1 row-span-2 row-start-2' },
  B: { grade: 'R', position: 'col-start-4 row-span-2 row-start-2' },
  C: { grade: 'R', position: 'col-start-1 row-span-2 row-start-4' },
  D: { grade: 'R', position: 'col-start-4 row-span-2 row-start-4' },
  E: { grade: 'S', position: 'col-start-2 row-span-3 row-start-3' },
  F: { grade: 'S', position: 'col-start-3 row-span-3 row-start-3' },
} satisfies Record<RealZone, { grade: RealGrade; position: string }>;

function Swatch({ color }: { color: string }) {
  return <span aria-hidden="true" className={`inline-block size-2.5 shrink-0 ${color}`} />;
}

function formatPreciseDuration(ms: number) {
  return `${formatDuration(ms)}.${String(ms % 1000).padStart(3, '0')}`;
}

export default function RealDetail() {
  const { roomId } = useParams();
  return <RoomPage key={roomId} roomId={Number(roomId)} />;
}

function RoomPage({ roomId }: { roomId: number }) {
  const [room, setRoom] = useState<RealRoom | RealPublicDetail | 'error' | null>(null);
  useEffect(() => {
    if (!Number.isSafeInteger(roomId) || roomId <= 0) return;
    let current = true;
    void getRealRoom(roomId).then(
      (data) => { if (current) setRoom(data); },
      () => { if (current) setRoom('error'); },
    );
    return () => { current = false; };
  }, [roomId]);

  if (!Number.isSafeInteger(roomId) || roomId <= 0 || room === 'error') {
    return (
      <div className="mx-auto max-w-6xl space-y-3 px-4 py-8">
        <p role="alert">공연 정보를 불러오지 못했습니다.</p>
        <Link to="/real" className="text-brand-700 underline dark:text-brand-200">실전 모의 티켓팅</Link>
      </div>
    );
  }
  if (room === null) return <p role="status" className="mx-auto max-w-6xl px-4 py-8">공연 정보를 불러오는 중입니다.</p>;
  return <RoomBriefing room={room} />;
}

function RoomBriefing({ room }: { room: RealRoom | RealPublicDetail }) {
  const { briefing } = room;
  const navigate = useNavigate();
  const { offset, failed } = useServerOffset();
  const [now, setNow] = useState<number | null>(null);
  const [entryState, setEntryState] = useState<'idle' | 'entering' | 'closed'>('idle');
  const [entryError, setEntryError] = useState('');
  const mounted = useRef(false);
  const openAt = Date.parse(room.openAt);
  const expiresAt = Date.parse(room.expiresAt);

  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; };
  }, []);
  useEffect(() => {
    if (offset === null) return;
    const tick = () => setNow(Math.floor(Date.now() + offset));
    tick();
    const interval = window.setInterval(tick, 100);
    const boundaryTimers = [openAt, expiresAt]
      .map((boundary) => Math.ceil(boundary - Date.now() - offset))
      .filter((delay) => delay > 0)
      .map((delay) => window.setTimeout(tick, delay));
    return () => {
      window.clearInterval(interval);
      boundaryTimers.forEach((timer) => window.clearTimeout(timer));
    };
  }, [offset, openAt, expiresAt]);

  const closed = room.status === 'CLOSED' || entryState === 'closed' || (now !== null && now >= expiresAt);
  const ready = now !== null && now >= openAt && !closed;
  const preOpen = room.status === 'WAITING' && !closed ? (now === null ? null : now < openAt) : false;
  const openHour = formatOpenTime(openAt);
  const target = briefing.rounds.find((round) => round.round === briefing.targetRound);
  const isPublic = 'mode' in room && room.mode === 'PUBLIC';
  const botCount = isPublic ? null : realNumber.format(briefing.competitors - 1);
  const seatSteps = briefing.flow === 'melon'
    ? ['구역 미니맵', '보안문자'] : ['보안문자', '구역 미니맵'];

  async function book() {
    if (!ready || entryState !== 'idle' || offset === null || Date.now() + offset >= expiresAt) return;
    setEntryState('entering');
    setEntryError('');
    try {
      const entry = await enterQueue({ concertId: room.concertId, clientId: getQueueClientId() });
      saveQueueTabSession(room.concertId, { uuid: entry.uuid, ownerClientId: entry.ownerClientId });
      if (mounted.current) {
        navigate(`/real/${room.roomId}/queue`, { state: { entry } });
      }
    } catch (error) {
      if (!mounted.current) return;
      const code = getRealErrorCode(error);
      if (code === 'REAL_ROOM_CLOSED') {
        setEntryState('closed');
        return;
      }
      setEntryState('idle');
      setEntryError(code === 'TICKET_NOT_OPEN' ? '아직 예매가 열리지 않았습니다.' : '대기열에 입장하지 못했습니다. 다시 시도해 주세요.');
    }
  }

  return (
    <div className="min-h-[calc(100dvh-4rem)] bg-white text-[#0a0a0a] dark:bg-neutral-950 dark:text-neutral-100">
      <section aria-label="방 정보" className="bg-[#0a0a0b] text-white dark:bg-neutral-900">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-x-4 gap-y-1 px-4 py-2 text-[13px] sm:px-8 lg:py-0">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
            <strong>{isPublic ? '공용 모드' : '실전 개인 모드'}</strong>
            <span>방 #{room.roomId}</span>
            {botCount !== null && <span>봇 {botCount}명</span>}
          </div>
          <div className="flex flex-wrap items-center gap-x-3 text-neutral-300">
            <span>남은 방 시간 <span role="timer" aria-label="남은 방 시간" className="font-mono">{closed ? '00:00' : now === null ? '—' : formatDuration(Math.ceil((expiresAt - now) / 1000) * 1000)}</span></span>
            <Link to="/real" className={`${link} underline`}>로비로 나가기</Link>
          </div>
        </div>
      </section>
      <div className="mx-auto max-w-7xl px-4 pt-2 pb-16 sm:px-8 sm:pt-3">
        <header className="mb-7 space-y-2 border-b-2 border-neutral-950 pb-5 dark:border-neutral-400">
          <nav aria-label="현재 위치" className={`flex flex-wrap items-center gap-x-2 text-[13px] ${muted}`}>
            <Link to="/" className={link}>티켓팅 연습</Link>
            <span aria-hidden="true">&gt;</span>
            <Link to="/real" className={link}>실전 모의 티켓팅</Link>
            <span aria-hidden="true">&gt;</span>
            <span aria-current="page">공연 상세</span>
          </nav>
          <span className="inline-block bg-neutral-950 px-2 py-1 text-xs font-bold text-white dark:bg-neutral-800">티켓오픈 {openHour}</span>
          <h1 id="real-concert-title" className="text-2xl font-extrabold tracking-tight [overflow-wrap:anywhere] sm:text-3xl">{briefing.title}</h1>
        </header>
        <div className="grid items-start gap-8 lg:grid-cols-[minmax(0,1fr)_22.5rem] lg:grid-rows-[auto_1fr]">
          <ConcertOverview briefing={briefing} botCount={botCount} seatSteps={seatSteps} />
          <aside className="grid min-w-0 content-start gap-4 lg:col-start-2 lg:row-span-2 lg:row-start-1">
            <BookingBox
              rounds={briefing.rounds}
              now={now}
              offset={offset}
              failed={failed}
              openAt={openAt}
              ready={ready}
              closed={closed}
              entering={entryState === 'entering'}
              error={entryError}
              onBook={book}
            />
            <section aria-labelledby="real-mission" className="space-y-1.5 border-2 border-[#e8003d] bg-[#fff0f3] px-5 py-4 dark:bg-rose-950/50">
              <h2 id="real-mission" className="text-xs font-extrabold tracking-widest text-[#c20033] dark:text-rose-300">이번 미션</h2>
              {target && <p className="font-extrabold">{roundLine(target)}</p>}
              <p className="text-sm">
                <strong>{zones[briefing.targetZone].grade}석 {briefing.targetZone} 구역</strong>, 없으면 <span>{zones[briefing.fallbackZone].grade}석 {briefing.fallbackZone} 구역</span>
              </p>
              <p className={`pt-1 text-xs ${muted}`}>예매창에서는 미션이 보이지 않습니다</p>
            </section>
            <BetBox room={room} preOpen={preOpen} />
          </aside>
          <ConcertTabs briefing={briefing} openAt={openAt} seatSteps={seatSteps} />
        </div>
      </div>
    </div>
  );
}

function ConcertOverview({ briefing, botCount, seatSteps }: {
  briefing: RealRoom['briefing'];
  botCount: string | null;
  seatSteps: string[];
}) {
  const { title, artist, venue, rounds, seats, competitors, exclusiveSale, intermissionMinutes } = briefing;
  const dates = rounds.map((round) => performanceDate.format(new Date(round.startsAt)).replace(/-/g, '.')).sort();
  const period = [...new Set([dates[0], dates[dates.length - 1]])].join(' ~ ');
  const details = [
    ['장소', venue],
    ['공연기간', period],
    ...(exclusiveSale === true ? [['판매 구분', '단독판매']] as const : []),
    ['공연시간', '150분'],
    ...(intermissionMinutes != null ? [['인터미션', `${intermissionMinutes}분`]] as const : []),
    ['관람연령', '8세 이상'],
    ['가격', (
      <ul className="grid gap-1.5">
        {Object.entries(grades).map(([grade, { color, price }]) => (
          <li key={grade} className="flex items-center gap-2">
            <Swatch color={color} />
            <span className="min-w-12">{grade}석</span>
            <span>{realNumber.format(price)}원</span>
          </li>
        ))}
      </ul>
    )],
    ['예매 흐름', <>
      <span>회차 → </span><span>{seatSteps.join(' → ')}</span><span> → 좌석 → 가격 → 예매 확인</span>
    </>],
    ['좌석 수 / 경쟁 인원', <>
      <span>{realNumber.format(seats)}석 / {realNumber.format(competitors)}명</span>
      {botCount !== null && <span className={`mt-1 block text-sm ${muted}`}>나 + 봇 {botCount}명</span>}
    </>],
  ] as const;

  return (
    <section aria-label="공연 개요" className="grid min-w-0 gap-6 min-[700px]:grid-cols-[minmax(0,2fr)_minmax(0,3fr)] min-[700px]:gap-8 lg:grid-cols-[minmax(0,16.25rem)_minmax(0,1fr)]">
      <figure aria-labelledby="real-concert-title"
        style={{ '--poster-hue': posterHue(title) } as CSSProperties}
        className="mx-auto flex min-h-[347px] w-full max-w-[16.25rem] flex-col justify-between gap-6 self-start bg-[linear-gradient(150deg,#e8003d_40%,hsl(var(--poster-hue)_75%_28%))] p-6 text-white shadow-md min-[700px]:mx-0">
        <div
          role="img"
          aria-label={title}
          className="flex flex-1 items-center"
        >
          <span aria-hidden="true" className="text-3xl leading-tight font-black tracking-tight [overflow-wrap:anywhere]">{title}</span>
        </div>
        <figcaption className="space-y-1 text-sm [overflow-wrap:anywhere]">
          <strong className="block">{artist}</strong>
          <span className="block">{period}</span>
          <span className="block">{venue}</span>
        </figcaption>
      </figure>
      <table className={`w-full table-fixed self-start border-t text-left text-[15px] ${rule}`}>
        <tbody>
          {details.map(([label, value]) => (
            <tr key={label} className={`border-b ${rule}`}>
              <th scope="row" className={`w-25 py-3 pr-3 align-top font-medium ${muted}`}>{label}</th>
              <td className="py-3 [overflow-wrap:anywhere]">{value}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

function ConcertTabs({ briefing, openAt, seatSteps }: {
  briefing: RealRoom['briefing'];
  openAt: number;
  seatSteps: string[];
}) {
  const [tab, setTab] = useState(0);
  const tabButtons = useRef<(HTMLButtonElement | null)[]>([]);

  function moveTab(event: KeyboardEvent<HTMLButtonElement>, index: number) {
    const positions: Record<string, number> = {
      ArrowLeft: (index + tabs.length - 1) % tabs.length,
      ArrowRight: (index + 1) % tabs.length,
      Home: 0,
      End: tabs.length - 1,
    };
    const next = positions[event.key];
    if (next === undefined) return;
    event.preventDefault();
    setTab(next);
    tabButtons.current[next]?.focus();
  }

  return (
    <section aria-label="공연 상세 정보" className="min-w-0">
      <div role="tablist" aria-label="공연 상세 메뉴" className="grid grid-cols-3 border-b border-neutral-950 dark:border-neutral-400">
        {tabs.map((item, index) => (
          <button
            key={item}
            ref={(button) => { tabButtons.current[index] = button; }}
            id={`real-detail-tab-${index}`}
            type="button"
            role="tab"
            aria-controls={`real-detail-panel-${index}`}
            aria-selected={index === tab}
            tabIndex={index === tab ? 0 : -1}
            onClick={() => setTab(index)}
            onKeyDown={(event) => moveTab(event, index)}
            className={`min-h-[52px] border border-b-0 bg-neutral-100 px-1 text-sm font-semibold text-neutral-600 hover:bg-neutral-200 aria-selected:-mb-px aria-selected:border-neutral-950 aria-selected:bg-white aria-selected:font-extrabold aria-selected:text-neutral-950 dark:bg-neutral-900 dark:text-neutral-300 dark:hover:bg-neutral-800 dark:aria-selected:border-neutral-400 dark:aria-selected:bg-neutral-950 dark:aria-selected:text-white ${rule}`}
          >
            {item}
          </button>
        ))}
      </div>
      {tabs.map((item, index) => (
        <div key={item} id={`real-detail-panel-${index}`} role="tabpanel" aria-labelledby={`real-detail-tab-${index}`} hidden={index !== tab} tabIndex={0} className="px-1 py-7 text-[15px]">
          {index === 0 && (
            <div className="space-y-4">
              <h2 className="text-lg font-extrabold">티켓 오픈 안내</h2>
              <p>일반 예매 <strong className="font-mono">{formatServerClock(openAt)}</strong>, <span>1인 1매</span></p>
              <h2 className="text-lg font-extrabold">예매 단계</h2>
              <ol aria-label="예매 단계" className="flex flex-wrap gap-2 text-sm">
                {['관람일 및 회차', ...seatSteps, '좌석 선택', '가격', '예매 확인'].map((step, order) => (
                  <li key={step} className={`border px-3 py-2 ${rule}`}>{order + 1} {step}</li>
                ))}
              </ol>
              <h2 className="text-lg font-extrabold">공연 회차</h2>
              <ul aria-label="공연 회차" className={`border-t ${rule}`}>
                {briefing.rounds.map((round) => (
                  <li key={round.round} className={`flex flex-wrap justify-between gap-x-3 border-b px-1 py-3 ${rule}`}>
                    <span>{roundDate(round)} {round.round}회차</span>
                    <time dateTime={round.startsAt} className="font-mono">{formatOpenTime(Date.parse(round.startsAt))}</time>
                  </li>
                ))}
              </ul>
            </div>
          )}
          {index === 1 && <SeatingPlan venue={briefing.venue} seats={briefing.seats} />}
          {index === 2 && (
            <ul className="list-disc space-y-2.5 pl-5 leading-relaxed">
              <li>예매하기를 누르면 대기열에 들어갑니다. 순서가 되면 예매창이 열립니다.</li>
              <li>{seatSteps.join(' → ')} 순으로 진행한 뒤 좌석을 선택합니다.</li>
              <li>다른 참가자나 봇이 먼저 잡은 좌석은 선택할 수 없습니다. 봇도 같은 좌석을 두고 경쟁합니다.</li>
              <li>일반 1매를 예매할 수 있습니다.</li>
              <li>결제는 없습니다. 예매 확인을 누르면 예매가 확정됩니다.</li>
            </ul>
          )}
        </div>
      ))}
    </section>
  );
}

function SeatingPlan({ venue, seats }: { venue: string; seats: number }) {
  return (
    <div className="flex flex-wrap items-center gap-6">
      <figure className="w-full max-w-[22.5rem]">
        <div role="img" aria-label="공연장 구역 배치도" aria-describedby="real-zone-legend"
          className="grid aspect-[360/240] grid-cols-4 grid-rows-5 gap-1.5 text-center text-xs font-bold text-white sm:gap-2 sm:text-sm">
          <span className="col-span-2 col-start-2 row-start-1 grid place-content-center bg-neutral-950 dark:bg-neutral-800">무대</span>
          {Object.entries(zones).map(([zone, { grade, position }]) => (
            <span key={zone} className={`grid place-content-center ${grades[grade].color} ${position}`}>{zone}</span>
          ))}
        </div>
        <figcaption className={`mt-3 text-center text-xs ${muted}`}>{venue}, {realNumber.format(seats)}석, 구역 안내</figcaption>
      </figure>
      <ul id="real-zone-legend" aria-label="좌석 등급 범례" className="grid gap-2 text-sm">
        {Object.entries(grades).map(([grade, { color, description }]) => (
          <li key={grade} className="flex items-center gap-2"><Swatch color={color} />{grade}석, {description}</li>
        ))}
      </ul>
    </div>
  );
}

function BookingBox({ rounds, now, offset, failed, openAt, ready, closed, entering, error, onBook }: {
  rounds: RealRound[];
  now: number | null;
  offset: number | null;
  failed: boolean;
  openAt: number;
  ready: boolean;
  closed: boolean;
  entering: boolean;
  error: string;
  onBook: () => void;
}) {
  const [selected, setSelected] = useState<RealRound['round'] | undefined>(rounds[0]?.round);
  const round = rounds.find((item) => item.round === selected);
  const selectedDay = round && performanceDate.format(new Date(round.startsAt));
  const dayRounds = rounds.filter((item) => performanceDate.format(new Date(item.startsAt)) === selectedDay);
  const buttonText = closed ? '방 종료' : entering ? '대기열 입장 중' : ready ? '예매하기' : `${formatOpenTime(openAt)} 오픈 예정`;
  const signedOffset = offset === null ? null : `${offset < 0 ? '−' : '+'}${(Math.abs(offset) / 1000).toFixed(3)}초`;

  return (
    <section aria-label="예매" className="border border-neutral-950 dark:border-neutral-700">
      <div className="space-y-1.5 bg-[#0a0a0b] px-4 py-5 text-white sm:px-5">
        <div className="flex flex-wrap justify-between gap-x-2 text-xs text-neutral-400">
          <span>서버 시간</span>
          {signedOffset !== null && <span>오차 보정 {signedOffset}</span>}
        </div>
        {failed ? <p role="status" className="text-sm">서버 시간 확인 실패</p> : (
          <p role="timer" aria-label="서버 시간" className="font-mono text-[34px] font-bold tracking-tight tabular-nums">
            {now === null ? '—' : formatServerClock(now)}
          </p>
        )}
        {closed ? (
          <p className="pt-2 text-sm font-bold text-neutral-300">예매 종료</p>
        ) : ready && now !== null ? (
          <p className="flex flex-wrap items-center gap-x-2 pt-2 text-sm font-bold text-[#ff3b6b]">
            <span>예매 진행 중</span>
            <span role="timer" aria-label="오픈 후 경과 시간" className="font-mono tabular-nums">+{formatPreciseDuration(now - openAt)}</span>
          </p>
        ) : (
          <div className="pt-2">
            <p className="text-xs text-neutral-400">티켓오픈까지</p>
            <p role="timer" aria-label="오픈까지" className="font-mono text-[28px] font-bold text-[#ff3b6b] tabular-nums">
              {now === null ? '—' : formatPreciseDuration(openAt - now)}
            </p>
          </div>
        )}
      </div>
      <div className="grid gap-4 px-3 py-5 sm:px-5">
        <RoundCalendar rounds={rounds} selected={selected} onSelect={setSelected} />
        {round && (
          <div className="space-y-1.5">
            {dayRounds.length > 1
              ? <label htmlFor="real-show-round" className="block font-extrabold">회차</label>
              : <h3 className="font-extrabold">회차</h3>}
            <div className="flex flex-wrap items-center justify-between gap-x-2 gap-y-1 border border-neutral-400 px-3 py-2.5 text-sm">
              {dayRounds.length > 1 ? (
                <select id="real-show-round" value={selected}
                  onChange={(event) => setSelected(dayRounds.find((item) => String(item.round) === event.target.value)?.round)}
                  className="min-h-11 max-w-full border border-neutral-400 bg-white px-2 dark:bg-neutral-950">
                  {dayRounds.map((item) => <option key={item.round} value={item.round}>{roundLine(item)}</option>)}
                </select>
              ) : <span>{roundLine(round)}</span>}
              <span className={`text-xs ${muted}`}>{closed ? '종료' : ready ? '예매창에서 잔여석 확인' : '판매 전'}</span>
            </div>
          </div>
        )}
        {error && <p role="alert" className="text-sm text-red-700 dark:text-red-300">{error}</p>}
        <button
          type="button"
          disabled={!ready || entering}
          onClick={onBook}
          className="min-h-12 bg-[#d90039] px-4 py-3 text-base font-extrabold text-white enabled:hover:bg-[#c20033] disabled:cursor-not-allowed disabled:bg-neutral-200 disabled:text-neutral-600 dark:disabled:bg-neutral-800 dark:disabled:text-neutral-400"
        >
          {buttonText}
        </button>
      </div>
    </section>
  );
}
