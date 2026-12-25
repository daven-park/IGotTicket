import { siteNames } from '../features/ticket/TicketUI';
import { useEffect, useState, type ReactNode } from 'react';
import { Link, useLocation, useParams } from 'react-router-dom';
import { getRealResult, getRealRoom, type RealResultWithPoints } from '../api/real';
import BetSettlement from '../features/real/bet/BetSettlement';
import PublicBetRankings from '../features/real/bet/PublicBetRankings';
import { seatLabel } from '../features/real/booking/SeatMaps';
import { formatRealSeconds, realNumber } from '../features/real/briefing';
import PublicResultRanking from '../features/real/round/PublicResultRanking';
import type { RealRoom } from '../types/real';

const rewardSources = [
  ['REAL_PERSONAL', '개인 성공'],
  ['REAL_PUBLIC_SUCCESS', '공용 성공'],
  ['REAL_PUBLIC_JOIN', '공용 참여'],
] as const;
const outcomeTitles = { SUCCESS: '예매 성공', SOLD_OUT: '좌석 매진', NOT_FINISHED: '예매 미완료' };
const content = 'mx-auto max-w-7xl px-4 sm:px-8';
const action = 'inline-flex min-h-11 items-center justify-center px-5 py-3 text-sm font-bold focus-visible:outline-2 focus-visible:outline-offset-2';

function estimatedWait(seconds: number) {
  const minutes = Math.floor(seconds / 60);
  const remainingSeconds = seconds % 60;
  if (minutes === 0) return `약 ${remainingSeconds}초`;
  const minuteText = `약 ${realNumber.format(minutes)}분`;
  return remainingSeconds === 0 ? minuteText : `${minuteText} ${remainingSeconds}초`;
}

export default function RealResult() {
  const { roomId } = useParams();
  const { state } = useLocation();
  return <ResultScreen key={roomId} roomId={Number(roomId)} bookingId={state?.bookingId} />;
}

