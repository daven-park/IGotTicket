import { useEffect, useState } from 'react';
import { getServerTime } from '../api/time';
import { computeOffset, type ServerTimeSample } from '../utils/serverTime';

export function useServerOffset() {
  const [sync, setSync] = useState<{ offset: number | null; failed: boolean }>({ offset: null, failed: false });

  useEffect(() => {
    let active = true;

    async function syncTime() {
      const samples: ServerTimeSample[] = [];
      for (let i = 0; i < 5; i++) {
        const t0 = Date.now();
        const serverMs = await getServerTime().catch(() => null);
        const t1 = Date.now();
        if (!active) return;
        if (serverMs !== null) samples.push({ t0, t1, serverMs });
      }

      const offset = computeOffset(samples);
      setSync({ offset, failed: offset === null });
    }

    void syncTime();
    return () => { active = false; };
  }, []);

  return sync;
}
