import { useState, useEffect, useCallback, useRef } from 'react';
import { useParams } from 'react-router-dom';
import { Concert } from '../types/concert';
import { QueueEnterResponse, QueueStatus } from '../types/queue';
import { getConcertById, checkAvailability } from '../api/concert';
import { enterQueue, getQueueToken, replaceQueue, takeOverQueue } from '../api/queue';
import { useQueueSSE } from '../hooks/useQueueSSE';
import {
  clearQueueTabSession,
  getQueueClientId,
  queueTabStorageKey,
  readQueueTabSession,
  saveQueueTabSession,
} from '../utils/queueTab';

type Step = 'CHECKING' | 'WAITING' | 'ADMISSION_IN_PROGRESS' | 'ERROR';

function formatSeconds(sec: number) {
  const m = Math.floor(sec / 60);
  const s = sec % 60;
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
}

export default function QueueWait() {
  const { concertId } = useParams<{ concertId: string }>();
  const id = Number(concertId);

  const [step, setStep] = useState<Step>('CHECKING');
  const [concert, setConcert] = useState<Concert | null>(null);
  const [queueUuid, setQueueUuid] = useState<string | null>(null);
  const [queueStatus, setQueueStatus] = useState<QueueStatus | null>(null);
  const [countdown, setCountdown] = useState(0);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const countdownRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const queueChannelRef = useRef<BroadcastChannel | null>(null);
  const clientIdRef = useRef(getQueueClientId());
  const isQueueOwnerRef = useRef(false);
  const tokenRequestedRef = useRef(false);
  const clientId = clientIdRef.current;

  const sendAdmitted = useCallback((token: string | null) => {
    if (window.opener) {
      window.opener.postMessage(
        { type: 'QUEUE_ADMITTED', token, concertId: id },
        window.location.origin
      );
    }
    clearQueueTabSession(id);
    window.close();
  }, [id]);

  const applyQueueEntry = useCallback((entry: QueueEnterResponse, broadcast = true) => {
    setQueueUuid(entry.uuid);
    setQueueStatus({
      uuid: entry.uuid,
      position: entry.position ?? 0,
      totalWaiting: entry.totalWaiting ?? 0,
      estimatedWaitSeconds: entry.estimatedWaitSeconds ?? 0,
      status: entry.status,
    });
    setCountdown(entry.estimatedWaitSeconds ?? 0);
    isQueueOwnerRef.current = broadcast ? entry.owner : entry.ownerClientId === clientId;
    saveQueueTabSession(id, { uuid: entry.uuid, ownerClientId: entry.ownerClientId });
    if (broadcast) {
      queueChannelRef.current?.postMessage({ type: 'QUEUE_SESSION_UPDATED', entry });
    }
  }, [clientId, id]);

  useEffect(() => {
    const channel = new BroadcastChannel(`ticketvault-queue:${id}`);
    queueChannelRef.current = channel;
    channel.onmessage = (event: MessageEvent<{ type: string; entry: QueueEnterResponse }>) => {
      if (event.data.type === 'QUEUE_SESSION_UPDATED') applyQueueEntry(event.data.entry, false);
    };
    const onStorage = (event: StorageEvent) => {
      if (event.key !== queueTabStorageKey(id)) return;
      const session = readQueueTabSession(id);
      if (!session) return;
      setQueueUuid(session.uuid);
      isQueueOwnerRef.current = session.ownerClientId === clientId;
    };
    window.addEventListener('storage', onStorage);
    return () => {
      channel.close();
      queueChannelRef.current = null;
      window.removeEventListener('storage', onStorage);
    };
  }, [applyQueueEntry, clientId, id]);

  useEffect(() => {
    if (!id) return;
    getConcertById(id).then(setConcert).catch(() => {});
  }, [id]);

  useEffect(() => {
    if (!id) return;
    (async () => {
      try {
        await checkAvailability(id);
        sendAdmitted(null);
      } catch (err: unknown) {
        const status = (err as { response?: { status?: number } })?.response?.status;
        if (status === 429) {
          try {
            const qRes = await enterQueue({ concertId: id, clientId });
            applyQueueEntry(qRes);
            setStep('WAITING');
          } catch {
            setErrorMessage('대기열에 입장하지 못했습니다. 잠시 후 다시 시도해 주세요.');
            setStep('ERROR');
          }
        } else {
          setErrorMessage('입장 가능 여부를 확인하지 못했습니다. 잠시 후 다시 시도해 주세요.');
          setStep('ERROR');
        }
      }
    })();
  }, [sendAdmitted, applyQueueEntry, clientId, id]);

  const handleQueueUpdate = useCallback(async (status: QueueStatus) => {
    setQueueStatus(status);
    setCountdown(status.estimatedWaitSeconds ?? 0);

    if (status.status === 'READY') {
      const storedSession = readQueueTabSession(id);
      const isOwner = isQueueOwnerRef.current
        || (storedSession?.uuid === status.uuid && storedSession.ownerClientId === clientId);
      if (!isOwner) {
        setStep('ADMISSION_IN_PROGRESS');
        return;
      }
      if (tokenRequestedRef.current) return;
      tokenRequestedRef.current = true;
      try {
        const tokenRes = await getQueueToken(status.uuid, clientId);
        sendAdmitted(tokenRes.token);
      } catch {
        setErrorMessage('입장 토큰을 발급하지 못했습니다. 다시 시도해 주세요.');
        setStep('ERROR');
      }
    } else if (status.status === 'EXPIRED') {
      try {
        const qRes = await enterQueue({ concertId: id, clientId });
        applyQueueEntry(qRes);
      } catch {
        setErrorMessage('만료된 대기열 세션을 다시 시작하지 못했습니다.');
        setStep('ERROR');
      }
    }
  }, [sendAdmitted, applyQueueEntry, clientId, id]);

  useEffect(() => {
    if (step === 'WAITING' && queueStatus?.status === 'READY') void handleQueueUpdate(queueStatus);
  }, [step, queueStatus, handleQueueUpdate]);

  useQueueSSE(step === 'WAITING' ? queueUuid : null, handleQueueUpdate);

  useEffect(() => {
    if (step !== 'WAITING') {
      if (countdownRef.current) clearInterval(countdownRef.current);
      return;
    }
    countdownRef.current = setInterval(() => {
      setCountdown((prev) => Math.max(0, prev - 1));
    }, 1000);
    return () => {
      if (countdownRef.current) clearInterval(countdownRef.current);
    };
  }, [step]);

  const handleTakeOver = async () => {
    if (!queueUuid) return;
    try {
      const entry = await takeOverQueue({ uuid: queueUuid, clientId });
      applyQueueEntry(entry);
      if (entry.status === 'READY') {
        const token = await getQueueToken(entry.uuid, clientId);
        sendAdmitted(token.token);
      } else {
        setStep('WAITING');
      }
    } catch {
      setErrorMessage('예매 권한을 이 창으로 이전하지 못했습니다.');
      setStep('ERROR');
    }
  };

  const handleReplace = async () => {
    if (!queueUuid) return;
    if (!window.confirm('기존 입장 권한을 포기하고 새 대기열로 이동할까요? 기존 순번은 복구할 수 없습니다.')) return;
    try {
      const entry = await replaceQueue({ uuid: queueUuid, concertId: id, clientId });
      applyQueueEntry(entry);
      setStep('WAITING');
    } catch {
      setErrorMessage('새 대기열을 시작하지 못했습니다.');
      setStep('ERROR');
    }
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
              onClick={() => window.location.reload()}
              className="w-full max-w-xs py-3 bg-[#e8003d] text-white font-bold text-sm hover:bg-[#c20033] transition-colors"
            >
              다시 시도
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
              <p className="text-white font-semibold text-lg mb-1">트래픽 확인 중</p>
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