function ResultScreen({ roomId, bookingId }: { roomId: number; bookingId?: number }) {
  const [result, setResult] = useState<RealResultWithPoints>();
  const [briefing, setBriefing] = useState<RealRoom['briefing']>();
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const validRoom = Number.isSafeInteger(roomId) && roomId > 0;

  useEffect(() => {
    if (!validRoom) return;
    let active = true;
    void getRealResult(roomId).then(async (value) => {
      if (!active) return;
      setResult(value);
      if (value.outcome !== 'SUCCESS' || !value.seat) return;

      const room = await getRealRoom(roomId).catch(() => null);
      if (active && room) setBriefing(room.briefing);
    }, () => { if (active) setFailed(true); });
    return () => { active = false; };
  }, [attempt, roomId, validRoom]);

  if (!result) {
    return (
      <main className="min-h-dvh bg-[var(--color-bg)] text-[var(--color-text)]">
        <div className={`${content} space-y-4 py-10`}>
          {failed || !validRoom
            ? <p role="alert">예매 결과를 불러오지 못했습니다.</p>
            : <p role="status">예매 결과를 불러오는 중입니다.</p>}
          <div className="flex flex-wrap gap-3">
            <Link to="/real" className={`${action} border border-[var(--color-border)]`}>실전 로비</Link>
            {failed && (
              <button type="button" className={`${action} border border-[var(--color-border)]`}
                onClick={() => { setFailed(false); setAttempt((value) => value + 1); }}>
                다시 시도
              </button>
            )}
          </div>
        </div>
      </main>
    );
  }

  const { outcome, seat, mode, clickMs, totalMs, queuePosition, queueTotal, estimatedQueueWaitSeconds,
    realCount, botCount, pointsGranted, pointsBySource } = result;
  const seatSecured = outcome === 'SUCCESS' && seat !== null;
  const isPublic = mode === 'PUBLIC';
  const hasQueueRank = queuePosition !== null && queueTotal !== null && queueTotal > 0;
  const topPercent = hasQueueRank ? Math.ceil(100 * queuePosition / queueTotal) : null;
  const zoneMatches = briefing?.targetZone === seat?.section;

  return (
    <main data-ticket={briefing?.flow} data-real-theme="" className="font-logo min-h-dvh bg-[var(--color-bg)] text-[var(--color-text)]">
      <section aria-label="예매 결과" className="ticket-result text-white">
        <div className={`${content} space-y-6 py-8 sm:py-10`}>
          <div className="flex flex-wrap items-end justify-between gap-4">
            <div className="min-w-0">
              {briefing && <p className="mb-2 text-sm font-bold">{siteNames[briefing.flow]}</p>}
              <h1 className="text-3xl font-extrabold tracking-tight sm:text-[32px]">{outcomeTitles[outcome]}</h1>
              <p className="mt-2 flex flex-wrap items-center gap-2 text-sm text-[#c7c7cc] sm:text-[15px]">
                <strong className={`px-2 py-0.5 ${seatSecured ? 'bg-white text-[var(--ticket-ink)]' : 'bg-[#2a2a2e] text-[#ffbac9]'}`}>
                  {seatSecured ? '좌석 확보' : '좌석 미확보'}
                </strong>
                {seatSecured && <span>{seat.grade}석 {seatLabel(seat)}</span>}
              </p>
              {outcome === 'SUCCESS' && bookingId !== undefined && (
                <p className="mt-2 text-sm text-[#c7c7cc]">예매 번호 {bookingId}</p>
              )}
            </div>
            <div className="flex flex-wrap gap-3">
              <Link to="/real" className={`${action} bg-[var(--ticket,#c20033)] text-white hover:brightness-90`}>
                {isPublic ? '다음 회차 입장' : '실전 로비'}
              </Link>
              <Link to="/" className={`${action} border border-[#595964] text-white hover:bg-[#2a2a2e]`}>연습 홈</Link>
            </div>
          </div>
          {isPublic && (
            <PublicBetRankings>
              <PublicResultRanking roundId={roomId} />
            </PublicBetRankings>
          )}
        </div>
      </section>

      <div className={`${content} space-y-6 pt-8 pb-16 sm:pt-10`}>
        <section aria-label="예매 기록 요약">
          <dl className={`grid gap-4 sm:grid-cols-2 ${briefing ? 'lg:grid-cols-4' : 'lg:grid-cols-3'}`}>
            <ResultMetric label="클릭 기록" value={clickMs === null ? '—' : formatRealSeconds(clickMs)}>
              오픈부터 예매하기 클릭까지
            </ResultMetric>
            <ResultMetric label="대기 순번"
              value={hasQueueRank ? (
                <>{realNumber.format(queuePosition)} <span className="text-lg text-[var(--color-text-muted)]">/ {realNumber.format(queueTotal)}</span></>
              ) : '—'}>
              {topPercent !== null && <><strong>상위 {topPercent}%</strong>, </>}
              <span>실제 {realNumber.format(realCount)}명, 봇 {realNumber.format(botCount)}명</span>
              {queuePosition !== null && <span className="mt-2 block">입장 당시 내 앞에 {realNumber.format(queuePosition - 1)}명</span>}
              {estimatedQueueWaitSeconds != null && (
                <span className="block">입장 당시 예상 대기 <strong>{estimatedWait(estimatedQueueWaitSeconds)}</strong></span>
              )}
            </ResultMetric>
            <ResultMetric label="총 소요" value={totalMs === null ? '—' : formatRealSeconds(totalMs)}>
              오픈부터 예매 완료까지
            </ResultMetric>
            {briefing && (
              <ResultMetric label="브리핑 정답" value={zoneMatches ? '1 / 1' : '0 / 1'}>
                <span className="block">{zoneMatches ? '목표 구역 일치' : '목표 구역 불일치'}</span>
                <span>목표 회차 {briefing.targetRound}회차</span>
              </ResultMetric>
            )}
          </dl>
        </section>

        <div className="flex flex-wrap items-start gap-6">
          <section aria-labelledby="result-milestones" className="min-w-0 grow-[2] basis-[min(100%,35rem)] border border-[var(--color-border)] p-5 sm:p-8">
            <h2 id="result-milestones" className="text-xl font-extrabold">단계별 기록</h2>
            {clickMs === null && totalMs === null ? (
              <p className="mt-3 text-sm text-[var(--color-text-muted)]">저장된 기록이 없습니다.</p>
            ) : (
              <ol role="list" className="mt-4 divide-y divide-[var(--color-border)] border-y border-[var(--color-border)]">
                {clickMs !== null && (
                  <li className="grid grid-cols-[auto_minmax(0,1fr)] items-baseline gap-x-3 gap-y-1 py-3 text-sm sm:grid-cols-[6rem_minmax(0,1fr)_auto]">
                    <span className="font-mono text-[var(--color-text-muted)]">{formatRealSeconds(clickMs)}</span>
                    <span>예매하기 클릭 (대기열 입장)</span>
                    {queuePosition !== null && (
                      <span className="col-start-2 text-[var(--color-text-muted)] sm:col-start-auto">{realNumber.format(queuePosition)}번째</span>
                    )}
                  </li>
                )}
                {totalMs !== null && (
                  <li className="grid grid-cols-[auto_minmax(0,1fr)] items-baseline gap-3 py-3 text-sm sm:grid-cols-[6rem_minmax(0,1fr)]">
                    <span className="font-mono text-[var(--color-text-muted)]">{formatRealSeconds(totalMs)}</span>
                    <strong>예매 완료</strong>
                  </li>
                )}
              </ol>
            )}
          </section>

          <div className="min-w-0 grow basis-[min(100%,22rem)] bg-[#f5f5f7] empty:hidden dark:bg-[var(--color-surface)]">
            {pointsGranted !== undefined && pointsGranted > 0 && (
              <section aria-labelledby="result-points" className="space-y-3 p-5 sm:p-8">
                <h2 id="result-points" className="text-xl font-extrabold">포인트</h2>
                <dl className="space-y-2 text-sm">
                  {pointsBySource && rewardSources.map(([source, label]) => pointsBySource[source] > 0 && (
                    <div key={source} className="flex justify-between gap-4">
                      <dt>{label}</dt>
                      <dd className="font-mono">+{realNumber.format(pointsBySource[source])} P</dd>
                    </div>
                  ))}
                  <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 border-t border-[var(--color-border)] pt-3">
                    <dt>실전 보상 합계</dt>
                    <dd className="font-mono text-lg font-bold">+{realNumber.format(pointsGranted)} P</dd>
                  </div>
                </dl>
              </section>
            )}
            <BetSettlement roomId={roomId} />
          </div>
        </div>
      </div>
    </main>
  );
}

function ResultMetric({ label, value, children }: { label: string; value: ReactNode; children: ReactNode }) {
  return (
    <div className="min-w-0 border border-[var(--color-border)] p-5 sm:p-6">
      <dt className="text-sm text-[var(--color-text-muted)]">{label}</dt>
      <dd className="mt-1 font-mono text-[clamp(1.375rem,3vw,2.125rem)] leading-tight font-bold wrap-anywhere">{value}</dd>
      <dd className="mt-1 text-sm text-[var(--color-text-muted)]">{children}</dd>
    </div>
  );
}
