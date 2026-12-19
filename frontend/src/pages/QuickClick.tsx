import PracticeCheckout from '../features/practice/PracticeCheckout';
import { type CSSProperties, useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { concerts } from '../features/practice/concertExamples';
import ConcertNotice from '../features/practice/ConcertNotice';
import OpeningClock from '../features/practice/OpeningClock';
import { Link } from 'react-router-dom';
import { postResult } from '../api/practice';
import { clickDistribution, clickRank, formatSeconds, N, W } from '../features/practice/clickRank';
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
const buttonStyle = `min-h-11 max-w-full border-[3px] px-8 py-3.5 text-lg font-extrabold sm:px-10 ${focusStyle}`;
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

function displayTimer(ms: number): string {
  const minutes = String(Math.floor(ms / 60_000)).padStart(2, '0');
  const seconds = (ms % 60_000 / 1000).toFixed(3).padStart(6, '0');
  return `${minutes}:${seconds}`;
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
  const meron = concert.id === 'melon';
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
  const bookingStyle = countdown
    ? 'border-[#595972] bg-[#3a3a52] text-[#c7c7e0] shadow-[5px_5px_0_#000]'
    : 'border-white bg-[var(--brand)] text-white';

  return (
    <section className="bg-[#0b0b12] px-4 pt-8 pb-16 text-white sm:px-8 sm:pt-10">
      <div className="mx-auto max-w-[1216px] space-y-7">
        <header className="flex flex-wrap items-end justify-between gap-4">
          <div className="max-w-[780px] space-y-2.5">
            <p className={`${pixelFont} text-xs text-[#35e1ff]`}>QUICK CLICK</p>
            <h1 className="text-[32px] font-extrabold [text-shadow:3px_3px_0_#9e0000]">빠른 클릭</h1>
            <p className="text-[15px] text-[#c7c7e0]">
              가상 예매처와 회차를 고르고 준비 사항을 확인하세요. 실제 판매와 무관한 PC 예매 연습입니다. 오픈 시각에 맞춰 예매하면 {number.format(N)}명 기준 순위를 볼 수 있습니다.
            </p>
            {failed && (
              <div role="status" className="text-sm text-[#ffd23f]">
                <p>서버 시간 확인 실패</p>
                <p>기기 시간으로 기록을 측정합니다.</p>
              </div>
            )}
          </div>
        </header>

        <fieldset className="flex flex-wrap gap-2" disabled={playing || inCheckout}>
          <legend className="sr-only">연습 범위</legend>
          {['예매 전 과정', '클릭 기록만'].map((label, index) =>
            <label key={label} className="flex min-h-11 cursor-pointer items-center gap-2 rounded-lg border border-slate-600 px-4 text-sm font-bold has-checked:border-cyan-300 has-checked:text-cyan-300">
              <input type="radio" name="practice-mode" className="accent-cyan-300" checked={full === (index === 0)} onChange={() => setFull(index === 0)} />
              {label}
            </label>)}
        </fieldset>

        <div style={{ '--brand': concert.color, '--tint': concert.color + '13' } as CSSProperties}
          className="grid items-start gap-4 rounded-2xl border-t-4 border-[var(--brand)] bg-[var(--tint)] p-3 break-keep text-slate-950 sm:p-5 lg:grid-cols-[minmax(0,0.92fr)_minmax(0,1.2fr)]">
          <ConcertNotice site={site} session={session} playing={playing || inCheckout} onSite={selectSite} onSession={setSession} />
          <div className={`flex min-w-0 flex-col items-center justify-center gap-5 p-4 text-center text-white sm:p-8 lg:sticky lg:top-20 ${meron
            ? 'bg-[#092d28]' : 'rounded-2xl bg-[#191936]'}`}>
            <p aria-label="예매 대상" className="text-sm font-bold">
              {concert.site} / {concert.artist} / {concert.dates[session]}
            </p>
            {!completed && (
              <>
                <OpeningClock offset={offset} failed={failed} active={playing ? round : null} />
                <div className="flex min-h-12 w-full items-center justify-center gap-4 rounded-lg bg-[#0b0b12] font-mono font-bold">
                  {playing ? (
                    <>
                      <p role="status" className={countdown ? 'text-[#ffd23f]' : 'text-[#5dff5d]'}>
                        {countdown ? 'OPEN IN' : 'OPEN!'}
                      </p>
                      <p className="text-lg">{countdown ? '' : '+'}{displayTimer(round.ms)}</p>
                    </>
                  ) : <p className="text-sm text-slate-300">팬클럽 선예매 대기</p>}
                </div>
              </>
            )}

            {round.phase === 'early' && (
              <div role="status" className="space-y-3">
                <p className={`${pixelFont} text-2xl text-[#ff2e2e] [text-shadow:3px_3px_0_#000] sm:text-[28px]`}>TOO EARLY</p>
                <p className="text-[17px] text-[#c7c7e0]">오픈 {formatSeconds(round.ms)} 전에 눌렀습니다</p>
                <p className="sr-only">아직 열리지 않았습니다</p>
              </div>
            )}

            {result && !inCheckout && (
              <div role="status" aria-label="클릭 결과" className="space-y-4">
                <p className={`${pixelFont} text-sm text-[#35e1ff]`}>TIME</p>
                <p className={`${pixelFont} text-[34px] [text-shadow:5px_5px_0_#9e0000] sm:text-[56px]`}>{displaySeconds(result.ms)}</p>
                {result.ms > WINDOW_MS && <p className="text-[#ffd23f]">시간 초과</p>}
                <div className={`${pixelFont} flex flex-wrap justify-center gap-3 text-[13px]`}>
                  <span className="border-[3px] border-white px-3.5 py-2.5">RANK #{number.format(result.rank)}</span>
                  <span className="border-[3px] border-white bg-[#ffd23f] px-3.5 py-2.5 text-[#0b0b12]">TOP {result.topPercent}%</span>
                </div>
                <p className="text-sm text-[#c7c7e0]">
                  전체 {number.format(result.total)}명 (실제 {number.format(result.real)}명, 가상 {number.format(result.virtual)}명)
                </p>
                {result.uploadFailed && <p className="text-sm text-[#ffd23f]">기록 업로드 실패</p>}
              </div>
            )}

            {result && result.ms <= WINDOW_MS && !inCheckout && (
              <button className="min-h-11 font-bold underline underline-offset-4" onClick={() => setInCheckout(true)}>모의 예매 이어가기</button>
            )}
            {result && result.ms <= WINDOW_MS && <PracticeCheckout open={inCheckout} concert={concert} session={bookedSession}
              ms={result.ms} rank={result.rank} onExit={() => setInCheckout(false)} />}

            <button key={playing ? 'book' : round.phase === 'ready' ? 'start' : 'retry'}
              type="button" disabled={inCheckout || (round.phase === 'ready' && offset === null && !failed)}
              aria-disabled={playing ? countdown : undefined} onClick={playing ? book : startRound}
              className={`${buttonStyle} w-full py-5 text-[22px] ${meron ? 'rounded-md' : 'rounded-full'} ${playing
                ? bookingStyle
                : 'border-transparent bg-[var(--brand)] text-white disabled:opacity-50'}`}>
              {playing ? '예매하기' : round.phase === 'ready' ? '시작' : '다시 하기'}
            </button>
            {!completed && <p className="text-[13px] text-[#c7c7e0]">오픈 전에 누르면 실패</p>}
          </div>

        </div>

        {completed && !inCheckout && (
          <section aria-label="연습 기록" className="grid min-w-0 items-start gap-5 lg:grid-cols-2">
            <div className="flex flex-wrap items-center justify-between gap-3 lg:col-span-2">
              <h2 className="text-xl font-black">연습 기록</h2>
              <div role="group" aria-label="내 최고 기록"
                className={`${pixelFont} flex items-center gap-3.5 border-[3px] border-white bg-[#15151f] px-4 py-3 shadow-[4px_4px_0_#000]`}>
                <span className="text-[11px] text-[#ffd23f]">BEST</span>
                <span>{best ? displaySeconds(best.ms) : '—'}</span>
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

        <Link to="/practice"
          className={`block min-h-11 border-[3px] border-white bg-[#35e1ff] p-3.5 text-center font-extrabold text-[#0b0b12] shadow-[5px_5px_0_#000] ${focusStyle}`}>
          좌석 게임으로
        </Link>
      </div>
    </section>
  );
}
