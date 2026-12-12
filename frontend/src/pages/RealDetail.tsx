import { useEffect, useRef, useState, type CSSProperties } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { enterQueue } from '../api/queue';
import { getRealErrorCode, getRealRoom } from '../api/real';
import BetBox from '../features/real/bet/BetBox';
import { formatDuration, formatOpenTime, formatServerClock, posterHue, realNumber, roundDate, roundLine } from '../features/real/briefing';
import RoundCalendar from '../features/real/RoundCalendar';
import { useServerOffset } from '../hooks/useServerOffset';
import type { RealPublicDetail, RealRoom, RealRound } from '../types/real';
import { getQueueClientId, saveQueueTabSession } from '../utils/queueTab';

const tabs = ['공연정보', '좌석배치도', '예매안내'] as const;
const panel = 'rounded-xl border border-slate-200 bg-white dark:border-slate-700 dark:bg-slate-900';
const muted = 'text-slate-600 dark:text-slate-300';
const prices = ['VIP 165,000원', 'R 143,000원', 'S 121,000원'];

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
    const tick = () => setNow(Date.now() + offset);
    tick();
    const interval = window.setInterval(tick, 100);
    const boundaryTimers = [openAt, expiresAt]
      .map((boundary) => boundary - Date.now() - offset)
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
    <div className="min-h-[calc(100dvh-4rem)] bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      <div className="bg-slate-950 text-slate-100 dark:bg-slate-800">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-4 gap-y-1 px-4 py-3 text-xs sm:text-sm">
          <strong>{'mode' in room && room.mode === 'PUBLIC' ? '공용 모드' : '개인 모드'}</strong>
          <span>방 #{room.roomId}</span>
          <span>남은 방 시간 <span role="timer" aria-label="남은 방 시간" className="font-mono">{closed ? '00:00' : now === null ? '—' : formatDuration(Math.ceil((expiresAt - now) / 1000) * 1000)}</span></span>
          <span className="basis-full text-slate-300 sm:ml-auto sm:basis-auto">공연 정보는 예매창에서 다시 보이지 않습니다</span>
        </div>
      </div>
      <div className="mx-auto max-w-6xl px-4 py-6 sm:py-8">
        <nav aria-label="현재 위치" className={`mb-4 flex gap-2 text-sm ${muted}`}>
          <Link to="/real" className="hover:underline">실전 모의 티켓팅</Link>
          <span aria-hidden="true">/</span>
          <span aria-current="page">공연 상세</span>
        </nav>
        <header className="mb-6 border-b border-slate-200 pb-5 dark:border-slate-700">
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="min-w-0 text-2xl font-bold break-words sm:text-3xl">{briefing.title}</h1>
            <span className="rounded-md bg-brand-50 px-2.5 py-1 text-sm font-bold text-brand-700 dark:bg-slate-800 dark:text-brand-200">티켓오픈 {openHour}</span>
          </div>
          <p className={`mt-2 text-sm ${muted}`}>{briefing.artist}</p>
        </header>
        <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_20rem]">
          <div className="grid min-w-0 content-start gap-5">
            <ConcertOverview briefing={briefing} />
            <ConcertTabs rounds={briefing.rounds} />
          </div>
          <div className="grid min-w-0 content-start gap-5">
            <BookingBox
              rounds={briefing.rounds}
              now={now}
              failed={failed}
              openAt={openAt}
              ready={ready}
              closed={closed}
              entering={entryState === 'entering'}
              error={entryError}
              onBook={book}
            />
            <section aria-labelledby="real-mission" className={`${panel} p-4`}>
              <h2 id="real-mission" className="mb-3 text-base font-bold">이번 미션</h2>
              <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-2 text-sm">
                <dt className={muted}>목표 회차</dt>
                <dd className="font-semibold">{target && roundLine(target)}</dd>
                <dt className={muted}>목표 구역</dt>
                <dd className="font-semibold">{briefing.targetZone} 구역</dd>
                <dt className={muted}>대체 구역</dt>
                <dd>{briefing.fallbackZone} 구역</dd>
              </dl>
            </section>
            <BetBox room={room} preOpen={preOpen} />
          </div>
        </div>
      </div>
    </div>
  );
}

