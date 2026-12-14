import { useCallback, useEffect, useRef, useState } from 'react';
import { postResult } from '../api/practice';
import { clickRank, formatSeconds, W } from '../features/practice/clickRank';
import {
  addQuickClickRecord, readQuickClickRecords, writeQuickClickRecords, type QuickClickRecords,
} from '../features/practice/quickClickRecords';
import { useServerOffset } from '../hooks/useServerOffset';
import { useAuthStore } from '../store/authStore';

const pendingUploads = new Set<string>();
const COUNTDOWN_MS = 3000;
const WINDOW_MS = W * 1000;
const number = new Intl.NumberFormat('ko-KR');
const buttonStyle = 'w-full border-[3px] border-black px-4 py-4 font-black shadow-[4px_4px_0_#000] focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-white';

type Round =
  | { phase: 'ready' | 'open' | 'early' }
  | { phase: 'countdown'; seconds: number }
  | { phase: 'result'; ms: number; uploadFailed: boolean };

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
    if (elapsed < 0) {
      setRound({ phase: 'early' });
      return;
    }

    const timedOut = elapsed > WINDOW_MS;
    const ms = timedOut ? WINDOW_MS + 1 : elapsed;
    const result = { phase: 'result', ms, uploadFailed: false } as const;
    const account = signedInAccount(useAuthStore.getState());
    const canUpload = !timedOut && account !== null;
    const record = { ms, at: now };
    const history = addQuickClickRecord(readHistory(account), record, canUpload);
    writeHistory(account, history);
    setRound(result);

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
      const remaining = active.openAt - now;
      if (remaining > 0) {
        const seconds = Math.ceil(remaining / 1000);
        setRound({ phase: 'countdown', seconds });
        active.timer = window.setTimeout(tick, remaining - (seconds - 1) * 1000);
      } else if (remaining >= -WINDOW_MS) {
        setRound({ phase: 'open' });
        active.timer = window.setTimeout(tick, WINDOW_MS + remaining + 1);
      } else {
        finishRound(active, now);
      }
    }

    tick();
  }

  function book() {
    const active = activeRound.current;
    if (active) finishRound(active, Date.now() + active.offset);
  }

  const { best } = readHistory(ownerId);
  const countdown = round.phase === 'countdown';
  const playing = countdown || round.phase === 'open';
  const result = round.phase === 'result' ? { ...round, ...clickRank(round.ms) } : null;

  return (
    <section className="bg-[#0b0b12] px-4 py-8 text-white sm:px-6 sm:py-12">
      <div className="mx-auto max-w-lg space-y-5">
        <header className="space-y-3">
          <h1 className="text-xl leading-relaxed font-black text-[#35e1ff] sm:text-2xl" style={{ fontFamily: '"Press Start 2P", monospace' }}>
            빠른 클릭
          </h1>
          <p className="text-sm text-slate-200">예매가 열리는 순간 버튼을 눌러 반응 속도와 순위를 확인하세요.</p>
          {failed && (
            <div role="status" className="text-sm text-[#ffd23f]">
              <p>서버 시간 확인 실패</p>
              <p>기기 시간으로 기록을 측정합니다.</p>
            </div>
          )}
        </header>

        <div className="space-y-4 border-[3px] border-[#35e1ff] bg-[#171725] p-4 shadow-[4px_4px_0_#35e1ff] sm:p-6">
          {round.phase === 'ready' && (
            <button type="button" disabled={offset === null && !failed} onClick={startRound}
              className={`${buttonStyle} bg-[#ffd23f] text-black disabled:opacity-50`}>
              시작
            </button>
          )}

          {playing && (
            <>
              <p role="status" className="text-center font-mono text-2xl font-bold text-[#ffd23f]">
                {countdown ? round.seconds : '예매 오픈'}
              </p>
              <button type="button" aria-disabled={countdown} onClick={book}
                className={`${buttonStyle} text-xl ${countdown ? 'bg-slate-700 text-slate-200' : 'bg-[#ff2e2e] text-black'}`}>
                예매하기
              </button>
            </>
          )}

          {round.phase === 'early' && (
            <p role="status" className="font-bold text-[#ff7272]">아직 열리지 않았습니다</p>
          )}

          {result && (
            <div className="space-y-2">
              <div role="status" aria-label="클릭 결과" className="space-y-2 border-[3px] border-[#5dff5d] p-4">
                <p className="font-mono text-3xl font-bold text-[#5dff5d]">{formatSeconds(result.ms)}</p>
                <p className="text-lg font-bold">{number.format(result.total)}명 중 {number.format(result.rank)}위</p>
                <p className="font-bold text-[#ffd23f]">상위 {result.topPercent}%</p>
                <p className="text-sm text-slate-200">실제 {number.format(result.real)}명 · 가상 {number.format(result.virtual)}명</p>
              </div>
              {result.uploadFailed && <p role="status" className="text-sm text-[#ffd23f]">기록 업로드 실패</p>}
            </div>
          )}

          {(round.phase === 'early' || round.phase === 'result') && (
            <button type="button" onClick={startRound} className={`${buttonStyle} bg-[#ffd23f] text-black`}>
              다시 하기
            </button>
          )}
        </div>

        <p className="flex flex-wrap justify-between gap-2 text-sm text-slate-200">
          내 최고 기록
          <span className="font-mono font-bold text-[#5dff5d]">{best ? formatSeconds(best.ms) : '—'}</span>
        </p>
      </div>
    </section>
  );
}
