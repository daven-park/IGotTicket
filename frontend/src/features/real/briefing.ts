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
  return `${formatOpenTime(epochMs)}:${seconds}.${String(epochMs % 1000).padStart(3, '0')}`;
}

export function formatDuration(ms: number) {
  const seconds = Math.floor(ms / 1000);
  return `${String(Math.floor(seconds / 60)).padStart(2, '0')}:${String(seconds % 60).padStart(2, '0')}`;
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
