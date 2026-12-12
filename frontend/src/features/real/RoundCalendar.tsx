import type { RealRound } from '../../types/real';
import { roundDate, roundDay } from './briefing';

const weekdays = ['일', '월', '화', '수', '목', '금', '토'];
const januaryFirstWeekday = new Date(Date.UTC(2027, 0, 1)).getUTCDay();

export default function RoundCalendar({
  rounds, selected, onSelect,
}: {
  rounds: RealRound[];
  selected: RealRound['round'] | undefined;
  onSelect: (round: RealRound['round']) => void;
}) {
  const roundsByDay = new Map(rounds.map((round) => [roundDay(round), round]));

  return (
    <div role="group" aria-labelledby="real-calendar-month">
      <h3 id="real-calendar-month" className="mb-2 text-center text-sm font-bold">2027년 1월</h3>
      <div className="grid grid-cols-7 gap-1 text-center text-xs tabular-nums">
        {weekdays.map((day) => <span className="py-1 font-semibold text-slate-600 dark:text-slate-300" key={day}>{day}</span>)}
        {Array.from({ length: januaryFirstWeekday }, (_, index) => <span key={`empty-${index}`} aria-hidden="true" />)}
        {Array.from({ length: 31 }, (_, index) => {
          const day = index + 1;
          const round = roundsByDay.get(day);
          return round ? (
            <button
              key={day}
              type="button"
              aria-label={roundDate(round)}
              aria-pressed={round.round === selected}
              onClick={() => onSelect(round.round)}
              className="h-8 rounded-md bg-brand-50 font-bold text-brand-700 hover:bg-brand-100 aria-pressed:bg-brand-600 aria-pressed:text-white dark:bg-slate-700 dark:text-slate-100"
            >
              {day}
            </button>
          ) : <span key={day} className="py-2 text-slate-500 dark:text-slate-400">{day}</span>;
        })}
      </div>
    </div>
  );
}
