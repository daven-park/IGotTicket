import { useEffect } from 'react';

const PRESENCE_INTERVAL_MS = 5 * 60 * 1000;

export function usePetCollection(signedIn: boolean, collect: () => Promise<void>) {
  useEffect(() => {
    if (!signedIn) return;

    let active = true;
    let timer: number | undefined;
    function checkPresence() {
      void collect().catch(() => {
        // A failed background check can be retried at the next scheduled check.
      });
    }
    function startTimer() {
      if (document.visibilityState === 'visible') {
        timer = window.setInterval(checkPresence, PRESENCE_INTERVAL_MS);
      }
    }
    function onVisibilityChange() {
      window.clearInterval(timer);
      if (document.visibilityState === 'visible') {
        checkPresence();
        startTimer();
      }
    }

    // React's initial Strict Mode effect replay cleans up the first callback before it runs.
    queueMicrotask(() => { if (active) checkPresence(); });
    startTimer();
    document.addEventListener('visibilitychange', onVisibilityChange);
    return () => {
      active = false;
      window.clearInterval(timer);
      document.removeEventListener('visibilitychange', onVisibilityChange);
    };
  }, [signedIn, collect]);
}
