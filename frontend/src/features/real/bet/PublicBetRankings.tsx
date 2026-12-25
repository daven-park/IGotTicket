import { useEffect, useState, type ReactNode } from 'react';
import { getMonthlyBetRanking } from '../../../api/points';
import type { MonthlyBetRanking } from '../../../types/points';
import { realNumber } from '../briefing';

export default function PublicBetRankings({ children }: { children: ReactNode }) {
  const [monthly, setMonthly] = useState<MonthlyBetRanking | 'error' | null>(null);
  useEffect(() => {
    let active = true;
    void getMonthlyBetRanking().then(
      (value) => { if (active) setMonthly(value); },
      () => { if (active) setMonthly('error'); },
    );
    return () => { active = false; };
  }, []);

  return (
    <div className={monthly && monthly !== 'error' ? 'grid md:grid-cols-2' : undefined}>
      {children}
      {monthly === 'error' && <p role="status" className="px-5 py-4 text-sm sm:px-8">월간 도전 랭킹을 불러오지 못했습니다.</p>}
      {monthly && monthly !== 'error' && <MonthlyBetBoard {...monthly} />}
    </div>
  );
}

function MonthlyBetBoard({ items, me }: MonthlyBetRanking) {
  const topFive = items.slice(0, 5);
  const rows = me && !topFive.some((item) => item.rank === me.rank) ? [...topFive, me] : topFive;

  return (
    <section aria-labelledby="monthly-bet-ranking" className="space-y-3 border-t border-slate-700 bg-black px-5 py-6 text-white sm:px-8 md:border-t-0 md:border-l">
      <h2 id="monthly-bet-ranking" className="text-lg font-bold">이달의 배수 도전</h2>
      <p className="text-sm text-slate-300">매월 1일 초기화 · 성공으로 받은 포인트 합계</p>
      <table className="w-full table-fixed text-left text-sm tabular-nums">
        <thead className="border-b border-slate-500 text-slate-200">
          <tr>
            <th scope="col" className="w-10 pb-2">순위</th>
            <th scope="col" className="pb-2">참여자</th>
            <th scope="col" className="w-12 pb-2 text-right">성공</th>
            <th scope="col" className="w-22 pb-2 text-right">획득</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.rank} className={row.rank === me?.rank
              ? 'border-b border-slate-700 bg-[var(--ticket-ink)] font-bold text-[color:var(--ticket-highlight)] last:border-0'
              : 'border-b border-slate-700 last:border-0'}>
              <td className="py-2">{realNumber.format(row.rank)}</td>
              <td className="py-2 wrap-anywhere">{row.nickname}</td>
              <td className="py-2 text-right">{realNumber.format(row.wins)}</td>
              <td className="py-2 text-right wrap-anywhere">{realNumber.format(row.wonPoints)} P</td>
            </tr>
          ))}
        </tbody>
      </table>
      {me === null && <p className="text-sm text-slate-300">순위 없음</p>}
    </section>
  );
}
