import { useSyncExternalStore } from 'react';
import { getServerTime } from '../api/time';
import { computeOffset, type ServerTimeSample } from '../utils/serverTime';

type ServerOffset = { offset: number | null; failed: boolean };

const initialSync: ServerOffset = { offset: null, failed: false };
const listeners = new Set<() => void>();
let sync = initialSync;
let inFlight: Promise<void> | null = null;

async function syncTime(isCurrent: () => boolean) {
  const samples: ServerTimeSample[] = [];
  for (let i = 0; i < 5; i++) {
    const t0 = Date.now();
    const serverMs = await getServerTime().catch(() => null);
    const t1 = Date.now();
    if (!isCurrent()) return;
    if (listeners.size === 0) {
      inFlight = null;
      return;
    }
    if (serverMs !== null) samples.push({ t0, t1, serverMs });
  }

  const offset = computeOffset(samples);
  inFlight = null;
  sync = { offset, failed: offset === null };
  listeners.forEach((listener) => listener());
}

function startSync() {
  sync = initialSync;
  const pending: Promise<void> = syncTime(() => inFlight === pending);
  inFlight = pending;
  listeners.forEach((listener) => listener());
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  if (sync.offset === null && inFlight === null) startSync();
  return () => { listeners.delete(listener); };
}

function getSnapshot() {
  return sync;
}

export function __resetServerOffsetForTests() {
  sync = initialSync;
  inFlight = null;
}

export function useServerOffset() {
  return useSyncExternalStore(subscribe, getSnapshot);
}
