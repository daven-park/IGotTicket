import { useState, useEffect, useCallback, useRef } from 'react';
import { useId } from 'react';
import { useParams, useLocation, useNavigate } from 'react-router-dom';
import { Concert } from '../types/concert';
import { QueueEnterResponse, QueueStatus, QueueToken } from '../types/queue';
import { getConcertById } from '../api/concert';
import { enterQueue, getQueueStatus, getQueueToken, replaceQueue, takeOverQueue } from '../api/queue';
import { realNumber } from '../features/real/briefing';
import type { RealRoom } from '../types/real';
import { useQueueSSE } from '../hooks/useQueueSSE';
import { useAuthStore } from '../store/authStore';
import { clearQueueTabSession, getQueueClientId, queueTabStorageKey, readQueueTabSession, saveQueueTabSession } from '../utils/queueTab';

type Step = 'CHECKING' | 'WAITING' | 'ADMISSION_IN_PROGRESS' | 'ERROR';
function formatSeconds(sec: number) {
  return `${String(Math.floor(sec / 60)).padStart(2, '0')}:${String(sec % 60).padStart(2, '0')}`;
}

export default function QueueWait() {
  const { concertId } = useParams<{ concertId: string }>();
  return <QueueWaitScreen key={concertId} concertId={Number(concertId)} />;
}

type RealQueueDetails = {
  room: RealRoom;
  clickMs: number | null;
};

