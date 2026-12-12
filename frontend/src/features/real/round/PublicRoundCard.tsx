import { useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { getNextRealRound, joinRealRound } from '../../../api/real';
import { useServerOffset } from '../../../hooks/useServerOffset';
import type { RealPublicRound } from '../../../types/real';
import { formatDuration, formatOpenTime, realNumber } from '../briefing';

const flowNames = { nol: 'NOL', melon: '멜론', yes24: 'YES24' };

export default function PublicRoundCard({ actionClassName }: { actionClassName: string }) {
  const [round, setRound] = useState<RealPublicRound | null>(null);

  useEffect(() => {
    let active = true;
    void getNextRealRound().then((value) => {
      if (active) setRound(value);
    }).catch(() => {});
    return () => { active = false; };
  }, []);

  return round && <RoundBriefing round={round} actionClassName={actionClassName} />;
}

function RoundBriefing({ round, actionClassName }: { round: RealPublicRound; actionClassName: string }) {
  const navigate = useNavigate();
  const { offset, failed } = useServerOffset();
  const [remaining, setRemaining] = useState<number | null>(null);
  const [joining, setJoining] = useState(false);
  const [joinFailed, setJoinFailed] = useState(false);
  const mounted = useRef(false);
  const openAt = Date.parse(round.openAt);
  const waiting = round.status === 'WAITING';
  const { title, venue, flow, seats, competitors } = round.briefing;

  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; };
  }, []);

  useEffect(() => {
    if (!waiting || offset === null) return;

    const tick = () => setRemaining(Math.max(0, openAt - (Date.now() + offset)));
    tick();
    const timer = window.setInterval(tick, 100);
    const boundary = window.setTimeout(tick, Math.max(0, openAt - (Date.now() + offset)));
    return () => {
      window.clearInterval(timer);
      window.clearTimeout(boundary);
    };
  }, [offset, openAt, waiting]);

  async function join() {
    if (joining || offset === null || Date.now() + offset >= openAt) return;
    setJoining(true);
    setJoinFailed(false);
    try {
      const joined = await joinRealRound(round.roundId);
      if (mounted.current) navigate(`/real/${joined.roundId}`);
    } catch {
      if (mounted.current) {
        setJoinFailed(true);
        setJoining(false);
      }
    }
  }

  return (
    <section aria-labelledby="real-public" className="grid gap-4 rounded-xl bg-slate-950 p-4 text-white sm:p-7">
      <h2 id="real-public" className="text-sm font-bold text-slate-300">
        {waiting ? '다음 회차' : '진행 중 회차'}, {formatOpenTime(openAt)} 오픈
      </h2>
      <h3 className="text-xl font-bold">{title}</h3>
      <p className="text-sm text-slate-300">
        {venue}, {flowNames[flow]}, {realNumber.format(seats)}석, 참여 {realNumber.format(competitors)}명
      </p>
      {waiting && (
        <div className="rounded-lg bg-slate-800 p-3">
          <div className="flex items-center justify-between gap-2">
            <span className="text-sm">오픈까지</span>
            <span role="timer" aria-label="오픈까지" className="font-mono text-lg font-bold tabular-nums">
              {remaining === null ? '—' : formatDuration(Math.ceil(remaining / 1000) * 1000)}
            </span>
          </div>
          {failed && <p role="status" className="mt-2 text-sm text-slate-300">서버 시간 확인 실패</p>}
        </div>
      )}
      <p className="text-sm">실제 참여자 {realNumber.format(round.joinedCount)}명, 나머지는 봇</p>
      {joinFailed && <p role="alert" className="text-sm text-rose-300">회차에 참여하지 못했습니다. 다시 시도해 주세요.</p>}
      {round.joined ? (
        <Link className={actionClassName} to={`/real/${round.roundId}`}>공연 정보로 이동</Link>
      ) : waiting && remaining !== 0 && (
        <button type="button" className={actionClassName} disabled={joining || offset === null} onClick={join}>
          {joining ? '참여하는 중' : '참여하고 대기하기'}
        </button>
      )}
    </section>
  );
}
