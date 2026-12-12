import type { Seat } from '../../../types/concert';
import type { RealZone } from '../../../types/real';
import { realNumber } from '../briefing';

const zones: RealZone[] = ['VIP', 'A', 'B', 'C', 'D', 'E', 'F'];

export function seatLabel(seat: Pick<Seat, 'section' | 'row' | 'number'>) {
  return `${seat.section} 구역 ${seat.row}행 ${seat.number}번`;
}

export function ZoneMap({ seats, onChoose }: { seats: Seat[]; onChoose: (zone: RealZone) => void }) {
  return (
    <section aria-label="구역 미니맵">
      <h2 className="mb-4 text-lg font-bold">구역 선택</h2>
      <div className="mx-auto grid max-w-md grid-cols-3 gap-2 rounded-lg border border-slate-200 bg-slate-50 p-3 text-center">
        <div className="col-span-3 mb-1 rounded-t-2xl bg-slate-800 p-2 text-xs font-bold tracking-widest text-white">STAGE</div>
        {zones.map((zone) => {
          const count = seats.filter((seat) => seat.section === zone && seat.status === 'AVAILABLE').length;
          return (
            <button key={zone} type="button" disabled={count === 0} onClick={() => onChoose(zone)}
              aria-label={`${zone} 구역, 잔여 ${realNumber.format(count)}석`}
              className={`rounded border border-indigo-200 bg-indigo-50 p-2 text-indigo-900 hover:bg-indigo-100 disabled:border-slate-200 disabled:bg-slate-100 disabled:text-slate-500 ${zone === 'VIP' ? 'col-span-3' : ''}`}
            >
              <span className="block font-bold">{zone}</span>
              <span className="text-xs">{realNumber.format(count)}석</span>
            </button>
          );
        })}
      </div>
    </section>
  );
}

export function SeatMap({ seats, zone, selected, onSelect, onZones }: {
  seats: Seat[];
  zone: RealZone;
  selected?: Seat;
  onSelect: (seat: Seat) => void;
  onZones: () => void;
}) {
  const rows = new Map<string, Seat[]>();
  for (const seat of seats) {
    if (seat.section !== zone) continue;
    const row = rows.get(seat.row) ?? [];
    row.push(seat);
    rows.set(seat.row, row);
  }

  return (
    <section aria-label="좌석 배치도">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-lg font-bold">{zone} 구역 좌석</h2>
        <button type="button" onClick={onZones} className="rounded border border-slate-300 px-3 py-2 text-sm">구역 다시 선택</button>
      </div>
      <ul aria-label="좌석 범례" className="mb-3 flex flex-wrap gap-3 text-xs">
        <li><span aria-hidden="true" className="mr-1 inline-block size-3 rounded-sm bg-indigo-200" />선택 가능</li>
        <li><span aria-hidden="true" className="mr-1 inline-block size-3 rounded-sm bg-slate-200" />선택 불가</li>
        <li><span aria-hidden="true" className="mr-1 inline-block size-3 rounded-sm bg-indigo-700" />내 좌석</li>
      </ul>
      <div className="space-y-2 rounded-lg border border-slate-200 bg-slate-50 p-2 sm:p-3">
        {[...rows].sort(([left], [right]) => left.localeCompare(right, 'ko', { numeric: true })).map(([row, entries]) => (
          <div key={row} className="grid grid-cols-[2rem_minmax(0,1fr)] items-start gap-1">
            <span className="pt-1 text-xs text-slate-600">{row}행</span>
            <div className="grid grid-cols-10 gap-1 lg:grid-cols-20">
              {entries.sort((left, right) => left.number - right.number).map((seat) => (
                <button
                  key={seat.id} type="button" disabled={seat.status !== 'AVAILABLE'} aria-label={seatLabel(seat)}
                  aria-pressed={selected?.id === seat.id} onClick={() => onSelect(seat)}
                  className="min-h-7 min-w-0 rounded-sm bg-indigo-200 text-[11px] font-bold text-indigo-950 hover:bg-indigo-300 aria-pressed:bg-indigo-700 aria-pressed:text-white disabled:bg-slate-200 disabled:text-slate-500"
                >
                  {seat.number}
                </button>
              ))}
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
