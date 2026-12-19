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
    <div className="flex max-[360px]:flex-col max-[360px]:gap-0 items-baseline gap-1.5 whitespace-nowrap bg-[#f5f5f7] px-2 py-1.5 dark:bg-[#141416] md:gap-2 md:px-3">
      <span aria-hidden="true" className="text-[11px] text-[#555555] dark:text-[#8e8e93] md:text-xs">
        서버 시간
      </span>
      <span role="timer" aria-label="서버 시간" className="min-w-[12ch] font-mono text-xs font-bold tabular-nums text-[#0a0a0a] dark:text-[#f5f5f7] md:text-[15px]">
        {failed ? '서버 시간 확인 실패' : text}
      </span>
    </div>
  );
}
