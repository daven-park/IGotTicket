import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { getMyPoints } from '../api/points';
import { getMyRecords, getRanking, type MyRecords, type PracticeScope, type RankingResponse } from '../api/practice';
import { getLastRealRoundRanking } from '../api/real';
import { formatSeconds, N as quickClickParticipants } from '../features/practice/clickRank';
import { CHALLENGE_VENUE_ROUNDS, SITE_PRESETS, VENUES } from '../features/practice/engine';
import { formatTime } from '../features/practice/PracticePanels';
import { rankingRows } from '../features/practice/PracticeBackendPanels';
import { bestForUpload, scopeKey } from '../features/practice/practiceContinuation';
import { readQuickClickRecords } from '../features/practice/quickClickRecords';
import RoundRankingTable from '../features/real/round/RoundRankingTable';
import { useAuthStore } from '../store/authStore';
import type { PointsSummary, PointsToday } from '../types/points';
import type { RealRoundRanking } from '../types/real';

const practiceScope = { mode: 'practice', siteId: 'basic', venueId: 'kspo-dome' } satisfies PracticeScope;
const challengeScope = { mode: 'challenge', siteId: practiceScope.siteId, venueId: null } satisfies PracticeScope;
const flowName = SITE_PRESETS.find(({ id }) => id === practiceScope.siteId)?.name;
const venueName = VENUES.find(({ id }) => id === practiceScope.venueId)?.name;

const pixelFont = "font-['Press_Start_2P',monospace]";
const container = 'mx-auto max-w-[1216px]';
const muted = 'text-[#c7c7e0]';
const boardPanel = 'min-w-0 border-[3px] border-white bg-[#0b0b12] p-3 shadow-[5px_5px_0_#3a3a52] sm:p-[18px]';
const boardRule = 'mt-3 text-xs text-[#a5a5be]';
const rankColors = ['text-[#ffd23f]', 'text-[#e8e8f0]', 'text-[#d9a066]'];
const roundRule = '도달 라운드가 높은 순, 같으면 누적 시간이 짧은 순';

const boards = [
  {
    scope: challengeScope, title: 'CHALLENGE', accessibleTitle: '챌린지',
    label: flowName, accent: 'text-[#5dff5d]', rule: roundRule,
  },
  {
    scope: practiceScope, title: 'PRACTICE', accessibleTitle: `좌석 게임 연습 (${venueName})`,
    label: `${flowName}, ${venueName}`, accent: 'text-[#35e1ff]',
    rule: `공연장과 흐름별로 따로 집계합니다. ${roundRule}`,
  },
];

const stages = [
  {
    number: '01', title: 'QUICK CLICK', name: '빠른 클릭', to: '/practice/quick-click',
    description: `오픈부터 예매 버튼 클릭까지 걸린 시간을 ms로 재고, 가상 참여자 ${quickClickParticipants.toLocaleString('ko-KR')}명 기준 순위를 계산합니다.`,
    accent: 'text-[#ffd23f]', cta: 'bg-[#ffd23f] text-[#0b0b12]',
    icon: 'bg-[#ffd23f] [clip-path:polygon(48%_0,77%_0,54%_39%,79%_39%,16%_100%,39%_53%,15%_53%)]',
  },
  {
    number: '02', title: 'SEAT GAME, PRACTICE', name: '좌석 게임 연습 모드', to: '/practice?mode=practice',
    description: '공연장 하나를 고정하고 회차, 보안문자, 포스터 퍼즐, 구역, 좌석 단계를 제한 시간 안에 반복합니다.',
    accent: 'text-[#35e1ff]', cta: 'bg-[#35e1ff] text-[#0b0b12]', scope: practiceScope,
    icon: 'grid grid-cols-3 gap-1.5 border-b-4 border-[#35e1ff] py-1.5',
  },
  {
    number: '03', title: 'SEAT GAME, CHALLENGE', name: '좌석 게임 챌린지 모드', to: '/practice?mode=challenge',
    description: `${CHALLENGE_VENUE_ROUNDS}라운드마다 더 큰 공연장으로 바뀝니다. 로그인하면 도달 라운드만큼 포인트를 받습니다.`,
    accent: 'text-[#5dff5d]', cta: 'bg-[#5dff5d] text-[#0b0b12]', scope: challengeScope,
    icon: 'bg-[#ffd23f] [clip-path:polygon(8%_10%,92%_10%,92%_37%,82%_37%,82%_51%,65%_51%,65%_60%,57%_60%,57%_78%,70%_78%,70%_86%,82%_86%,82%_95%,18%_95%,18%_86%,30%_86%,30%_78%,43%_78%,43%_60%,35%_60%,35%_51%,18%_51%,18%_37%,8%_37%)]',
  },
  {
    number: '04', title: 'REAL TICKETING, LOGIN', name: '실전 모의 티켓팅', to: '/real',
    description: '가상 공연의 브리핑, 오픈 전 대기, 대기열, 좌석 선택, 예매를 실제 예매 사이트 흐름대로 진행합니다.',
    accent: 'text-[#ff6b6b]', cta: 'bg-[#ff2e2e] text-[#0b0b12]',
    icon: 'bg-[#ff2e2e] [clip-path:polygon(0_25%,100%_25%,100%_41%,92%_41%,92%_59%,100%_59%,100%_75%,0_75%,0_59%,8%_59%,8%_41%,0_41%)]',
  },
];

