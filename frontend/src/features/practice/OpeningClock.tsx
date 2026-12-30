import { useEffect, useState } from 'react';

function kst(epoch: number) {
  const iso = new Date(epoch + 9 * 3600_000).toISOString();
  return { date: iso.slice(5, 10).replace('-', '.'), time: iso.slice(11, 19) };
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
    <div className="store-clock">
      <p>{source}　{now.date} KST</p>
      <p role="timer" aria-label={source}>{now.time}</p>
      <p>{target ? `티켓오픈  ${target.date} ${target.time}` : '시작 3초 뒤 예매 오픈'}</p>
    </div>
  );
}
