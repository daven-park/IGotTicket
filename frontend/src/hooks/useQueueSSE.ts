import { useEffect, useState } from 'react';
import { QueueStatus } from '../types/queue';
import { getQueueStatus } from '../api/queue';
import { useAuthStore } from '../store/authStore';

// Empty means same-origin (/api), which is the GKE Ingress deployment default.
const BASE_URL = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8080';

type QueueTransport = 'sse' | 'polling';

export function useQueueSSE(
  uuid: string | null,
  onUpdate: (status: QueueStatus) => void
) {
  const [connection, setConnection] = useState<{ uuid: string; transport: QueueTransport }>();

  useEffect(() => {
    setConnection(undefined);
    if (!uuid) return;

    const accessToken = useAuthStore.getState().accessToken;
    let source: EventSource | undefined;
    let pollTimer: ReturnType<typeof setInterval> | undefined;
    let stopped = false;
    let pollInFlight = false;

    const stop = () => {
      stopped = true;
      source?.close();
      clearInterval(pollTimer);
    };

    const publish = (status: QueueStatus) => {
      if (status.status === 'READY' || status.status === 'EXPIRED') stop();
      onUpdate(status);
    };

    const startPolling = () => {
      if (stopped || pollTimer !== undefined) return;
      source?.close();
      source = undefined;
      setConnection({ uuid, transport: 'polling' });
      pollTimer = setInterval(async () => {
        if (pollInFlight) return;
        pollInFlight = true;
        try {
          const status = await getQueueStatus(uuid);
          if (!stopped) publish(status);
        } catch {
          // keep polling
        } finally {
          pollInFlight = false;
        }
      }, 3000);
    };

    // Try SSE first
    try {
      const url = `${BASE_URL}/api/queue/status/${uuid}${
        accessToken ? `?token=${encodeURIComponent(accessToken)}` : ''
      }`;
      const es = new EventSource(url);
      source = es;

      es.onmessage = (event) => {
        if (stopped || source !== es) return;
        try {
          const data: QueueStatus = JSON.parse(event.data as string);
          if (!data || data.uuid !== uuid || !['WAITING', 'READY', 'EXPIRED'].includes(data.status)) return;
          setConnection({ uuid, transport: 'sse' });
          publish(data);
        } catch {
          // ignore parse error
        }
      };

      es.onerror = startPolling;
    } catch {
      startPolling();
    }

    return stop;
  }, [uuid, onUpdate]);

  return connection?.uuid === uuid ? connection.transport : undefined;
}
