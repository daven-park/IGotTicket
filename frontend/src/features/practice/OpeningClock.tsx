import { useEffect, useState } from 'react';

function kst(epoch: number) {
  const iso = new Date(epoch + 9 * 3600_000).toISOString();
  return { date: iso.slice(5, 10).replace('-', '.'), time: iso.slice(11, 23) };
}

type Props = {
  offset: number | null;
  failed: boolean;
  active: { now: number; openAt: number; offline: boolean } | null;
};

export default function OpeningClock({ offset, failed, active }: Props) {
  const [local, setLocal] = useState(Date.now);
  const running = active !== null;
  useEffect(() => {
    if (running) return;
    const timer = window.setInterval(() => setLocal(Date.now()), 30);
    return () => window.clearInterval(timer);
  }, [running]);

  const now = kst(active?.now ?? local + (offset ?? 0));
  const target = active && kst(active.openAt);
  const offline = active?.offline ?? failed;
  const source = offline ? '기기 기준' : offset === null ? '동기화 중' : '연습 서버 시각';

  return (
    <div className="w-full [container-type:inline-size]">
      <p className="text-sm font-bold tracking-wide text-cyan-300">{source}　{now.date} KST</p>
      <p role="timer" aria-label={source} className="my-2 font-mono text-[15cqw] leading-none font-bold tracking-[-0.055em] tabular-nums">
        {now.time.slice(0, 8)}<span className="text-[0.56em] text-cyan-300">{now.time.slice(8)}</span>
      </p>
      <p className="font-mono text-sm font-bold text-slate-300">
        {target ? `예매 오픈  ${target.date} ${target.time}` : '시작을 누르면 3초 뒤 예매 오픈'}
      </p>
    </div>
  );
}
