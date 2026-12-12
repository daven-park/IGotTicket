import { useEffect, useState } from 'react';
import { getServerTime } from '../api/time';
import { computeOffset, type ServerTimeSample } from '../utils/serverTime';

function formatTime(epochMs: number): string {
  const time = new Date(epochMs);
  const hours = String(time.getHours()).padStart(2, '0');
  const minutes = String(time.getMinutes()).padStart(2, '0');
  const seconds = String(time.getSeconds()).padStart(2, '0');
  const milliseconds = String(time.getMilliseconds()).padStart(3, '0');
  return `${hours}:${minutes}:${seconds}.${milliseconds}`;
}

export default function ServerClock() {
  const [text, setText] = useState('');

  useEffect(() => {
    let active = true;
    let interval: number | undefined;

    async function sync() {
      const samples: ServerTimeSample[] = [];
      for (let i = 0; i < 5; i++) {
        const t0 = Date.now();
        const serverMs = await getServerTime().catch(() => null);
        const t1 = Date.now();
        if (!active) return;
        if (serverMs !== null) samples.push({ t0, serverMs, t1 });
      }

      const offset = computeOffset(samples);
      if (offset === null) {
        setText('서버 시간 확인 실패');
        return;
      }

      const update = () => setText(formatTime(Date.now() + offset));
      update();
      interval = window.setInterval(update, 100);
    }

    void sync();
    return () => {
      active = false;
      window.clearInterval(interval);
    };
  }, []);

  return (
    <span role="timer" aria-label="서버 시간" className="whitespace-nowrap font-mono text-xs text-[#666666] dark:text-[#8e8e93]">
      {text}
    </span>
  );
}
