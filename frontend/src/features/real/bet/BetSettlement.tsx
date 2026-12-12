import { useEffect, useState } from 'react';
import { getMyRealBet } from '../../../api/real';
import type { RealBet } from '../../../types/real';
import { realNumber } from '../briefing';
import { betTargetLabel } from './labels';

export default function BetSettlement({ roomId }: { roomId: number }) {
  const [bet, setBet] = useState<RealBet | 'error'>();
  useEffect(() => {
    let active = true;
    void getMyRealBet(roomId).then(
      (value) => { if (active && value) setBet(value); },
      () => { if (active) setBet('error'); },
    );
    return () => { active = false; };
  }, [roomId]);

  if (!bet) return null;
  const summary = bet === 'error' ? null : {
    PLACED: '정산 대기',
    WON: `지급 +${realNumber.format(Math.floor(bet.stake * bet.multiplier))} P`,
    LOST: `차감 −${realNumber.format(bet.stake)} P`,
  }[bet.status];

  return (
    <section aria-labelledby="real-bet-settlement" className="space-y-2 border-t border-slate-200 px-5 py-4 text-sm sm:px-8">
      <h2 id="real-bet-settlement" className="font-bold">배수 도전 정산</h2>
      {bet === 'error' ? <p role="status">도전 정산을 불러오지 못했습니다.</p> : (
        <>
          <p>{betTargetLabel(bet.target)}, {realNumber.format(bet.stake)} P</p>
          <p className="font-semibold">{summary}</p>
        </>
      )}
    </section>
  );
}
