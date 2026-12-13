import { useEffect, useState, type FormEvent } from 'react';
import { getMyPoints, POINTS_BALANCE_UPDATED, type PointsBalanceUpdate } from '../../../api/points';
import { getMyRealBet, getRealErrorCode, getRealErrorStatus, placeRealBet } from '../../../api/real';
import { useAuthStore } from '../../../store/authStore';
import type { PointsSummary } from '../../../types/points';
import type { RealBet, RealBetTarget, RealPublicDetail, RealRoom } from '../../../types/real';
import { realNumber } from '../briefing';
import { betTargetLabel, betTargets } from './labels';

const minStake = 10;
const chips = [50, 100, 200];
const dailyLimit = '오늘 배수 도전 한도를 모두 사용했습니다.';
const closed = '예매가 이미 열렸거나 방이 종료되었습니다.';
const duplicate = '이미 이 방에 도전했습니다.';
const difficulty = '개인 방은 좌석 500석 이하, 봇 1,000명 이상이어야 합니다.';
const loadFailure = '도전 정보를 불러오지 못했습니다.';
const inputClass = 'rounded-md border border-slate-300 px-2 py-1 dark:border-slate-600';

export default function BetBox({ room, preOpen }: { room: RealRoom | RealPublicDetail; preOpen: boolean | null }) {
  const { roomId, briefing } = room;
  const [bet, setBet] = useState<RealBet | null>();
  const [points, setPoints] = useState<PointsSummary>();
  const [pointsFailed, setPointsFailed] = useState(false);
  const [lookupFailed, setLookupFailed] = useState(false);
  const [target, setTarget] = useState<RealBetTarget>('SEAT');
  const [amount, setAmount] = useState(String(minStake));
  const [submitting, setSubmitting] = useState(false);
  const [blocked, setBlocked] = useState('');
  const [submitError, setSubmitError] = useState('');

  useEffect(() => {
    let active = true;
    void getMyRealBet(roomId).then(async (value) => {
      if (!active || value === undefined) return;
      setBet(value);
      try {
        const summary = await getMyPoints();
        if (active) setPoints(summary);
      } catch {
        if (active) setPointsFailed(true);
      }
    }, () => { if (active) setLookupFailed(true); });
    return () => { active = false; };
  }, [roomId]);

  const maxStake = points ? Math.min(500, Math.floor(points.balance * 0.2)) : 0;
  const stake = Number(amount);
  const validStake = Number.isInteger(stake) && stake >= minStake && stake <= maxStake;
  const personal = !('mode' in room && room.mode === 'PUBLIC');
  const dailyCap = points?.today.betCap;
  const reachedDailyCap = dailyCap !== undefined && (points?.today.betsPlaced ?? 0) >= dailyCap;
  let reason = blocked;
  if (!reason) {
    if (bet) reason = duplicate;
    else if (preOpen === false) reason = closed;
    else if (personal && (briefing.seats > 500 || briefing.competitors < 1001)) reason = difficulty;
    else if (reachedDailyCap) reason = dailyLimit;
    else if (pointsFailed) reason = '포인트 잔액을 불러오지 못했습니다.';
    else if (!points) reason = '포인트 잔액을 확인 중입니다.';
    else if (maxStake < minStake) reason = '도전에 필요한 포인트가 부족합니다.';
    else if (preOpen === null) reason = '서버 시간을 확인할 수 없습니다.';
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (reason || submitting || !validStake) return;
    setSubmitting(true);
    setSubmitError('');
    const userId = useAuthStore.getState().user?.id;
    try {
      const placed = await placeRealBet(roomId, { target, stake });
      setBet(placed);
      setPoints(undefined);
      try {
        const summary = await getMyPoints();
        setPoints(summary);
        if (userId !== undefined && useAuthStore.getState().user?.id === userId) {
          const update: PointsBalanceUpdate = new CustomEvent(POINTS_BALANCE_UPDATED, { detail: { userId, balance: summary.balance } });
          window.dispatchEvent(update);
        }
      } catch {
        setPointsFailed(true);
      }
    } catch (error) {
      const status = getRealErrorStatus(error);
      const code = getRealErrorCode(error);
      if (status === 404) setBet(undefined);
      else if (status === 429) setBlocked(dailyLimit);
      else if (code === 'REAL_BET_CLOSED') setBlocked(closed);
      else if (code === 'REAL_BET_DUPLICATE') setBlocked(duplicate);
      else if (code === 'REAL_BET_DIFFICULTY_LOCKED') setBlocked(difficulty);
      else setSubmitError('도전을 등록하지 못했습니다. 잔액과 도전 금액을 확인한 뒤 다시 시도해 주세요.');
    } finally {
      setSubmitting(false);
    }
  }

  if (bet === undefined && !lookupFailed) return null;

  return (
    <section aria-labelledby="real-bet" className="grid gap-3 rounded-xl border border-slate-200 bg-white p-4 text-sm dark:border-slate-700 dark:bg-slate-900">
      <h2 id="real-bet" className="text-base font-bold">배수 도전</h2>
      {lookupFailed ? <p role="status">{loadFailure}</p> : (
        <>
          <p className="font-semibold">오픈 전까지만</p>
          <p>도전 등록 시 포인트가 차감되며, 성공하면 표시된 지급액을 받습니다.</p>
          <p className="text-slate-600 dark:text-slate-300">포인트는 구매, 양도, 환전할 수 없습니다.</p>
          {points && <p className="font-semibold">잔액 {realNumber.format(points.balance)} P</p>}
          {bet && <p><strong>내 도전</strong><br />{betTargetLabel(bet.target)}, {realNumber.format(bet.stake)} P</p>}
          {bet && pointsFailed && <p role="status">갱신된 잔액을 불러오지 못했습니다.</p>}
          <form onSubmit={submit} className="grid gap-2">
            {!bet && (
              <fieldset disabled={Boolean(reason) || submitting} className="grid gap-2">
                <legend className="sr-only">도전 옵션</legend>
                <label htmlFor="real-bet-stake" className="font-semibold">도전 금액 (P)</label>
                <input id="real-bet-stake" type="number" min={minStake} max={maxStake} step={1} required
                  value={amount} onChange={(event) => setAmount(event.target.value)} className={inputClass} />
                <div className="flex flex-wrap gap-2">
                  {chips.filter((chip) => chip <= maxStake).map((chip) => (
                    <button key={chip} type="button" onClick={() => setAmount(String(chip))} className={inputClass}>{chip}P</button>
                  ))}
                </div>
                {maxStake >= minStake && <p>등록 가능 금액 {minStake}~{maxStake} P</p>}
                {(Object.keys(betTargets) as RealBetTarget[]).map((option) => (
                  <label key={option} className="flex items-center gap-2">
                    <input type="radio" name="real-bet-target" checked={target === option} onChange={() => setTarget(option)} />
                    {betTargetLabel(option)}
                  </label>
                ))}
                {validStake && <p className="font-semibold">
                  성공 시 +{realNumber.format(Math.floor(stake * betTargets[target].multiplier))} P · 실패 시 −{realNumber.format(stake)} P
                </p>}
              </fieldset>
            )}
            {reason && <p id="real-bet-reason" role="status">{reason}</p>}
            {submitError && <p role="alert">{submitError}</p>}
            <button type="submit" disabled={Boolean(reason) || submitting || !validStake}
              aria-describedby={reason ? 'real-bet-reason' : undefined}
              className="rounded-lg bg-brand-600 px-3 py-2 font-bold text-white enabled:hover:bg-brand-700 disabled:bg-slate-200 disabled:text-slate-600 dark:disabled:bg-slate-700 dark:disabled:text-slate-300">
              {submitting ? '등록 중' : '도전 등록'}
            </button>
          </form>
        </>
      )}
    </section>
  );
}