export function QueueWaitScreen({ concertId: id, real }: { concertId: number; real?: RealQueueDetails }) {
  const navigate = useNavigate();
  const location = useLocation();
  const { user } = useAuthStore();
  const detailPath = real ? `/real/${real.room.roomId}` : `/concerts/${id}`;
  const realMode = real !== undefined;
  const [dark, setDark] = useState(false);
  const titleId = useId();
  const [step, setStep] = useState<Step>('CHECKING');
  const [concert, setConcert] = useState<Concert | null>(null);
  const [queueUuid, setQueueUuid] = useState<string | null>(null);
  const [queueStatus, setQueueStatus] = useState<QueueStatus | null>(null);
  const [countdown, setCountdown] = useState(0);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [retryAfter, setRetryAfter] = useState(0);
  const channelRef = useRef<BroadcastChannel | null>(null);
  const clientId = useRef(getQueueClientId()).current;
  const ownerRef = useRef(false);
  const tokenRequestedRef = useRef(false);
  const mountedRef = useRef(false);
  const generationRef = useRef(0);
  const requestRef = useRef<AbortController | null>(null);
  const modeRef = useRef<'enter' | 'restore'>('restore');
  const retryRef = useRef<() => void>(() => {});
  const routeDecisionRef = useRef(location.state);
  routeDecisionRef.current = location.state;

  const fail = useCallback((message: string, error?: unknown) => {
    const header = (error as { response?: { headers?: Record<string, unknown> } })?.response?.headers?.['retry-after'];
    const seconds = Number(header);
    const until = typeof header === 'string' ? Date.parse(header) : NaN;
    setRetryAfter(Number.isFinite(seconds) && seconds > 0 ? Math.ceil(seconds)
      : Number.isFinite(until) ? Math.max(0, Math.ceil((until - Date.now()) / 1000)) : 0);
    setErrorMessage(message);
    setStep('ERROR');
  }, []);

  // An abort and generation fence cover both transport deadlines and old routes.
  const run = useCallback(async (action: (signal: AbortSignal) => Promise<void>, message: string) => {
    if (requestRef.current || !mountedRef.current) return;
    const controller = new AbortController();
    requestRef.current = controller;
    const generation = generationRef.current;
    let timer: ReturnType<typeof setTimeout>;
    const deadline = new Promise<never>((_, reject) => {
      controller.signal.addEventListener('abort', () => reject(new Error('Queue request cancelled')), { once: true });
      timer = setTimeout(() => controller.abort(), 10_000);
    });
    try { await Promise.race([action(controller.signal), deadline]); }
    catch (error) {
      if (mountedRef.current && generationRef.current === generation) fail(message, error);
    } finally {
      clearTimeout(timer!);
      if (requestRef.current === controller) requestRef.current = null;
    }
  }, [fail]);

  const admitted = useCallback((admission: QueueToken) => {
    clearQueueTabSession(id);
    if (realMode) navigate(`${detailPath}/booking`, { state: { admission }, replace: true });
    else navigate(`/booking-room/${id}`, { state: { queueToken: admission.token }, replace: true });
  }, [detailPath, id, navigate, realMode]);

  const applyEntry = useCallback((entry: QueueEnterResponse, broadcast = true) => {
    setQueueUuid(entry.uuid);
    setQueueStatus(entry);
    setCountdown(entry.estimatedWaitSeconds ?? 0);
    ownerRef.current = broadcast ? entry.owner : entry.ownerClientId === clientId;
    saveQueueTabSession(id, { uuid: entry.uuid, ownerClientId: entry.ownerClientId });
    if (broadcast) channelRef.current?.postMessage({ type: 'QUEUE_SESSION_UPDATED', entry });
    setStep('WAITING');
  }, [clientId, id]);

  const claimToken = useCallback(async (status: QueueStatus, signal: AbortSignal) => {
    if (tokenRequestedRef.current) return;
    const stored = readQueueTabSession(id);
    if (!ownerRef.current || stored?.uuid !== status.uuid || stored.ownerClientId !== clientId) {
      setStep('ADMISSION_IN_PROGRESS');
      return;
    }
    tokenRequestedRef.current = true;
    try {
      const token = await getQueueToken(status.uuid, clientId);
      const current = readQueueTabSession(id);
      if (!signal.aborted && mountedRef.current && ownerRef.current
        && current?.uuid === status.uuid && current.ownerClientId === clientId) admitted(token);
    } catch (error) {
      if (!signal.aborted) tokenRequestedRef.current = false;
      throw error;
    }
  }, [admitted, clientId, id]);

  const begin = useCallback(() => {
    retryRef.current = begin;
    tokenRequestedRef.current = false;
    setErrorMessage(null);
    setStep('CHECKING');
    void run(async (signal) => {
      if (modeRef.current === 'enter') {
        const entry = await enterQueue({ concertId: id, clientId }, { signal, retry: false });
        if (!signal.aborted) {
          applyEntry(entry);
          if (entry.status === 'READY') await claimToken(entry, signal);
        }
      } else {
        const saved = readQueueTabSession(id);
        if (!saved || !saved.uuid || !saved.ownerClientId) {
          clearQueueTabSession(id);
          navigate(detailPath, { replace: true });
          return;
        }
        let status: QueueStatus;
        try {
          status = await getQueueStatus(saved.uuid);
        } catch (error) {
          if (signal.aborted) return;
          const code = (error as { response?: { status?: number } })?.response?.status;
          if ((code === 403 || code === 404 || code === 410)
            && readQueueTabSession(id)?.uuid === saved.uuid) {
            clearQueueTabSession(id);
            navigate(detailPath, { replace: true });
            return;
          }
          throw error;
        }
        if (signal.aborted) return;
        const current = readQueueTabSession(id);
        if (current?.uuid !== saved.uuid) throw new Error('Queue session changed during restore');
        if (status.uuid !== saved.uuid || !['WAITING', 'READY'].includes(status.status)) {
          clearQueueTabSession(id);
          navigate(detailPath, { replace: true });
          return;
        }
        applyEntry({ ...status, owner: current.ownerClientId === clientId, ownerClientId: current.ownerClientId, reused: true }, false);
        if (status.status === 'READY') await claimToken(status, signal);
      }
    }, '대기열에 입장하지 못했습니다. 잠시 후 다시 시도해 주세요.');
  }, [applyEntry, claimToken, clientId, detailPath, id, navigate, run]);

  useEffect(() => {
    mountedRef.current = true;
    const generation = ++generationRef.current;
    tokenRequestedRef.current = false;
    ownerRef.current = false;
    setQueueUuid(null);
    setQueueStatus(null);
    modeRef.current = routeDecisionRef.current?.queueRequiredFor === id ? 'enter' : 'restore';
    // Discard StrictMode's first mount before making a server request.
    void Promise.resolve().then(() => {
      if (!mountedRef.current || generationRef.current !== generation) return;
      if (!user) navigate('/login', { state: { from: { pathname: detailPath } }, replace: true });
      else if (!Number.isInteger(id) || id <= 0) navigate('/', { replace: true });
      else if (realMode && routeDecisionRef.current?.entry) {
        const entry: QueueEnterResponse = routeDecisionRef.current.entry;
        navigate(`${detailPath}/queue`, { replace: true, state: null });
        applyEntry(entry);
      } else {
        // Consume the click decision; refresh and back navigation restore a UUID.
        if (modeRef.current === 'enter') navigate(`/queue/${id}`, { replace: true, state: null });
        begin();
      }
    });
    return () => {
      mountedRef.current = false;
      generationRef.current += 1;
      requestRef.current?.abort();
      requestRef.current = null;
    };
  }, [applyEntry, begin, detailPath, id, navigate, realMode, user]);

  useEffect(() => {
    if (realMode) return;
    let live = true;
    getConcertById(id).then((value) => { if (live) setConcert(value); }).catch(() => {});
    return () => { live = false; };
  }, [id, realMode]);

  useEffect(() => {
    const channel = new BroadcastChannel(`ticketvault-queue:${id}`);
    channelRef.current = channel;
    channel.onmessage = (event: MessageEvent<{ type: string; entry: QueueEnterResponse }>) => {
      if (event.data.type === 'QUEUE_SESSION_UPDATED') applyEntry(event.data.entry, false);
    };
    const onStorage = (event: StorageEvent) => {
      if (event.key !== queueTabStorageKey(id)) return;
      const saved = readQueueTabSession(id);
      ownerRef.current = saved?.ownerClientId === clientId;
      if (saved) setQueueUuid(saved.uuid);
    };
    window.addEventListener('storage', onStorage);
    return () => {
      channel.close(); channelRef.current = null;
      window.removeEventListener('storage', onStorage);
    };
  }, [applyEntry, clientId, id]);

  const handleQueueUpdate = useCallback(async (status: QueueStatus) => {
    if (!mountedRef.current || status.uuid !== queueUuid) return;
    setQueueStatus(status);
    setCountdown(status.estimatedWaitSeconds ?? 0);
    if (status.status === 'READY') {
      retryRef.current = () => { tokenRequestedRef.current = false; void run((signal) => claimToken(status, signal), '입장 토큰을 발급하지 못했습니다. 다시 시도해 주세요.'); };
      await run((signal) => claimToken(status, signal), '입장 토큰을 발급하지 못했습니다. 다시 시도해 주세요.');
    } else if (status.status === 'EXPIRED') {
      modeRef.current = 'enter';
      await run(async (signal) => {
        const entry = await enterQueue({ concertId: id, clientId }, { signal, retry: false });
        if (signal.aborted) return;
        applyEntry(entry);
        if (entry.status === 'READY') await claimToken(entry, signal);
      }, '만료된 대기열 세션을 다시 시작하지 못했습니다.');
    }
  }, [applyEntry, claimToken, clientId, id, queueUuid, run]);

  useEffect(() => {
    if (step === 'WAITING' && queueStatus?.status === 'READY') void handleQueueUpdate(queueStatus);
  }, [step, queueStatus, handleQueueUpdate]);
  useQueueSSE(step === 'WAITING' ? queueUuid : null, handleQueueUpdate);

  useEffect(() => {
    if (step !== 'WAITING' && retryAfter <= 0) return;
    const timer = setInterval(() => {
      setCountdown((value) => Math.max(0, value - 1));
      setRetryAfter((value) => Math.max(0, value - 1));
    }, 1000);
    return () => clearInterval(timer);
  }, [step, retryAfter]);

  const handleTakeOver = () => {
    if (!queueUuid) return;
    retryRef.current = handleTakeOver;
    void run(async (signal) => {
      const entry = await takeOverQueue({ uuid: queueUuid, clientId });
      if (signal.aborted) return;
      tokenRequestedRef.current = false;
      applyEntry(entry);
      if (entry.status === 'READY') await claimToken(entry, signal);
    }, '예매 권한을 이 창으로 이전하지 못했습니다.');
  };
  const handleReplace = () => {
    if (!queueUuid || !window.confirm('기존 입장 권한을 포기하고 새 대기열로 이동할까요? 기존 순번은 복구할 수 없습니다.')) return;
    retryRef.current = handleReplace;
    void run(async (signal) => {
      const entry = await replaceQueue({ uuid: queueUuid, concertId: id, clientId });
      if (!signal.aborted) { tokenRequestedRef.current = false; applyEntry(entry); }
    }, '새 대기열을 시작하지 못했습니다.');
  };

  const position = queueStatus?.position ?? 0;
  const total = queueStatus?.totalWaiting ?? 0;
  const behind = Math.max(0, total - position);
  const progress = total > 0 ? Math.round((behind / total) * 100) : 0;
  const colors = dark ? 'bg-slate-900 text-slate-100' : 'bg-white text-slate-900';
  const primary = 'w-full max-w-xs rounded bg-rose-700 px-4 py-3 text-sm font-bold text-white hover:bg-rose-800 disabled:opacity-50';

  const panel = (
    <section
      role={real ? 'dialog' : undefined}
      aria-modal={real ? true : undefined}
      aria-labelledby={titleId}
      className={real ? `${colors} w-full max-w-md overflow-hidden rounded-lg shadow-2xl` : 'mx-auto w-full max-w-xl'}
    >
      <header className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-500/30 px-5 py-4">
        <h1 id={titleId} className="font-semibold">접속 대기 중</h1>
        <button
          type="button"
          aria-pressed={dark}
          onClick={() => setDark((value) => !value)}
          className="rounded border border-slate-500/40 px-3 py-1.5 text-xs font-semibold"
        >
          다크 모드
        </button>
      </header>
      <div className="space-y-5 px-5 py-6 text-center sm:px-8">
        {(real || concert) && <p className="break-words text-sm font-semibold">{real?.room.briefing.title ?? concert?.title}</p>}
        {step === 'ERROR' && (
          <div className="space-y-4">
            <div role="alert">
              <p className="font-semibold">대기열에 입장할 수 없습니다</p>
              <p className="mt-2 text-sm">{errorMessage}</p>
            </div>
            <button onClick={() => retryRef.current()} disabled={retryAfter > 0} className={primary}>
              {retryAfter > 0 ? `${retryAfter}초 후 다시 시도` : '다시 시도'}
            </button>
          </div>
        )}

        {step === 'CHECKING' && <p role="status" className="py-8 font-semibold">대기열 입장 중</p>}

        {step === 'WAITING' && (
          <>
            <div>
              <p className="text-sm font-semibold">{real ? '고객님의 대기순서' : '현재 대기 순번'}</p>
              <p className="mt-1 text-6xl font-bold tabular-nums text-rose-700" style={dark ? { color: '#fda4af' } : undefined}>
                {realNumber.format(position)}
              </p>
              {!real && <p className="mt-2 text-sm">전체 {realNumber.format(total)}명 대기 중</p>}
            </div>

            <div className="space-y-2 text-xs">
              <div className="flex justify-between">
                <span>앞 {realNumber.format(Math.max(0, position - 1))}명</span>
                <span>{progress}%</span>
                <span>뒤 {realNumber.format(behind)}명</span>
              </div>
              <div role="progressbar" aria-label="진행률" aria-valuenow={progress} className="h-2 overflow-hidden rounded-full bg-slate-500/25">
                <div className="h-full rounded-full bg-rose-600 transition-[width] duration-500" style={{ width: `${progress}%` }} />
              </div>
            </div>

            <dl className={`grid gap-4 rounded border border-slate-500/25 bg-slate-500/5 p-3 ${real ? 'grid-cols-2' : ''}`}>
              <div>
                <dt className="text-xs">예상 대기 시간</dt>
                <dd className="mt-1 font-mono text-xl font-bold">{formatSeconds(countdown)}</dd>
              </div>
              {real && (
                <div>
                  <dt className="text-xs">내 클릭 기록</dt>
                  <dd className="mt-1 font-mono text-xl font-bold">{real.clickMs === null ? '—' : `${realNumber.format(real.clickMs)} ms`}</dd>
                </div>
              )}
            </dl>

            <div className="space-y-1 text-xs leading-relaxed">
              <p>새로고침하거나 창을 닫으면 대기순서가 뒤로 밀립니다.</p>
              <p>순서가 되면 예매창이 자동으로 열립니다.</p>
            </div>
            {real && (
              <p className="border-t border-slate-500/25 pt-4 text-xs">
                실제 참여자 1명, 봇 {realNumber.format(real.room.briefing.competitors - 1)}명
              </p>
            )}
          </>
        )}

        {step === 'ADMISSION_IN_PROGRESS' && (
          <div className="space-y-4">
            <div>
              <p className="font-semibold">다른 탭에서 대기 중</p>
              <p className="mt-2 text-sm">같은 대기열의 입장 토큰은 한 탭에서만 사용할 수 있습니다.</p>
            </div>
            <button onClick={handleTakeOver} className={primary}>이 창에서 계속 진행</button>
            <button onClick={handleReplace} className="block w-full text-sm underline underline-offset-4">
              기존 권한을 포기하고 새 대기열로 이동
            </button>
          </div>
        )}
      </div>
    </section>
  );

  return real ? (
    <main data-theme={dark ? 'dark' : 'light'} className="relative min-h-dvh bg-slate-100 text-slate-900">
      <div inert className="mx-auto max-w-5xl px-5 py-12">
        <p className="mb-3 text-sm">{real.room.briefing.artist}</p>
        <p className="break-words text-3xl font-bold">{real.room.briefing.title}</p>
        <p className="mt-4 text-sm">{real.room.briefing.venue}</p>
      </div>
      <div className="fixed inset-0 flex overflow-y-auto bg-slate-950/65 p-4">
        <div className="m-auto flex w-full justify-center">{panel}</div>
      </div>
    </main>
  ) : (
    <main data-theme={dark ? 'dark' : 'light'} className={`min-h-dvh ${colors}`}>{panel}</main>
  );
}
