import type { RealRound } from '../../types/real';

const timeZone = 'Asia/Seoul';
const clock = new Intl.DateTimeFormat('en-GB', { timeZone, hour: '2-digit', minute: '2-digit' });
const date = new Intl.DateTimeFormat('ko-KR', { timeZone, month: 'long', day: 'numeric', weekday: 'long' });
const day = new Intl.DateTimeFormat('en-GB', { timeZone, day: 'numeric' });

export const realNumber = new Intl.NumberFormat('ko-KR');

export function formatOpenTime(epochMs: number) {
  return clock.format(epochMs);
}

export function formatServerClock(epochMs: number) {
  const seconds = String(new Date(epochMs).getUTCSeconds()).padStart(2, '0');
  return `${formatOpenTime(epochMs)}:${seconds}`;
}

function minutesAndSeconds(totalSeconds: number) {
  return `${String(Math.floor(totalSeconds / 60)).padStart(2, '0')}:${String(totalSeconds % 60).padStart(2, '0')}`;
}

/** 지난 시간: 초 미만은 버린다. */
export function formatDuration(ms: number) {
  return minutesAndSeconds(Math.floor(ms / 1000));
}

/** 남은 시간: 초 미만은 올려서 오픈 전에 00:00이 보이지 않게 한다. */
export function formatCountdown(ms: number) {
  return minutesAndSeconds(Math.ceil(ms / 1000));
}

/** 실전 기록: 소수 둘째 자리까지 반올림한다. */
export function formatRealSeconds(ms: number) {
  return `${(Math.round(ms / 10) / 100).toFixed(2)}초`;
}

export function roundDate(round: RealRound) {
  return date.format(new Date(round.startsAt));
}

export function roundDay(round: RealRound) {
  return Number(day.format(new Date(round.startsAt)));
}

export function roundLine(round: RealRound) {
  return `${round.round}회차 ${roundDate(round)} ${formatOpenTime(Date.parse(round.startsAt))}`;
}

export function posterHue(title: string) {
  const hash = Array.from(title).reduce((value, character) => (value * 31 + character.charCodeAt(0)) % 35, 0);
  return 220 + hash;
}
