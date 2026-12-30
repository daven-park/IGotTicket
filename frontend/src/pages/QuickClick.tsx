import PracticeCheckout from '../features/practice/PracticeCheckout';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { concerts } from '../features/practice/concertExamples';
import BookingGuide from '../features/practice/BookingGuide';
import Storefront from '../features/practice/Storefront';
import OpeningClock from '../features/practice/OpeningClock';
import { formatCountdown, formatDuration } from '../features/real/briefing';
import { Link } from 'react-router-dom';
import { postResult } from '../api/practice';
import { clickDistribution, clickRank, formatSeconds, W } from '../features/practice/clickRank';
import {
  addQuickClickRecord, readQuickClickRecords, writeQuickClickRecords, type QuickClickRecords,
} from '../features/practice/quickClickRecords';
import { useServerOffset } from '../hooks/useServerOffset';
import { useAuthStore } from '../store/authStore';

const pendingUploads = new Set<string>();
const COUNTDOWN_MS = 3000;
const REPEAT_GUARD_MS = 300;
const WINDOW_MS = W * 1000;
const DISPLAY_TICK_MS = 30;
const number = new Intl.NumberFormat('ko-KR');
const distribution = clickDistribution();
const { virtual } = clickRank(0);
const pixelFont = "[font-family:'Press_Start_2P',monospace]";
const focusStyle = 'focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-white';
const gameButton = `min-h-12 border-[3px] border-white px-6 font-extrabold shadow-[4px_4px_0_#000] ${focusStyle}`;
const panelStyle = 'border-[3px] border-[#3a3a52] bg-[#15151f] p-4 sm:p-6';
const panelHeading = `${pixelFont} text-[11px] leading-relaxed text-[#35e1ff]`;

type Round =
  | { phase: 'ready' }
  | { phase: 'early'; ms: number }
  | { phase: 'countdown' | 'open'; ms: number; now: number; openAt: number; offline: boolean }
  | { phase: 'result'; ms: number; account: number | null; uploadFailed: boolean };

function displaySeconds(ms: number): string {
  return `${(ms / 1000).toFixed(3)}s`;
}

interface ActiveRound {
  openAt: number;
  offset: number;
  timer?: number;
}

function signedInAccount(state: ReturnType<typeof useAuthStore.getState>): number | null {
  return state.accessToken ? state.user?.id ?? null : null;
}

