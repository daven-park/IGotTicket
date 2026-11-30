import { useState, useEffect, useCallback, useRef } from 'react';
import { useParams, useLocation, useNavigate } from 'react-router-dom';
import { Concert } from '../types/concert';
import { QueueEnterResponse, QueueStatus } from '../types/queue';
import { getConcertById } from '../api/concert';
import { enterQueue, getQueueStatus, getQueueToken, replaceQueue, takeOverQueue } from '../api/queue';
import { useQueueSSE } from '../hooks/useQueueSSE';
import { useAuthStore } from '../store/authStore';
import { clearQueueTabSession, getQueueClientId, queueTabStorageKey, readQueueTabSession, saveQueueTabSession } from '../utils/queueTab';

type Step = 'CHECKING' | 'WAITING' | 'ADMISSION_IN_PROGRESS' | 'ERROR';
function formatSeconds(sec: number) {
  return `${String(Math.floor(sec / 60)).padStart(2, '0')}:${String(sec % 60).padStart(2, '0')}`;
}

export default function QueueWait() {
  const { concertId } = useParams<{ concertId: string }>();
  const id = Number(concertId);
  const navigate = useNavigate();
  const location = useLocation();
  const { user } = useAuthStore();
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

  const admitted = useCallback((token: string) => {
    clearQueueTabSession(id);
    navigate(`/booking-room/${id}`, { state: { queueToken: token }, replace: true });
  }, [id, navigate]);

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
        && current?.uuid === status.uuid && current.ownerClientId === clientId) admitted(token.token);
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
          navigate(`/concerts/${id}`, { replace: true });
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
            navigate(`/concerts/${id}`, { replace: true });
            return;
          }
          throw error;
        }
        if (signal.aborted) return;
        const current = readQueueTabSession(id);
        if (current?.uuid !== saved.uuid) throw new Error('Queue session changed during restore');
        if (status.uuid !== saved.uuid || !['WAITING', 'READY'].includes(status.status)) {
          clearQueueTabSession(id);
          navigate(`/concerts/${id}`, { replace: true });
          return;
        }
        applyEntry({ ...status, owner: current.ownerClientId === clientId, ownerClientId: current.ownerClientId, reused: true }, false);
        if (status.status === 'READY') await claimToken(status, signal);
      }
    }, '대기열에 입장하지 못했습니다. 잠시 후 다시 시도해 주세요.');
  }, [applyEntry, claimToken, clientId, id, navigate, run]);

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
      if (!user) navigate('/login', { state: { from: { pathname: `/concerts/${id}` } }, replace: true });
      else if (!Number.isInteger(id) || id <= 0) navigate('/', { replace: true });
      else {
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
  }, [begin, id, navigate, user]);

  useEffect(() => {
    let live = true;
    getConcertById(id).then((value) => { if (live) setConcert(value); }).catch(() => {});
    return () => { live = false; };
  }, [id]);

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
        if (!signal.aborted) applyEntry(entry);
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
  const total = queueStatus?.totalWaiting ?? 1;
  const progress = total > 0 ? Math.max(0, Math.min(100, ((total - position) / total) * 100)) : 0;

  return (
    <div className="min-h-screen bg-[#0a0a0b] text-[#f5f5f7] flex flex-col font-display">
      {/* Header */}
      <header className="border-b border-[#2a2a2e] px-5 py-4">
        <div className="flex items-center justify-between">
          <div className="flex items-start leading-none">
            <span className="font-logo text-[15px] font-black tracking-tighter text-white leading-none">IGoT</span>
            <div className="flex flex-col items-start leading-none">
              <span className="font-logo text-[15px] font-black tracking-tighter text-[#ff2d55] leading-none">T</span>
              <span className="font-logo text-[8px] font-bold tracking-[0.15em] text-[#8e8e93] leading-none mt-0.5">icket</span>
            </div>
          </div>
          {concert && (
            <span className="text-xs text-[#8e8e93] truncate max-w-[200px]">{concert.title}</span>
          )}
        </div>
      </header>

      {/* Content */}
      <div className="flex flex-col flex-1 overflow-y-auto">
        {step === 'ERROR' && (
          <div className="flex flex-col items-center justify-center flex-1 gap-6 py-16 px-6 text-center">
            <div>
              <p className="text-white font-semibold text-lg mb-2">대기열에 입장할 수 없습니다</p>
              <p className="text-[#8e8e93] text-sm">{errorMessage}</p>
            </div>
            <button
              onClick={() => { if (retryAfter <= 0) retryRef.current(); }}
              disabled={retryAfter > 0}
              className="w-full max-w-xs py-3 bg-[#e8003d] text-white font-bold text-sm hover:bg-[#c20033] transition-colors"
            >
              {retryAfter > 0 ? `${retryAfter}초 후 다시 시도` : '다시 시도'}
            </button>
          </div>
        )}

        {step === 'CHECKING' && (
          <div className="flex flex-col items-center justify-center flex-1 gap-6 py-16">
            <div className="relative w-16 h-16">
              <div className="absolute inset-0 rounded-full border-4 border-[#2a2a2e]" />
              <div className="absolute inset-0 rounded-full border-4 border-t-[#ff2d55] animate-spin" />
            </div>
            <div className="text-center">
              <p className="text-white font-semibold text-lg mb-1">대기열 입장 중</p>
              <p className="text-[#8e8e93] text-sm">잠시만 기다려주세요...</p>
            </div>
          </div>
        )}

        {step === 'WAITING' && (
          <div className="flex flex-col items-center justify-center flex-1 gap-8 py-8 px-6 text-center">
            <div>
              <p className="text-xs font-bold text-[#8e8e93] uppercase tracking-widest mb-3">현재 대기 순번</p>
              <div className="relative inline-flex items-center justify-center">
                <div className="absolute inset-0 rounded-full bg-[#ff2d55]/10 animate-ping" />
                <div className="relative bg-[#141416] border-2 border-[#ff2d55]/40 rounded-full w-40 h-40 flex items-center justify-center">
                  <span className="font-mono text-6xl font-bold text-[#ff2d55]">
                    {position.toLocaleString()}
                  </span>
                </div>
              </div>
              <p className="text-sm text-[#8e8e93] mt-3">전체 {total.toLocaleString()}명 대기 중</p>
            </div>

            <div className="w-full max-w-sm">
              <div className="flex justify-between text-xs text-[#8e8e93] mb-2">
                <span>진행률</span>
                <span>{Math.round(progress)}%</span>
              </div>
              <div className="w-full h-2 bg-[#1c1c1f] rounded-full overflow-hidden">
                <div
                  className="h-full rounded-full transition-all duration-1000"
                  style={{ width: `${progress}%`, background: 'linear-gradient(90deg, #e8003d, #ff2d55)' }}
                />
              </div>
            </div>

            <div className="bg-[#141416] border border-[#2a2a2e] rounded-2xl px-8 py-5">
              <p className="text-xs text-[#8e8e93] mb-2">예상 대기 시간</p>
              <p className="font-mono text-4xl font-bold text-white">{formatSeconds(countdown)}</p>
            </div>

            <p className="text-xs text-[#8e8e93] max-w-xs">
              창을 닫지 마세요. 순서가 되면 자동으로 예매 화면으로 이동합니다.
            </p>
          </div>
        )}

        {step === 'ADMISSION_IN_PROGRESS' && (
          <div className="flex flex-col items-center justify-center flex-1 gap-6 py-16 px-6 text-center">
            <div>
              <p className="text-white font-semibold text-lg mb-2">다른 탭에서 대기 중</p>
              <p className="text-[#8e8e93] text-sm">같은 대기열의 입장 토큰은 한 탭에서만 사용할 수 있습니다.</p>
            </div>
            <button
              onClick={handleTakeOver}
              className="w-full max-w-xs py-3 bg-[#e8003d] text-white font-bold text-sm hover:bg-[#c20033] transition-colors"
            >
              이 창에서 계속 진행
            </button>
            <button
              onClick={handleReplace}
              className="text-sm text-[#8e8e93] underline underline-offset-4 hover:text-white transition-colors"
            >
              기존 권한을 포기하고 새 대기열로 이동
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
