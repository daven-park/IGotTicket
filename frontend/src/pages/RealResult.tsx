import { useEffect, useState } from 'react';
import { Link, useLocation, useParams } from 'react-router-dom';
import { getRealResult, type RealResultWithPoints } from '../api/real';
import BetSettlement from '../features/real/bet/BetSettlement';
import PublicBetRankings from '../features/real/bet/PublicBetRankings';
import { seatLabel } from '../features/real/booking/SeatMaps';
import { realNumber } from '../features/real/briefing';
import PublicResultRanking from '../features/real/round/PublicResultRanking';

const outcomeTitles = { SUCCESS: '예매 성공', SOLD_OUT: '좌석 매진', NOT_FINISHED: '예매 미완료' };
const outcomeStyles = {
  SUCCESS: 'border-emerald-200 bg-emerald-50 text-emerald-950',
  SOLD_OUT: 'border-rose-200 bg-rose-50 text-rose-950',
  NOT_FINISHED: 'border-slate-200 bg-slate-100 text-slate-950',
};

export default function RealResult() {
  const { roomId } = useParams();
  const { state } = useLocation();
  return <ResultScreen key={roomId} roomId={Number(roomId)} bookingId={state?.bookingId} />;
}

function ResultScreen({ roomId, bookingId }: { roomId: number; bookingId?: number }) {
  const [result, setResult] = useState<RealResultWithPoints>();
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const validRoom = Number.isSafeInteger(roomId) && roomId > 0;

  useEffect(() => {
    if (!validRoom) return;
    let active = true;
    getRealResult(roomId).then((value) => { if (active) setResult(value); })
      .catch(() => { if (active) setFailed(true); });
    return () => { active = false; };
  }, [attempt, roomId, validRoom]);

  return (
    <main className="min-h-dvh bg-slate-100 px-4 py-8 text-slate-900 sm:py-12">
      <div className="mx-auto max-w-xl overflow-hidden rounded-lg border border-slate-200 bg-white shadow-sm md:has-[#monthly-bet-ranking]:max-w-4xl">
        {result ? (
          <>
            <header className={`border-b px-5 py-6 sm:px-8 ${outcomeStyles[result.outcome]}`}>
              <h1 className="text-2xl font-bold">{outcomeTitles[result.outcome]}</h1>
            </header>
            <dl className="grid gap-4 p-5 text-sm sm:grid-cols-2 sm:p-8">
              <div><dt className="text-slate-600">클릭 기록</dt><dd className="mt-1 font-semibold">{result.clickMs === null ? '—' : `${realNumber.format(result.clickMs)} ms`}</dd></div>
              <div>
                <dt className="text-slate-600">대기열 순번</dt>
                <dd className="mt-1 font-semibold">
                  {result.queuePosition === null || result.queueTotal === null
                    ? '—'
                    : `${realNumber.format(result.queueTotal)}명 중 ${realNumber.format(result.queuePosition)}번째 (실제 ${realNumber.format(result.realCount)}, 봇 ${realNumber.format(result.botCount)})`}
                </dd>
                {result.queuePosition === null && <dd className="mt-1 text-xs">실제 참여자 {realNumber.format(result.realCount)}명, 봇 {realNumber.format(result.botCount)}명</dd>}
              </div>
              <div><dt className="text-slate-600">확보 좌석</dt><dd className="mt-1 font-semibold">{result.seat ? `${result.seat.grade}석 ${seatLabel(result.seat)}` : '—'}</dd></div>
              <div><dt className="text-slate-600">총 소요 시간</dt><dd className="mt-1 font-semibold">{result.totalMs === null ? '—' : `${(result.totalMs / 1000).toFixed(3)}초`}</dd></div>
              {result.pointsGranted !== undefined && result.pointsGranted > 0 && (
                <div><dt className="text-slate-600">획득 포인트</dt><dd className="mt-1 font-semibold">+{realNumber.format(result.pointsGranted)} P</dd></div>
              )}
              {result.outcome === 'SUCCESS' && bookingId !== undefined && (
                <div><dt className="text-slate-600">예매 번호</dt><dd className="mt-1 font-semibold">{bookingId}</dd></div>
              )}
            </dl>
            <BetSettlement roomId={roomId} />
            {result.mode === 'PUBLIC' && (
              <PublicBetRankings>
                <PublicResultRanking roundId={roomId} />
              </PublicBetRankings>
            )}
          </>
        ) : (
          <div className="space-y-3 p-5 sm:p-8">
            {failed || !validRoom ? <p role="alert">예매 결과를 불러오지 못했습니다.</p> : <p role="status">예매 결과를 불러오는 중입니다.</p>}
            {failed && (
              <button type="button" className="text-sm font-semibold underline" onClick={() => { setFailed(false); setAttempt((value) => value + 1); }}>다시 시도</button>
            )}
          </div>
        )}
        <div className="flex flex-wrap justify-end gap-2 border-t border-slate-200 p-4 sm:px-8">
          <Link to="/real" className="rounded border border-slate-300 px-4 py-2 text-sm font-semibold">로비로</Link>
          {result && <Link to="/real" className="rounded bg-indigo-700 px-4 py-2 text-sm font-semibold text-white">다시 도전</Link>}
        </div>
      </div>
    </main>
  );
}
