import type { RealRound } from '../../../types/real';
import { roundDay, roundLine } from '../briefing';

const weekdays = ['일', '월', '화', '수', '목', '금', '토'];
const januaryStart = new Date(Date.UTC(2027, 0, 1)).getUTCDay();

export function RoundPicker({ rounds, selected, onSelect }: {
  rounds: RealRound[];
  selected?: RealRound;
  onSelect: (round: RealRound) => void;
}) {
  return (
    <section aria-label="관람일 및 회차">
      <h2 className="mb-4 text-lg font-bold">관람일 및 회차 선택</h2>
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="rounded border border-slate-200 p-3">
          <p className="mb-3 text-center font-bold">2027년 1월</p>
          <div className="grid grid-cols-7 gap-1 text-center text-sm">
            {weekdays.map((day) => <span key={day} className="pb-2 text-xs font-semibold text-slate-600">{day}</span>)}
            {Array.from({ length: januaryStart }, (_, index) => <span key={`empty-${index}`} />)}
            {Array.from({ length: 31 }, (_, index) => {
              const day = index + 1;
              const round = rounds.find((entry) => roundDay(entry) === day);
              return round ? (
                <button key={day} type="button" aria-label={`1월 ${day}일`} aria-pressed={selected?.round === round.round}
                  className="min-h-8 rounded bg-indigo-100 font-semibold text-indigo-900 aria-pressed:bg-indigo-700 aria-pressed:text-white"
                  onClick={() => onSelect(round)}
                >{day}</button>
              ) : <span key={day} className="py-1.5 text-slate-500">{day}</span>;
            })}
          </div>
        </div>
        <ul className="space-y-2">
          {rounds.map((round) => (
            <li key={round.round}>
              <button type="button" aria-pressed={selected?.round === round.round}
                className="w-full rounded border border-slate-300 p-3 text-left text-sm aria-pressed:border-indigo-700 aria-pressed:bg-indigo-50 aria-pressed:text-indigo-900"
                onClick={() => onSelect(round)}
              >{roundLine(round)}</button>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
