import type { RealRoundRanking } from '../../../types/real';
import { formatRealSeconds, realNumber } from '../briefing';

export default function RoundRankingTable({ items, me }: Pick<RealRoundRanking, 'items'> & { me?: RealRoundRanking['me'] }) {
  const topFive = items.slice(0, 5);
  const rows = me && !topFive.some((item) => item.rank === me.rank)
    ? [...topFive, { ...me, nickname: '나' }]
    : topFive;

  return (
    <table className="w-full table-fixed text-left text-sm tabular-nums">
      <thead className="border-b border-slate-500 text-slate-200">
        <tr>
          <th scope="col" className="w-10 pb-2">순위</th>
          <th scope="col" className="pb-2">참여자</th>
          <th scope="col" className="w-18 pb-2 text-right">클릭</th>
          <th scope="col" className="w-20 pb-2 text-right">총 소요</th>
        </tr>
      </thead>
      <tbody>
        {rows.map((row) => (
          <tr key={row.rank} className={row.rank === me?.rank
            ? 'border-b border-slate-700 bg-[var(--ticket-ink)] font-bold text-[color:var(--ticket-highlight)] last:border-0'
            : 'border-b border-slate-700 last:border-0'}>
            <td className="py-2">{realNumber.format(row.rank)}</td>
            <td className="py-2 wrap-anywhere">{row.nickname}</td>
            <td className="py-2 text-right wrap-anywhere">{realNumber.format(row.clickMs)} ms</td>
            <td className="py-2 text-right wrap-anywhere">{formatRealSeconds(row.totalMs)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
