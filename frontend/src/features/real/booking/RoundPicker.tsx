import { useState } from 'react';
import type { RealRound } from '../../../types/real';
import { formatOpenTime } from '../briefing';

const weekdays = ['일', '월', '화', '수', '목', '금', '토'];
const weekdayColor: Record<number, string> = { 0: 'text-[var(--ticket)]', 6: 'text-[var(--ticket-weekend)]' };
const kstDate = new Intl.DateTimeFormat('sv-SE', {
  timeZone: 'Asia/Seoul', year: 'numeric', month: '2-digit', day: '2-digit',
});

export function RoundPicker({ rounds, selected, onSelect }: {
  rounds: RealRound[];
  selected?: RealRound;
  onSelect: (round: RealRound | undefined) => void;
}) {
  const roundsByDay = new Map<string, RealRound[]>();
  for (const round of rounds) {
    const day = kstDate.format(Date.parse(round.startsAt));
    const entries = roundsByDay.get(day) ?? [];
    entries.push(round);
    roundsByDay.set(day, entries);
  }
  const months = [...new Set([...roundsByDay.keys()].sort().map((day) => day.slice(0, 7)))];
  const [day, setDay] = useState(() => selected ? kstDate.format(Date.parse(selected.startsAt)) : '');
  const [monthIndex, setMonthIndex] = useState(() => Math.max(0, months.indexOf(day.slice(0, 7))));
  const monthKey = months[monthIndex];
  const [year, month] = (monthKey ?? '').split('-').map(Number);
  const firstWeekday = new Date(Date.UTC(year, month - 1, 1)).getUTCDay();
  const dayCount = new Date(Date.UTC(year, month, 0)).getUTCDate();
  const visibleRounds = day.slice(0, 7) === monthKey ? roundsByDay.get(day) : undefined;

  function selectDay(value: string) {
    if (value === day) return;
    setDay(value);
    onSelect(undefined);
  }

  return (
    <section aria-label="관람일 및 회차">
      <h2 className="mb-5 text-lg font-extrabold">관람일과 회차를 선택하세요</h2>
      {monthKey ? (
        <div className="grid gap-5 lg:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)]">
          <div>
            <div className="mb-2 grid grid-cols-[44px_minmax(0,1fr)_44px] items-center text-center">
              <button type="button" aria-label="이전 달" disabled={monthIndex === 0}
                onClick={() => setMonthIndex(monthIndex - 1)}
                className="min-h-11 text-lg disabled:invisible">‹</button>
              <p className="text-sm font-bold" aria-live="polite">{year}년 {month}월</p>
              <button type="button" aria-label="다음 달" disabled={monthIndex === months.length - 1}
                onClick={() => setMonthIndex(monthIndex + 1)}
                className="min-h-11 text-lg disabled:invisible">›</button>
            </div>
            <div className="grid grid-cols-7 gap-px text-center text-sm">
              {weekdays.map((label, index) => <span key={label} className={`pb-2 text-xs ${weekdayColor[index] ?? 'text-[#666]'}`}>{label}</span>)}
              {Array.from({ length: firstWeekday }, (_, index) => <span key={`empty-${index}`} />)}
              {Array.from({ length: dayCount }, (_, index) => {
                const number = index + 1;
                const key = `${monthKey}-${String(number).padStart(2, '0')}`;
                return roundsByDay.has(key) ? (
                  <button key={key} type="button" aria-label={`${month}월 ${number}일`} aria-pressed={day === key}
                    className="min-h-11 rounded-full border border-[var(--ticket-line)] bg-[var(--wash)] font-bold text-[var(--ticket)] aria-pressed:border-[var(--ticket)] aria-pressed:bg-[var(--ticket)] aria-pressed:text-white"
                    onClick={() => selectDay(key)}>{number}</button>
                ) : <span key={key} className="leading-11 text-[#76767a]">{number}</span>;
              })}
            </div>
          </div>
          <div className="space-y-2">
            <h3 className="text-sm font-bold">회차</h3>
            {visibleRounds ? (
              <ul className="space-y-2">
                {visibleRounds.map((round) => (
                  <li key={round.round}>
                    <button type="button" aria-pressed={selected?.round === round.round}
                      className="min-h-12 w-full border border-[#c7c7cc] px-3 text-left text-sm aria-pressed:border-[var(--ticket)] aria-pressed:bg-[var(--wash)] aria-pressed:font-bold"
                      onClick={() => onSelect(round)}>{round.round}회차 {formatOpenTime(Date.parse(round.startsAt))}</button>
                  </li>
                ))}
              </ul>
            ) : <p className="text-sm text-[#666]">관람일을 먼저 선택하세요</p>}
          </div>
        </div>
      ) : <p className="text-sm text-[#666]">선택할 수 있는 관람일이 없습니다.</p>}
    </section>
  );
}
