import { useSyncExternalStore } from 'react';
import { getServerTime } from '../api/time';
import { computeOffset, type ServerTimeSample } from '../utils/serverTime';

type ServerOffset = { offset: number | null; failed: boolean };

const RESYNC_INTERVAL_MS = 10 * 60 * 1000;
const initialSync: ServerOffset = { offset: null, failed: false };
const listeners = new Set<() => void>();
let sync = initialSync;
let inFlight: Promise<void> | null = null;
let refreshTimer: number | undefined;

async function syncTime(isCurrent: () => boolean) {
  const samples: ServerTimeSample[] = [];
  for (let i = 0; i < 5; i++) {
    const t0 = Date.now();
    const serverMs = await getServerTime().catch(() => null);
    const t1 = Date.now();
    if (!isCurrent()) return;
    if (serverMs !== null) samples.push({ t0, t1, serverMs });
  }

  const offset = computeOffset(samples);
  inFlight = null;
  if (offset === null && sync.offset !== null) return;
  sync = { offset, failed: offset === null };
  listeners.forEach((listener) => listener());
}

function startSync() {
  if (inFlight) return;
  const pending: Promise<void> = syncTime(() => inFlight === pending);
  inFlight = pending;
}

function refreshWhenVisible() {
  if (document.visibilityState === 'visible') startSync();
}

function scheduleRefresh() {
  window.clearInterval(refreshTimer);
  refreshTimer = document.visibilityState === 'visible'
    ? window.setInterval(refreshWhenVisible, RESYNC_INTERVAL_MS)
    : undefined;
}

function handleVisibilityChange() {
  scheduleRefresh();
  refreshWhenVisible();
}

function subscribe(listener: () => void) {
  listeners.add(listener);
  if (listeners.size === 1) {
    document.addEventListener('visibilitychange', handleVisibilityChange);
    scheduleRefresh();
  }
  if (sync.offset === null) startSync();

  return () => {
    listeners.delete(listener);
    if (listeners.size !== 0) return;
    document.removeEventListener('visibilitychange', handleVisibilityChange);
    window.clearInterval(refreshTimer);
    refreshTimer = undefined;
    inFlight = null;
  };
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
