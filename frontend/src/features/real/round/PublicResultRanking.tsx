import { useEffect, useState } from 'react';
import { getRealRoom, getRealRoundRanking } from '../../../api/real';
import type { RealRoundRanking } from '../../../types/real';
import { formatOpenTime, realNumber } from '../briefing';
import RoundRankingTable from './RoundRankingTable';

export default function PublicResultRanking({ roundId }: { roundId: number }) {
  const [board, setBoard] = useState<{ openAt: string; ranking: RealRoundRanking } | 'error' | null>(null);

  useEffect(() => {
    let active = true;
    void Promise.all([getRealRoom(roundId), getRealRoundRanking(roundId)]).then(
      ([room, ranking]) => { if (active) setBoard({ openAt: room.openAt, ranking }); },
      () => { if (active) setBoard('error'); },
    );
    return () => { active = false; };
  }, [roundId]);

  if (board === null) return <p role="status" className="px-5 pb-5 text-sm sm:px-8">회차 랭킹을 불러오는 중입니다.</p>;
  if (board === 'error') return <p role="status" className="px-5 pb-5 text-sm sm:px-8">회차 랭킹을 불러오지 못했습니다.</p>;

  const { openAt, ranking } = board;
  return (
    <section aria-labelledby="real-round-ranking" className="space-y-3 bg-black px-5 py-6 text-white sm:px-8">
      <h2 id="real-round-ranking" className="text-lg font-bold">{formatOpenTime(Date.parse(openAt))} 회차 랭킹</h2>
      <p className="text-sm text-slate-300">
        좌석 확보 {realNumber.format(ranking.securedCount)}명 / 실제 참여 {realNumber.format(ranking.realCount)}명
      </p>
      <RoundRankingTable items={ranking.items} me={ranking.me} />
      {ranking.me === null && <p className="text-sm text-slate-300">순위 없음</p>}
    </section>
  );
}
