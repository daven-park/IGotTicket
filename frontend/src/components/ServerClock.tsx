import { useEffect, useState } from 'react';
import { useServerOffset } from '../hooks/useServerOffset';

const clockFormat = new Intl.DateTimeFormat('en-GB', {
  timeZone: 'Asia/Seoul',
  hourCycle: 'h23',
  hour: '2-digit',
  minute: '2-digit',
  second: '2-digit',
});

export default function ServerClock() {
  const { offset, failed } = useServerOffset();
  const [text, setText] = useState('');

  useEffect(() => {
    if (offset === null) return;

    const update = () => {
      const time = new Date(Date.now() + offset);
      const milliseconds = String(time.getUTCMilliseconds()).padStart(3, '0');
      setText(`${clockFormat.format(time)}.${milliseconds}`);
    };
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
