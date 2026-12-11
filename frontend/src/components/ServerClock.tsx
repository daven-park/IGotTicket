import { useEffect, useState } from 'react';
import { useServerOffset } from '../hooks/useServerOffset';

function formatTime(epochMs: number): string {
  const time = new Date(epochMs);
  const hours = String(time.getHours()).padStart(2, '0');
  const minutes = String(time.getMinutes()).padStart(2, '0');
  const seconds = String(time.getSeconds()).padStart(2, '0');
  const milliseconds = String(time.getMilliseconds()).padStart(3, '0');
  return `${hours}:${minutes}:${seconds}.${milliseconds}`;
}

export default function ServerClock() {
  const { offset, failed } = useServerOffset();
  const [text, setText] = useState('');

  useEffect(() => {
    if (offset === null) return;

    const update = () => setText(formatTime(Date.now() + offset));
    update();
    const interval = window.setInterval(update, 100);
    return () => window.clearInterval(interval);
  }, [offset]);

  return (
    <span role="timer" aria-label="서버 시간" className="whitespace-nowrap font-mono text-xs text-[#666666] dark:text-[#8e8e93]">
      {failed ? '서버 시간 확인 실패' : text}
    </span>
  );
}
