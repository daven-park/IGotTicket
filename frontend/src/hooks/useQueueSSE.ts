import { useEffect, useRef } from 'react';
import { QueueStatus } from '../types/queue';
import { getQueueStatus } from '../api/queue';
import { useAuthStore } from '../store/authStore';

// Empty means same-origin (/api), which is the GKE Ingress deployment default.
const BASE_URL = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8080';

export function useQueueSSE(
  uuid: string | null,
  onUpdate: (status: QueueStatus) => void
) {
  const pollingRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const eventSourceRef = useRef<EventSource | null>(null);

  useEffect(() => {
    if (!uuid) return;

    const accessToken = useAuthStore.getState().accessToken;

    const startPolling = () => {
      if (pollingRef.current) return;
      pollingRef.current = setInterval(async () => {
        try {
          const status = await getQueueStatus(uuid);
          onUpdate(status);
          if (status.status === 'READY' || status.status === 'EXPIRED') {
            if (pollingRef.current) clearInterval(pollingRef.current);
          }
        } catch {
          // keep polling
        }
      }, 3000);
    };

    // Try SSE first
    try {
      const url = `${BASE_URL}/api/queue/status/${uuid}${
        accessToken ? `?token=${encodeURIComponent(accessToken)}` : ''
      }`;
      const es = new EventSource(url);
      eventSourceRef.current = es;

      es.onmessage = (event) => {
        try {
          const data: QueueStatus = JSON.parse(event.data as string);
          onUpdate(data);
          if (data.status === 'READY' || data.status === 'EXPIRED') {
            es.close();
          }
        } catch {
          // ignore parse error
        }
      };

      es.onerror = () => {
        es.close();
        eventSourceRef.current = null;
        // Fallback to polling
        startPolling();
      };
    } catch {
      startPolling();
    }

    return () => {
      eventSourceRef.current?.close();
      eventSourceRef.current = null;
      if (pollingRef.current) {
        clearInterval(pollingRef.current);
        pollingRef.current = null;
      }
    };
  }, [uuid, onUpdate]);
}
