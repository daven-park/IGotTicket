import { QueueDisplay, siteNames } from '../features/ticket/TicketUI';
import { useState, useEffect, useCallback, useRef, useId } from 'react';
import { useParams, useLocation, useNavigate } from 'react-router-dom';
import { Concert } from '../types/concert';
import { QueueEnterResponse, QueueStatus, QueueToken } from '../types/queue';
import { getConcertById } from '../api/concert';
import { enterQueue, getQueueStatus, getQueueToken, replaceQueue, takeOverQueue } from '../api/queue';
import { formatRealSeconds, realNumber } from '../features/real/briefing';
import type { RealRoom } from '../types/real';
import { useQueueSSE } from '../hooks/useQueueSSE';
import { useAuthStore } from '../store/authStore';
import { clearQueueTabSession, getQueueClientId, queueTabStorageKey, readQueueTabSession, saveQueueTabSession } from '../utils/queueTab';

type Step = 'CHECKING' | 'WAITING' | 'ADMISSION_IN_PROGRESS' | 'ERROR';
const transportLabels = { sse: '실시간 연결', polling: '대체 조회 중' };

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
  const focusDialog = useCallback((dialog: HTMLElement | null) => {
    dialog?.focus({ preventScroll: true });
  }, []);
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
  const transport = useQueueSSE(step === 'WAITING' ? queueUuid : null, handleQueueUpdate);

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
  const colors = dark ? 'bg-slate-900 text-slate-100' : 'bg-white text-[#0a0a0a]';
  const muted = dark ? 'text-slate-300' : 'text-[#555]';
  const divider = dark ? 'border-slate-600' : 'border-[#e0e0e0]';
  const primary = 'min-h-11 w-full max-w-xs rounded bg-rose-700 px-4 py-3 text-sm font-bold text-white hover:bg-rose-800 disabled:opacity-50';

  const panel = (
    <section
      data-ticket={real?.room.briefing.flow}
      data-real-theme={real ? '' : undefined}
      role={real ? 'dialog' : undefined}
      aria-modal={real ? true : undefined}
      aria-labelledby={titleId}
      tabIndex={real ? -1 : undefined}
      ref={real ? focusDialog : undefined}
      className={real ? `${colors} w-full max-w-[480px] rounded-[var(--ticket-radius)] overflow-hidden shadow-[0_12px_40px_#0006]` : 'mx-auto w-full max-w-xl'}
    >
      <header className={`flex items-center justify-between gap-3 px-4 py-3 ${real ? 'ticket-mast' : 'border-b border-slate-500/30'}`}>
        {real && <strong>{siteNames[real.room.briefing.flow]}</strong>}
        <h1 id={titleId} className="text-sm font-bold">접속 대기 중</h1>
        <button
          type="button"
          aria-label="다크 모드"
          aria-pressed={dark}
          onClick={() => setDark((value) => !value)}
          className={`min-h-11 min-w-11 border px-3 text-xs font-semibold ${real ? 'border-current' : 'rounded border-slate-500/40'}`}
        >
          {real ? '다크' : '다크 모드'}
        </button>
      </header>
      <div className="space-y-[22px] px-5 py-6 text-center sm:px-7 sm:py-8">
        {(real || concert) && <p className={`break-words text-[15px] ${muted}`}>{real?.room.briefing.title ?? concert?.title}</p>}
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
            {real ? (
              <QueueDisplay flow={real.room.briefing.flow} position={position} behind={behind} progress={progress} seconds={countdown} />
            ) : (
              <>
                <div>
                  <p className="text-[15px]">현재 대기 순번</p>
                  <p className={`mt-1 wrap-anywhere font-mono text-5xl leading-none font-bold tracking-tight tabular-nums sm:text-7xl ${dark ? 'text-rose-300' : 'text-[#e8003d]'}`}>
                    {realNumber.format(position)}
                  </p>
                  <p className="mt-2 text-sm">전체 {realNumber.format(total)}명 대기 중</p>
                </div>

                <div className={`space-y-2 text-[13px] ${muted}`}>
                  <div role="progressbar" aria-label="진행률" aria-valuenow={progress} className={`h-3 overflow-hidden ${dark ? 'bg-slate-700' : 'bg-[#e0e0e0]'}`}>
                    <div className={`h-full motion-safe:transition-[width] motion-safe:duration-500 ${dark ? 'bg-rose-400' : 'bg-[#e8003d]'}`} style={{ width: `${progress}%` }} />
                  </div>
                  <div className="flex flex-wrap justify-between gap-2">
                    <span>앞 {realNumber.format(Math.max(0, position - 1))}명</span>
                    <span>{progress}%</span>
                    <span>뒤 {realNumber.format(behind)}명</span>
                  </div>
                </div>
              </>
            )}

            <dl className={`grid border-y ${divider} ${real ? 'grid-cols-2' : ''}`}>
              <div className="px-1 py-3.5">
                <dt className={`text-xs ${muted}`}>{real ? '예상 대기' : '예상 대기 시간'}</dt>
                <dd className="mt-1 wrap-anywhere text-lg font-extrabold tabular-nums">
                  {real ? `약 ${realNumber.format(countdown)}초` : formatSeconds(countdown)}
                </dd>
              </div>
              {real && (
                <div className={`border-l px-1 py-3.5 ${divider}`}>
                  <dt className={`text-xs ${muted}`}>내 클릭</dt>
                  <dd className="mt-1 wrap-anywhere font-mono text-lg font-bold tabular-nums">{real.clickMs === null ? '—' : formatRealSeconds(real.clickMs)}</dd>
                </div>
              )}
            </dl>

            <ul className={`list-disc space-y-1.5 pl-[18px] text-left text-[13px] leading-relaxed ${muted}`}>
              <li>새로고침해도 대기순서는 유지됩니다. 연결이 끊기거나 대기 시간이 초과되면 세션이 만료될 수 있습니다.</li>
              <li>순서가 되면 예매창이 자동으로 열립니다.</li>
            </ul>
            {real && (
              <div className={`flex flex-wrap justify-center gap-x-2 gap-y-1 text-xs ${muted}`}>
                <p>실제 참여자 1명, 봇 {realNumber.format(real.room.briefing.competitors - 1)}명</p>
                <p role="status">{transport ? transportLabels[transport] : '실시간 연결 중'}</p>
              </div>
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
            <button onClick={handleReplace} className="block min-h-11 w-full text-sm underline underline-offset-4">
              기존 권한을 포기하고 새 대기열로 이동
            </button>
          </div>
        )}
      </div>
    </section>
  );

  return real ? (
    <main data-theme={dark ? 'dark' : 'light'} className="relative min-h-dvh bg-slate-100 text-slate-900">
      <div inert aria-hidden="true" className="mx-auto max-w-[1280px] space-y-5 px-4 py-8 sm:px-8">
        <p className="text-sm text-slate-600">실전 모의 티켓팅 / 공연 상세</p>
        <div className="grid gap-6 md:grid-cols-[260px_minmax(0,1fr)] lg:grid-cols-[260px_minmax(0,1fr)_360px]">
          <div className="flex aspect-[3/4] max-w-[260px] flex-col justify-end gap-2 bg-[#e8003d] p-5 text-white">
            <p className="wrap-anywhere text-sm font-semibold">{real.room.briefing.artist}</p>
            <p className="wrap-anywhere text-2xl font-extrabold">{real.room.briefing.title}</p>
          </div>
          <div className="space-y-4 py-2">
            <p className="wrap-anywhere text-3xl font-extrabold">{real.room.briefing.title}</p>
            <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-5 gap-y-3 text-sm">
              <dt className="font-bold">장소</dt>
              <dd className="wrap-anywhere">{real.room.briefing.venue}</dd>
              <dt className="font-bold">수용 인원</dt>
              <dd>{realNumber.format(real.room.briefing.seats)}석</dd>
            </dl>
          </div>
          <div className="hidden min-h-[420px] border border-[#0a0a0a] bg-white lg:block" />
        </div>
      </div>
      <div className="fixed inset-0 overflow-y-auto bg-black/55 px-4 py-6 sm:py-[72px]">
        <div className="flex w-full justify-center">{panel}</div>
      </div>
    </main>
  ) : (
    <main data-theme={dark ? 'dark' : 'light'} className={`min-h-dvh ${colors}`}>{panel}</main>
  );
}
