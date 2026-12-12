import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { getRanking, type RankingEntry } from '../api/practice';
import { getLastRealRoundRanking } from '../api/real';
import RoundRankingTable from '../features/real/round/RoundRankingTable';
import type { RealRoundRanking } from '../types/real';
import { formatTime } from '../features/practice/PracticePanels';
import { useAuthStore } from '../store/authStore';

const stages = [
  { number: '01', name: '빠른 클릭', to: '/practice/quick-click', comingSoon: false, accent: 'text-[#ff2e2e] border-[#ff2e2e]' },
  { number: '02', name: '좌석 게임 연습', to: '/practice', comingSoon: false, accent: 'text-[#35e1ff] border-[#35e1ff]' },
  { number: '03', name: '챌린지', to: '/practice', comingSoon: false, accent: 'text-[#ffd23f] border-[#ffd23f]' },
  { number: '04', name: '실전 모의 티켓팅', to: '/real', comingSoon: false, accent: 'text-[#5dff5d] border-[#5dff5d]' },
];

const boards = [
  { id: 'challenge', title: '챌린지', load: () => getRanking('challenge', 'basic') },
  { id: 'practice', title: '좌석 게임 연습 (KSPO DOME)', load: () => getRanking('practice', 'basic', 'kspo-dome') },
];

const pixelFont = "font-['Press_Start_2P',monospace]";
const panel = 'border-[3px] border-solid shadow-[4px_4px_0_#000] bg-[#151521]';
const stageFocus = 'hover:bg-[#222234] focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-white';
const statusBadge = 'w-fit border border-current px-2 py-0.5 text-xs';
const headingStyle = `${pixelFont} mb-4 text-sm leading-loose sm:text-lg`;

function RankingBoard({ board }: { board: (typeof boards)[number] }) {
  const [entries, setEntries] = useState<RankingEntry[] | 'error' | null>(null);

  useEffect(() => {
    let active = true;

    async function loadRecords() {
      let records: RankingEntry[] | 'error';
      try {
        const result = await board.load();
        records = result.items.slice(0, 5);
      } catch {
        records = 'error';
      }
      if (active) setEntries(records);
    }

    void loadRecords();
    return () => { active = false; };
  }, [board]);

  const headingId = `practice-home-ranking-${board.id}`;

  return (
    <section aria-labelledby={headingId} className={`${panel} min-w-0 border-[#ffd23f] p-3 sm:p-4`}>
      <h3 id={headingId} className="mb-3 font-bold text-[#ffd23f]">{board.title}</h3>
      {entries === null ? <p role="status">랭킹을 불러오는 중</p> : entries === 'error' ? (
        <p role="status">랭킹을 불러오지 못했습니다</p>
      ) : entries.length === 0 ? (
        <p>등록된 기록이 없습니다.</p>
      ) : (
        <table aria-labelledby={headingId} className="w-full table-fixed text-left text-sm tabular-nums">
          <thead className="border-b border-[#777789] text-[#e0e0ec]">
            <tr>
              <th scope="col" className="w-10 pb-2">순위</th>
              <th scope="col" className="pb-2">닉네임</th>
              <th scope="col" className="w-17 pb-2 text-right">라운드</th>
              <th scope="col" className="w-19 pb-2 text-right">시간</th>
            </tr>
          </thead>
          <tbody>
            {entries.map((entry) => (
              <tr key={entry.rank} className="border-b border-[#353548] last:border-0">
                <td className="py-2">{entry.rank}</td>
                <td className="py-2 wrap-anywhere">{entry.nickname}</td>
                <td className="py-2 text-right wrap-anywhere">{entry.reachedRound}라운드</td>
                <td className="py-2 text-right wrap-anywhere">{formatTime(entry.totalMs)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}

function LastRoundBoard() {
  const [ranking, setRanking] = useState<RealRoundRanking | null>(null);

  useEffect(() => {
    let active = true;
    void getLastRealRoundRanking().then((value) => {
      if (active) setRanking(value);
    }).catch(() => {});
    return () => { active = false; };
  }, []);

  if (!ranking) return null;

  return (
    <section aria-labelledby="practice-home-ranking-real" className={`${panel} min-w-0 border-[#ffd23f] p-3 sm:p-4`}>
      <h3 id="practice-home-ranking-real" className="mb-3 font-bold text-[#ffd23f]">REAL ROUND</h3>
      {ranking.items.length === 0 ? <p>등록된 기록이 없습니다.</p> : <RoundRankingTable items={ranking.items} />}
    </section>
  );
}

export default function PracticeHome() {
  const user = useAuthStore((state) => state.user);

  return (
    <div className="min-h-[calc(100dvh-4rem)] bg-[#0b0b12] px-4 py-8 text-white sm:px-6 sm:py-12">
      <link
        rel="stylesheet"
        href="https://fonts.googleapis.com/css2?family=Press+Start+2P&display=swap"
        precedence="default"
      />
      <div className="mx-auto grid max-w-6xl gap-10">
        <h1 className={`${pixelFont} text-2xl leading-relaxed font-bold sm:text-3xl`}>티켓팅 연습</h1>
        <section aria-labelledby="practice-home-stages">
          <h2 id="practice-home-stages" className={headingStyle}>STAGE SELECT</h2>
          <ul className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {stages.map((stage) => {
              const card = `${panel} ${stage.accent} flex h-full w-full min-w-0 flex-col items-start gap-2 p-4 text-left`;
              const label = (
                <>
                  <span className={`${pixelFont} text-base leading-relaxed`}>{stage.number}</span>
                  <span className="text-lg leading-snug font-bold text-white">{stage.name}</span>
                </>
              );

              return (
                <li key={stage.number} className="min-w-0">
                  {stage.to === '/real' && !user ? (
                    <Link to="/login" state={{ from: { pathname: stage.to } }} className={`${card} ${stageFocus}`}>
                      {label}
                      <span className={statusBadge}>로그인 필요</span>
                    </Link>
                  ) : stage.comingSoon ? (
                    <button type="button" disabled className={`${card} cursor-not-allowed`}>
                      {label}
                      <span className={statusBadge}>준비 중</span>
                    </button>
                  ) : (
                    <Link to={stage.to} className={`${card} ${stageFocus}`}>{label}</Link>
                  )}
                </li>
              );
            })}
          </ul>
        </section>

        <section aria-labelledby="practice-home-scores">
          <h2 id="practice-home-scores" className={headingStyle}>HIGH SCORES</h2>
          <div className="grid gap-4 md:grid-cols-2">
            {boards.map((board) => <RankingBoard key={board.id} board={board} />)}
            {user && <LastRoundBoard key={user.id} />}
          </div>
        </section>
      </div>
    </div>
  );
}