function RankingBoard({ board, authenticated }: { board: (typeof boards)[number]; authenticated: boolean }) {
  const accessToken = useAuthStore((state) => state.accessToken);
  const [ranking, setRanking] = useState<RankingResponse | 'error' | null>(null);

  useEffect(() => {
    let active = true;
    const { mode, siteId, venueId } = board.scope;
    void getRanking(mode, siteId, venueId ?? undefined, 'WEEK_KST').then((result) => {
      if (active) setRanking(result);
    }).catch(() => {
      if (active) setRanking('error');
    });
    return () => { active = false; };
  }, [board, accessToken]);

  const data = ranking === 'error' ? null : ranking;
  const me = authenticated ? data?.me : null;
  const entries = rankingRows(data?.items.slice(0, 5) ?? [], me);
  const headingId = `practice-home-ranking-${board.scope.mode}`;

  return (
    <section aria-labelledby={headingId} className={boardPanel}>
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2 border-b-[3px] border-dashed border-[#3a3a52] pb-3">
        <h3 id={headingId} aria-label={board.accessibleTitle} className={`${pixelFont} ${board.accent} text-xs leading-loose`}>{board.title}</h3>
        <p className={`${muted} text-xs`}>{board.label}</p>
      </div>
      {ranking === null ? <p role="status">랭킹을 불러오는 중</p> : ranking === 'error' ? (
        <p role="status">랭킹을 불러오지 못했습니다</p>
      ) : entries.length === 0 ? (
        <p>등록된 기록이 없습니다.</p>
      ) : (
        <table aria-labelledby={headingId} className="w-full table-fixed text-left text-sm tabular-nums">
          <thead className={`${muted} border-b border-[#3a3a52] text-xs`}>
            <tr>
              <th scope="col" className="w-10 pb-2">순위</th>
              <th scope="col" className="pb-2">닉네임</th>
              <th scope="col" className="w-14 pb-2 text-right">라운드</th>
              <th scope="col" className="w-17 pb-2 text-right">시간</th>
            </tr>
          </thead>
          <tbody>
            {entries.map((entry) => {
              const personal = entry.rank === me?.rank;
              return (
                <tr key={entry.rank} className={`border-b border-[#353548] last:border-0 ${personal ? 'bg-[#9e0000] font-bold' : ''}`}>
                  <td className={`${pixelFont} ${rankColors[entry.rank - 1] ?? muted} py-2 text-[11px]`}>{entry.rank}</td>
                  <td className="py-2 wrap-anywhere">{entry.nickname}{personal && <> <span>(나)</span></>}</td>
                  <td className="py-2 text-right wrap-anywhere">{entry.reachedRound}라운드</td>
                  <td className={`${muted} py-2 text-right wrap-anywhere`}>{formatTime(entry.totalMs)}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
      <p className={boardRule}>{board.rule}</p>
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
    <section aria-labelledby="practice-home-ranking-real" className={boardPanel}>
      <div className="mb-3 flex flex-wrap items-baseline justify-between gap-2 border-b-[3px] border-dashed border-[#3a3a52] pb-3">
        <h3 id="practice-home-ranking-real" className={`${pixelFont} text-xs leading-loose text-[#ff6b6b]`}>REAL ROUND</h3>
        <p className={`${muted} text-xs`}>직전 공용 회차</p>
      </div>
      {ranking.items.length === 0 ? <p>등록된 기록이 없습니다.</p> : <RoundRankingTable items={ranking.items} />}
      <p className={boardRule}>좌석 확보자 중 총 소요 시간이 짧은 순, 같으면 클릭이 빠른 순입니다.</p>
    </section>
  );
}

function QuestProgress({ label, used, cap, unit, color }: {
  label: string;
  used: number;
  cap: number;
  unit?: string;
  color: string;
}) {
  const filled = Math.round(used / Math.max(cap, 1) * 10);
  return (
    <div className="grid gap-1.5">
      <div className="flex flex-wrap items-baseline justify-between gap-2 text-sm">
        <span>{label}</span>
        <span className={`${pixelFont} text-[11px] leading-loose`}>{used}/{cap}{unit}</span>
      </div>
      <div aria-hidden="true" className="grid grid-cols-10 gap-[3px]">
        {Array.from({ length: 10 }, (_, index) => (
          <span key={index} className={`h-3 ${index < filled ? color : 'bg-[#2a2a3a]'}`} />
        ))}
      </div>
    </div>
  );
}

function DailyQuest({ today, signedIn }: { today: PointsToday | null | undefined; signedIn: boolean }) {
  return (
    <section aria-labelledby="practice-home-quest" className="grid gap-4 border-[3px] border-[#3a3a52] bg-[#15151f] p-4 sm:p-6">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="practice-home-quest" className={`${pixelFont} text-[13px] leading-loose text-[#ffd23f]`}>DAILY QUEST</h2>
        <p className={`${muted} text-[13px]`}>KST 자정에 초기화, 오늘 받을 수 있는 포인트</p>
      </div>
      {today ? (
        <>
          <QuestProgress label="챌린지 포인트" used={today.challengeGranted} cap={today.challengeCap} unit="P" color="bg-[#5dff5d]" />
          <QuestProgress label="실전 개인 모드 보상" used={today.personalPaidRounds} cap={today.personalCap} color="bg-[#35e1ff]" />
        </>
      ) : (
        <p className={`${muted} text-sm`} role="status">
          {!signedIn ? '로그인하면 오늘의 보상 진행 상황을 볼 수 있습니다.'
            : today === null ? '오늘의 보상 진행 상황을 불러오지 못했습니다.'
              : '오늘의 보상 진행 상황을 불러오는 중입니다.'}
        </p>
      )}
    </section>
  );
}

function StageSelect({ ownerId, signedRecords }: { ownerId: number | null; signedRecords: MyRecords | null | undefined }) {
  const quickBest = readQuickClickRecords(ownerId).best;

  return (
    <section aria-labelledby="practice-home-stages">
      <div className="mb-5 flex flex-wrap items-baseline justify-between gap-3">
        <h2 id="practice-home-stages" className={`${pixelFont} text-base leading-loose [text-shadow:3px_3px_0_#9e0000] sm:text-xl`}>STAGE SELECT</h2>
        <p className={`${muted} text-sm`}>01~03은 로그인 없이, 04는 로그인 후</p>
      </div>
      <Link to="/practice/captcha" className="mb-5 flex min-h-16 flex-wrap items-center justify-between gap-3 border-2 border-[#c5a5ff] bg-[#201932] p-4 hover:bg-[#302545]">
        <span className="flex flex-wrap items-center gap-x-4 gap-y-1">
          <span aria-hidden="true" className={`${pixelFont} -rotate-3 text-sm text-[#c5a5ff]`}>ABC</span>
          <strong className="text-lg">보안문자 연습</strong>
          <span className="text-sm text-[#ded1f4]">로그인 없이 영문 6자 입력을 연습하세요.</span>
        </span>
        <span aria-hidden="true" className="text-xl text-[#c5a5ff]">→</span>
      </Link>
      <ul className="grid gap-5">
        {stages.map((stage) => {
          const real = stage.to === '/real';
          const needsLogin = real && ownerId === null;
          const titleId = `practice-home-stage-${stage.number}`;
          const localBest = stage.scope && ownerId === null ? bestForUpload(stage.scope) : undefined;
          const seatBest = stage.scope && (localBest ?? signedRecords?.[scopeKey(stage.scope)]);
          const best = seatBest ? `R${seatBest.round}` : quickBest && !stage.scope ? formatSeconds(quickBest.ms) : null;
          const recordStatus = stage.scope && ownerId !== null
            ? signedRecords === undefined ? '불러오는 중' : signedRecords === null ? '조회 실패' : '기록 없음'
            : '기록 없음';
          const surface = real ? 'border-[#ff2e2e] bg-[#1d1018] shadow-[6px_6px_0_#9e0000] hover:bg-[#311623]'
            : 'border-white bg-[#15151f] shadow-[6px_6px_0_#000] hover:bg-[#222234]';

          return (
            <li key={stage.number} className="min-w-0">
              <Link
                to={needsLogin ? '/login' : stage.to}
                state={needsLogin ? { from: { pathname: stage.to } } : undefined}
                aria-labelledby={titleId}
                aria-describedby={`${titleId}-description`}
                className={`${surface} grid min-h-11 grid-cols-[auto_1fr_auto] items-center gap-x-3 gap-y-4 border-[3px] p-3 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-white sm:p-5 lg:grid-cols-[auto_auto_minmax(0,1fr)_auto_auto] lg:gap-x-7 lg:px-6`}
              >
                <span aria-hidden="true" className={`${pixelFont} ${stage.accent} text-sm opacity-75 sm:text-[22px]`}>{stage.number}</span>
                <span aria-hidden="true" className={`${stage.icon} col-start-3 row-start-1 size-9 justify-self-end sm:size-12 lg:col-start-2`}>
                  {stage.scope?.mode === 'practice' && Array.from({ length: 6 }, (_, index) => (
                    <span key={index} className={index === 4 ? 'bg-[#5dff5d]' : 'bg-[#35e1ff]'} />
                  ))}
                </span>
                <div className="col-span-3 grid min-w-0 gap-1.5 lg:col-span-1">
                  <span className={`${pixelFont} ${stage.accent} text-[11px] leading-loose`}>{stage.title}</span>
                  <h3 id={titleId} className="text-xl leading-snug font-bold">
                    <span className="sr-only">{stage.number} </span>{stage.name}
                    {needsLogin && <span className={`${muted} ml-2 inline-block text-xs font-normal`}>로그인 필요</span>}
                  </h3>
                  <p id={`${titleId}-description`} className={`${muted} text-sm leading-relaxed`}>{stage.description}</p>
                </div>
                {!real && (
                  <div className="col-span-2 grid gap-1 lg:col-span-1 lg:text-right">
                    <span className={`${pixelFont} ${muted} text-[10px] leading-loose`}>BEST</span>
                    <span className={best ? `${pixelFont} text-sm leading-loose` : `${muted} text-sm`}>{best ?? recordStatus}</span>
                    {stage.scope && <span className={`${muted} text-xs`}>{stage.scope.mode === 'practice' ? boards[1].label : boards[0].label}</span>}
                  </div>
                )}
                <span aria-hidden="true" className={`${pixelFont} ${stage.cta} col-start-3 inline-flex min-h-11 items-center justify-center border-[3px] border-white px-3 text-xs lg:col-start-5`}>
                  {real ? 'ENTER' : 'PLAY'}
                </span>
              </Link>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

export default function PracticeHome() {
  const user = useAuthStore((state) => state.user);
  const ownerId = user?.id ?? null;
  const rankingOwnerId = useAuthStore((state) => state.accessToken ? state.user?.id ?? null : null);
  const [points, setPoints] = useState<{ ownerId: number; data: PointsSummary | null }>();
  const [records, setRecords] = useState<{ ownerId: number; data: MyRecords | null }>();

  useEffect(() => {
    if (ownerId === null) return;
    let active = true;
    void getMyPoints().then((data) => {
      if (active) setPoints({ ownerId, data });
    }).catch(() => {
      if (active) setPoints({ ownerId, data: null });
    });
    void getMyRecords().then((data) => {
      if (active) setRecords({ ownerId, data });
    }).catch(() => {
      if (active) setRecords({ ownerId, data: null });
    });
    return () => { active = false; };
  }, [ownerId]);

  const pointsData = points?.ownerId === ownerId ? points.data : undefined;
  const signedRecords = records?.ownerId === ownerId ? records.data : undefined;

  return (
    <div className="min-h-[calc(100dvh-4rem)] bg-[#0b0b12] text-white">
      <h1 className="sr-only">티켓팅 연습</h1>
      {user && (
        <section aria-label="플레이어 요약" className="border-b-[3px] border-[#3a3a52] bg-[#15151f] px-4 py-3 sm:px-8">
          <dl className={`${container} flex flex-wrap items-center gap-x-7 gap-y-3`}>
            <div className="flex min-w-0 flex-wrap items-baseline gap-x-3 gap-y-1">
              <dt className={`${pixelFont} text-[11px] text-[#35e1ff]`}>PLAYER</dt>
              <dd className="min-w-0 text-[15px] font-bold wrap-anywhere">{user.name}</dd>
            </div>
            <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
              <dt className={`${pixelFont} text-[11px] text-[#ffd23f]`}>POINT</dt>
              <dd className={`${pixelFont} text-[13px]`}>{pointsData ? `${pointsData.balance.toLocaleString('ko-KR')}P` : '—'}</dd>
            </div>
            {pointsData?.today.gameGranted !== undefined && (
              <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
                <dt className={`${pixelFont} text-[11px] text-[#5dff5d]`}>TODAY 게임 지급</dt>
                <dd className={`${pixelFont} text-[13px]`}>+{pointsData.today.gameGranted.toLocaleString('ko-KR')}P</dd>
              </div>
            )}
          </dl>
        </section>
      )}
      <section aria-labelledby="practice-home-scores" className="border-b-[3px] border-[#3a3a52] bg-black px-4 py-8 sm:px-8 sm:pt-11 sm:pb-12">
        <div className={`${container} grid gap-6`}>
          <div className="flex flex-wrap items-end justify-between gap-3">
            <div className="grid gap-2.5">
              <h2 id="practice-home-scores" className={`${pixelFont} text-xl leading-relaxed text-[#ffd23f] [text-shadow:4px_4px_0_#9e0000] sm:text-[26px]`}>HIGH SCORES</h2>
              <p className={`${muted} text-[15px]`}>모드별 랭킹입니다. 각 모드의 상위 5개 기록을 표시합니다.</p>
            </div>
            <p className={`${muted} text-sm`}>좌석 게임 <strong>THIS WEEK</strong></p>
          </div>
          <div className="grid gap-5 md:grid-cols-[repeat(auto-fit,minmax(min(300px,100%),1fr))]">
            {boards.map((board) => <RankingBoard key={`${board.scope.mode}:${rankingOwnerId}`} board={board} authenticated={rankingOwnerId !== null} />)}
            {user && <LastRoundBoard key={user.id} />}
          </div>
          <p className="text-[13px] text-[#a5a5be]">빠른 클릭은 기기에서 재는 기록이라 공개 랭킹 없이 내 기록만 남깁니다.</p>
        </div>
      </section>
      <div className="px-4 pt-8 pb-12 sm:px-8 sm:pt-12 sm:pb-[72px]">
        <div className={`${container} grid gap-8 sm:gap-14`}>
          <StageSelect ownerId={ownerId} signedRecords={signedRecords} />
          <DailyQuest signedIn={user !== null} today={pointsData === null ? null : pointsData?.today} />
        </div>
      </div>
      <footer className="border-t-[3px] border-[#3a3a52] px-4 py-6 text-[13px] text-[#a5a5be] sm:px-8">
        <p className={container}>IGoTTicket, 티켓팅 연습 서비스. 실제 공연 예매는 각 예매처에서 합니다.</p>
      </footer>
    </div>
  );
}