export default function QuickClick() {
  const { offset, failed } = useServerOffset();
  const serverOffset = offset ?? 0;
  const [round, setRound] = useState<Round>({ phase: 'ready' });
  const [full, setFull] = useState(true);
  const [inCheckout, setInCheckout] = useState(false);
  const [bookedSession, setBookedSession] = useState(0);
  const [site, setSite] = useState(0);
  const [session, setSession] = useState(0);
  const selectSite = useCallback((index: number) => {
    setRound({ phase: 'ready' });
    setSite(index);
    setSession(0);
  }, []);
  const concert = concerts[site];
  const ownerId = useAuthStore(signedInAccount);
  const unpersisted = useRef(new Map<number | null, QuickClickRecords>());
  const activeRound = useRef<ActiveRound | null>(null);

  const readHistory = useCallback((account: number | null) =>
    unpersisted.current.get(account) ?? readQuickClickRecords(account), []);

  const writeHistory = useCallback((account: number | null, history: QuickClickRecords) => {
    if (writeQuickClickRecords(account, history)) unpersisted.current.delete(account);
    else unpersisted.current.set(account, history);
  }, []);

  const uploadPending = useCallback(async (account: number, onFailure?: () => void) => {
    const { pending } = readHistory(account);
    if (!pending || signedInAccount(useAuthStore.getState()) !== account) return;
    const key = `${account}:${pending.ms}:${pending.at}`;
    if (pendingUploads.has(key)) return;
    pendingUploads.add(key);
    try {
      await postResult({ mode: 'quick-click', siteId: 'basic', venueId: null, reachedRound: 0, totalMs: pending.ms });
      const latest = readHistory(account);
      if (latest.pending?.ms === pending.ms && latest.pending.at === pending.at) {
        writeHistory(account, { ...latest, pending: undefined });
      }
    } catch {
      onFailure?.();
    } finally {
      pendingUploads.delete(key);
    }
  }, [readHistory, writeHistory]);

  useEffect(() => {
    if (ownerId !== null) void uploadPending(ownerId);
  }, [ownerId, uploadPending]);

  useEffect(() => () => { window.clearTimeout(activeRound.current?.timer); }, []);

  function finishRound(active: ActiveRound, now: number) {
    window.clearTimeout(active.timer);
    activeRound.current = null;

    const elapsed = now - active.openAt;
    const account = signedInAccount(useAuthStore.getState());
    if (elapsed < 0) {
      const history = addQuickClickRecord(readHistory(account), { type: 'EARLY', at: now }, false);
      writeHistory(account, history);
      setRound({ phase: 'early', ms: -elapsed });
      return;
    }

    const timedOut = elapsed > WINDOW_MS;
    const ms = timedOut ? WINDOW_MS + 1 : elapsed;
    const result = { phase: 'result', ms, account, uploadFailed: false } as const;
    const canUpload = !timedOut && account !== null;
    const record = { ms, at: now };
    const history = addQuickClickRecord(readHistory(account), record, canUpload);
    writeHistory(account, history);
    setRound(result);
    setBookedSession(session);
    setInCheckout(full && !timedOut);

    if (canUpload) {
      void uploadPending(account, () => {
        if (history.pending !== record) return;
        setRound((current) => current === result ? { ...result, uploadFailed: true } : current);
      });
    }
  }

  function startRound() {
    const active: ActiveRound = { openAt: Date.now() + serverOffset + COUNTDOWN_MS, offset: serverOffset };
    activeRound.current = active;

    function tick() {
      const now = Date.now() + active.offset;
      const elapsed = now - active.openAt;
      if (elapsed > WINDOW_MS) {
        finishRound(active, now);
        return;
      }

      setRound({ phase: elapsed < 0 ? 'countdown' : 'open', ms: Math.abs(elapsed), now, openAt: active.openAt, offline: failed });
      const untilBoundary = elapsed < 0 ? -elapsed : WINDOW_MS - elapsed + 1;
      active.timer = window.setTimeout(tick, Math.min(DISPLAY_TICK_MS, untilBoundary));
    }

    tick();
  }

  function book() {
    const active = activeRound.current;
    if (!active) return;

    const now = Date.now() + active.offset;
    const startedAt = active.openAt - COUNTDOWN_MS;
    if (now - startedAt < REPEAT_GUARD_MS) return;
    finishRound(active, now);
  }

  const completed = round.phase === 'result' || round.phase === 'early' ? round : null;
  const { best, records } = useMemo(() => readHistory(ownerId), [readHistory, ownerId, completed]);
  const countdown = round.phase === 'countdown';
  const playing = countdown || round.phase === 'open';
  const result = completed?.phase === 'result' ? { ...completed, ...clickRank(completed.ms) } : null;
  const resultBin = result && result.account === ownerId ? Math.floor(result.ms / 1000) : -1;
  const markedBin = resultBin >= 0 && resultBin < distribution.length;
  const locked = playing || inCheckout;
  const recordPanel = useRef<HTMLElement>(null);
  const showRecords = completed !== null && !inCheckout;
  useEffect(() => { if (showRecords) recordPanel.current!.focus(); }, [showRecords]);

  return (
    <div className="bg-[#eef0f3] pb-16 break-keep text-slate-950 [color-scheme:light]">
      <section aria-label="연습 설정" className="border-b border-slate-300 bg-white">
        <div className="practice-settings">
          <div className="practice-intro">
            <h1>빠른 클릭</h1>
            <p>예매처와 공연을 고르고 티켓오픈에 맞춰 예매하세요.</p>
          </div>
          <fieldset className="practice-sites" disabled={locked}>
            <legend className="sr-only">연습 예매처</legend>
            {concerts.map(({ id, site: name }, index) => (
              <label key={id}>
                <input type="radio" name="site" checked={site === index} disabled={locked} onChange={() => selectSite(index)} />
                <span>{name}</span>
              </label>
            ))}
          </fieldset>
          <label className="practice-concert">
            연습 공연
            <select disabled={locked} value={concert.id} onChange={(event) => selectSite(event.target.selectedIndex)}>
              {concerts.map(({ id, artist, title }) => <option key={id} value={id}>{artist} – {title}</option>)}
            </select>
          </label>
          <fieldset className="practice-range" disabled={locked}>
            <legend className="sr-only">연습 범위</legend>
            {['예매 전 과정', '클릭 기록만'].map((label, index) => (
              <label key={label}>
                <input type="radio" name="practice-mode" checked={full === (index === 0)} onChange={() => setFull(index === 0)} />
                {label}
              </label>
            ))}
          </fieldset>
          <BookingGuide key={site} site={site} playing={locked} />
          {failed && (
            <div role="status" className="basis-full text-sm text-[#a33a00]">
              <p>서버 시간 확인 실패</p>
              <p>기기 시간으로 기록을 측정합니다.</p>
            </div>
          )}
        </div>
      </section>

      <div className="practice-stack">
        {completed && showRecords && (
          <section ref={recordPanel} tabIndex={-1} aria-label="연습 기록"
            className="grid min-w-0 scroll-mt-20 items-start gap-5 bg-[#0b0b12] p-4 text-white outline-none sm:p-6 lg:grid-cols-2">
            <div className="flex flex-wrap items-center justify-between gap-5 lg:col-span-2">
              {completed.phase === 'early' && (
                <div role="status" className="space-y-3">
                  <p className={`${pixelFont} text-2xl text-[#ff2e2e] [text-shadow:3px_3px_0_#000]`}>TOO EARLY</p>
                  <p className="text-[#c7c7e0]">오픈 {formatSeconds(completed.ms)} 전에 눌렀습니다</p>
                  <p className="sr-only">아직 열리지 않았습니다</p>
                </div>
              )}
              {result && (
                <div role="status" aria-label="클릭 결과" className="space-y-3">
                  <p className={`${pixelFont} text-xs text-[#35e1ff]`}>TIME</p>
                  <p className={`${pixelFont} text-[32px] [text-shadow:4px_4px_0_#9e0000] sm:text-[44px]`}>{displaySeconds(result.ms)}</p>
                  {result.ms > WINDOW_MS && <p className="text-[#ffd23f]">시간 초과</p>}
                  <div className={`${pixelFont} flex flex-wrap gap-3 text-xs`}>
                    <span className="border-[3px] border-white px-3 py-2">RANK #{number.format(result.rank)}</span>
                    <span className="border-[3px] border-white bg-[#ffd23f] px-3 py-2 text-[#0b0b12]">TOP {result.topPercent}%</span>
                  </div>
                  <p className="text-sm text-[#c7c7e0]">
                    전체 {number.format(result.total)}명 (실제 {number.format(result.real)}명, 가상 {number.format(result.virtual)}명)
                  </p>
                  {result.uploadFailed && <p className="text-sm text-[#ffd23f]">기록 업로드 실패</p>}
                </div>
              )}
              <div className="flex w-full flex-col gap-3 sm:w-auto">
                <div role="group" aria-label="내 최고 기록" className={`${pixelFont} flex items-center gap-3.5 border-[3px] border-white bg-[#15151f] px-4 py-3`}>
                  <span className="text-[11px] text-[#ffd23f]">BEST</span>
                  <span>{best ? displaySeconds(best.ms) : '—'}</span>
                </div>
                {result && result.ms <= WINDOW_MS && (
                  <button type="button" className={`${gameButton} bg-[#15151f]`} onClick={() => setInCheckout(true)}>모의 예매 이어가기</button>
                )}
                <button type="button" className={`${gameButton} bg-[#ffd23f] text-[#0b0b12]`} onClick={startRound}>다시 하기</button>
              </div>
            </div>
            <section className={`${panelStyle} space-y-3`} aria-labelledby="quick-click-map">
              <h2 id="quick-click-map" className={panelHeading}>CLICK MAP 0-{distribution.length}s</h2>
              <div role="img" aria-label={markedBin ? `가상 클릭 분포, 내 기록 ${resultBin}–${resultBin + 1}초 구간` : '가상 클릭 분포'}
                aria-describedby="quick-click-map-description"
                className="flex h-32 items-end gap-1 border-b-[3px] border-[#3a3a52] pt-[5px]">
                {distribution.map(({ start, fraction }) => (
                  <div key={start} className={`min-h-1 flex-1 ${start === resultBin ? 'bg-[#ffd23f]' : 'bg-[#595972]'}`}
                    style={{ height: `${fraction / distribution[0].fraction * 100}%` }} />
                ))}
              </div>
              <p id="quick-click-map-description" className="text-[13px] leading-relaxed text-[#c7c7e0]">
                가상 참여자 {number.format(virtual)}명이 누른 시각 분포입니다. 노란 막대가 내 기록 구간입니다.
              </p>
            </section>

            <section className={`${panelStyle} space-y-2.5`} aria-labelledby="quick-click-recent">
              <h2 id="quick-click-recent" className={panelHeading}>RECENT</h2>
              {records.length > 0 ? (
                <ul className="space-y-2.5">
                  {records.slice().reverse().map((record, index) => (
                    <li key={`${record.at}:${index}`} className={`${pixelFont} flex flex-wrap justify-between gap-2 text-xs leading-relaxed`}>
                      {record.type === 'EARLY' ? (
                        <>
                          <span className="text-[#ff2e2e]">EARLY</span>
                          <span className="text-[#c7c7e0]">-</span>
                        </>
                      ) : (
                        <>
                          <span>{record.ms > WINDOW_MS ? '시간 초과' : displaySeconds(record.ms)}</span>
                          <span className={record.ms === best?.ms ? 'text-[#ffd23f]' : 'text-[#c7c7e0]'}>#{number.format(clickRank(record.ms).rank)}</span>
                        </>
                      )}
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-[13px] text-[#c7c7e0]">아직 기록이 없습니다.</p>
              )}
              <p className="text-[13px] leading-relaxed text-[#c7c7e0]">
                최근 기록은 이 브라우저에 저장됩니다. 로그인하면 유효한 최고 기록만 서버에 저장됩니다. 공개 랭킹은 없습니다.
              </p>
            </section>

          </section>
        )}

        {result && result.ms <= WINDOW_MS && <PracticeCheckout open={inCheckout} concert={concert} session={bookedSession}
          ms={result.ms} rank={result.rank} onExit={() => setInCheckout(false)} />}

        <Storefront concert={concert} session={session} disabled={locked} onSession={setSession}>
          {completed ? <p className="store-ended">이번 판이 끝났습니다. 위 기록에서 다시 시작할 수 있습니다.</p> : (
            <>
              <OpeningClock offset={offset} failed={failed} active={playing ? round : null} />
              {playing && (
                <div className="store-countdown" data-open={!countdown}>
                  <p role="status">{countdown ? '티켓오픈까지' : '예매 진행 중'}</p>
                  <p>{countdown ? formatCountdown(round.ms) : `+${formatDuration(round.ms)}`}</p>
                </div>
              )}
              <button key={playing ? 'book' : 'start'} type="button" className="ticket-primary store-button"
                disabled={!playing && offset === null && !failed} aria-disabled={playing ? countdown : undefined}
                onClick={playing ? book : startRound}>
                {playing ? '예매하기' : '연습 시작'}
              </button>
              <p className="store-small">티켓오픈 전에 누르면 실패로 기록됩니다.</p>
            </>
          )}
        </Storefront>

        <Link to="/practice" className="justify-self-center py-3 text-sm font-semibold text-slate-700 underline underline-offset-4">좌석 게임으로</Link>
      </div>
    </div>
  );
}
