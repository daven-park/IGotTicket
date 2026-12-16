import type { RealRound } from '../../types/real';
import { roundDate, roundDay } from './briefing';

const weekdays = ['일', '월', '화', '수', '목', '금', '토'];
const monthKey = new Intl.DateTimeFormat('sv-SE', { timeZone: 'Asia/Seoul', year: 'numeric', month: '2-digit' });

export default function RoundCalendar({
  rounds, selected, onSelect,
}: {
  rounds: RealRound[];
  selected: RealRound['round'] | undefined;
  onSelect: (round: RealRound['round']) => void;
}) {
  const months = new Map<string, Map<number, RealRound>>();
  const activeRound = rounds.find((round) => round.round === selected);
  const activeMonth = activeRound && monthKey.format(new Date(activeRound.startsAt));
  const activeDay = activeRound && roundDay(activeRound);
  for (const round of rounds) {
    const month = monthKey.format(new Date(round.startsAt));
    const days = months.get(month) ?? new Map<number, RealRound>();
    const day = roundDay(round);
    if (!days.has(day)) days.set(day, round);
    months.set(month, days);
  }

  return (
    <div className="space-y-4">
      {[...months.keys()].sort().map((month, index) => {
        const [year, monthNumber] = month.split('-').map(Number);
        const firstWeekday = new Date(Date.UTC(year, monthNumber - 1, 1)).getUTCDay();
        const daysInMonth = new Date(Date.UTC(year, monthNumber, 0)).getUTCDate();
        const days = months.get(month);
        return (
          <div key={month} role="group" aria-label={`${year}년 ${monthNumber}월`}>
            <div className="mb-2 flex items-baseline justify-between gap-2">
              {index === 0 && <h2 className="font-extrabold">관람일</h2>}
              <h3 className="ml-auto text-sm font-bold">{month.replace('-', '. ')}</h3>
            </div>
            <div className="grid grid-cols-7 text-center text-[13px] tabular-nums">
              {weekdays.map((day) => (
                <span key={day} className="py-1 text-neutral-500 first:text-[#c20033] last:text-[#176eb8] dark:text-neutral-400 dark:first:text-rose-300 dark:last:text-sky-300">{day}</span>
              ))}
              {Array.from({ length: firstWeekday }, (_, index) => <span key={`empty-${index}`} aria-hidden="true" />)}
              {Array.from({ length: daysInMonth }, (_, index) => {
                const day = index + 1;
                const round = days?.get(day);
                const isSelected = month === activeMonth && day === activeDay;
                return round ? (
                  <button
                    key={day}
                    type="button"
                    aria-label={roundDate(round)}
                    aria-pressed={isSelected}
                    onClick={() => { if (!isSelected) onSelect(round.round); }}
                    className="grid min-h-11 place-content-center rounded-full border border-rose-200 bg-[#fff0f3] font-bold text-[#c20033] hover:bg-rose-100 aria-pressed:border-[#d90039] aria-pressed:bg-[#d90039] aria-pressed:text-white dark:border-rose-800 dark:bg-rose-950 dark:text-rose-200 dark:aria-pressed:bg-[#d90039] dark:aria-pressed:text-white"
                  >
                    {day}
                  </button>
                ) : <span key={day} className="grid h-11 place-content-center text-neutral-500 dark:text-neutral-400">{day}</span>;
              })}
            </div>
          </div>
        );
      })}
    </div>
  );
}