function ConcertOverview({ briefing }: { briefing: RealRoom['briefing'] }) {
  const { title, venue, rounds, seats, competitors, flow } = briefing;
  const firstRound = rounds[0];
  const lastRound = rounds[rounds.length - 1];
  const captcha = flow === 'melon' ? '구역 미니맵 → 보안문자' : '보안문자 → 구역 미니맵';
  const details = [
    ['장소', venue],
    ['공연기간', firstRound && lastRound && `${roundDate(firstRound)} ~ ${roundDate(lastRound)}`],
    ['공연시간', '150분'],
    ['관람연령', '8세 이상'],
    ['등급별 가격', <ul>{prices.map((price) => <li key={price}>{price}</li>)}</ul>],
    ['예매 흐름', `회차 → ${captcha} → 좌석 → 가격 → 예매 확인`],
    ['좌석 수 / 경쟁 인원', `${realNumber.format(seats)}석 / ${realNumber.format(competitors)}명`],
  ] as const;

  return (
    <section aria-label="공연 개요" className={`${panel} grid gap-5 p-4 sm:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]`}>
      <div
        role="img"
        aria-label={title}
        style={{ '--poster-hue': posterHue(title) } as CSSProperties}
        className="relative isolate mx-auto flex aspect-[3/4] w-full max-w-52 items-end overflow-hidden rounded-lg bg-[linear-gradient(145deg,hsl(var(--poster-hue)_65%_40%),#0f172a_75%)] p-4 text-white sm:m-0 before:absolute before:inset-x-[-25%] before:top-[18%] before:-z-10 before:h-24 before:-rotate-30 before:border-y before:border-white/40 before:bg-white/10"
      >
        <span aria-hidden="true" className="text-xl leading-snug font-black break-words">{title}</span>
      </div>
      <table className="w-full self-start text-left text-sm">
        <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
          {details.map(([label, value]) => (
            <tr key={label}>
              <th scope="row" className={`w-25 py-2 pr-3 align-top font-medium ${muted}`}>{label}</th>
              <td className="py-2">{value}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

function ConcertTabs({ rounds }: { rounds: RealRound[] }) {
  const [tab, setTab] = useState<(typeof tabs)[number]>('공연정보');
  return (
    <section aria-label="공연 상세 정보" className={panel}>
      <div role="group" aria-label="공연 상세 메뉴" className="grid grid-cols-3 border-b border-slate-200 dark:border-slate-700">
        {tabs.map((item) => (
          <button
            key={item}
            type="button"
            aria-pressed={item === tab}
            onClick={() => setTab(item)}
            className="border-b-2 border-transparent px-1 py-3 text-sm font-semibold hover:bg-slate-50 aria-pressed:border-brand-600 aria-pressed:text-brand-700 dark:hover:bg-slate-800 dark:aria-pressed:text-brand-200"
          >
            {item}
          </button>
        ))}
      </div>
      <div className="p-4 text-sm">
        {tab === '공연정보' && (
          <ul className="grid gap-2">
            {rounds.map((round) => <li key={round.round}>{roundLine(round)}</li>)}
          </ul>
        )}
        {tab === '좌석배치도' && (
          <div role="img" aria-label="공연장 구역 배치도" className="mx-auto grid max-w-sm grid-cols-4 gap-2 text-center">
            <span className="col-span-4 rounded bg-slate-900 py-2 text-white dark:bg-slate-700">무대</span>
            <span className="col-span-4 mx-8 rounded bg-brand-700 py-2 font-bold text-white">VIP</span>
            {['A', 'B', 'C', 'D', 'E', 'F'].map((zone, index) => (
              <span key={zone} className={index < 4 ? 'rounded bg-slate-200 py-2 dark:bg-slate-700' : 'col-span-2 rounded bg-slate-100 py-2 dark:bg-slate-800'}>{zone}</span>
            ))}
          </div>
        )}
        {tab === '예매안내' && (
          <ul className="grid gap-2">
            <li>일반 1매를 예매할 수 있습니다.</li>
            <li>표시된 좌석 가격은 결제되지 않습니다.</li>
          </ul>
        )}
      </div>
    </section>
  );
}

function BookingBox({ rounds, now, failed, openAt, ready, closed, entering, error, onBook }: {
  rounds: RealRound[];
  now: number | null;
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
  const remaining = now === null ? null : Math.max(0, openAt - now);
  const countdown = remaining === null ? '—' : `${formatDuration(remaining)}.${String(remaining % 1000).padStart(3, '0')}`;
  const buttonText = closed ? '방 종료' : entering ? '대기열 입장 중' : ready ? '예매하기' : `${formatOpenTime(openAt)} 오픈 예정`;

  return (
    <section aria-labelledby="real-booking" className={`${panel} grid gap-4 p-4`}>
      <h2 id="real-booking" className="text-base font-bold">예매</h2>
      <div className="grid gap-2 rounded-lg bg-slate-100 p-3 text-sm dark:bg-slate-800">
        {failed ? <p role="status">서버 시간 확인 실패</p> : (
          <p className="flex justify-between gap-2">
            <span className={muted}>서버 시간</span>
            <span role="timer" aria-label="서버 시간" className="font-mono">{now === null ? '—' : formatServerClock(now)}</span>
          </p>
        )}
        <p className="flex justify-between gap-2">
          <span className={muted}>오픈까지</span>
          <span role="timer" aria-label="오픈까지" className="font-mono font-bold">{countdown}</span>
        </p>
      </div>
      <RoundCalendar rounds={rounds} selected={selected} onSelect={setSelected} />
      {round && <p className="rounded-md border border-slate-200 px-3 py-2 text-sm font-medium dark:border-slate-700">{roundLine(round)}</p>}
      {error && <p role="alert" className="text-sm text-red-700 dark:text-red-300">{error}</p>}
      <button
        type="button"
        disabled={!ready || entering}
        onClick={onBook}
        className="rounded-lg bg-brand-600 px-4 py-3 text-sm font-bold text-white enabled:hover:bg-brand-700 disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-600 dark:disabled:bg-slate-700 dark:disabled:text-slate-300"
      >
        {buttonText}
      </button>
    </section>
  );
}
