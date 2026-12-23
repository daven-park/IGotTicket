import type { Seat, SeatGrade } from '../../../types/concert';
import type { RealZone } from '../../../types/real';
import { realNumber } from '../briefing';

const zones: RealZone[] = ['A', 'VIP', 'B', 'C', 'E', 'D', 'F'];

export const gradeColor: Record<SeatGrade, string> = {
  VIP: 'bg-[#7a3fd6]',
  R: 'bg-[#c8361f]',
  S: 'bg-[#a85d0c]',
  A: 'bg-[#3a3a3c]',
};

export function seatLabel(seat: Pick<Seat, 'section' | 'row' | 'number'>) {
  return `${seat.section} 구역 ${seat.row}행 ${seat.number}번`;
}

export function ZoneMap({ seats, onChoose }: { seats: Seat[]; onChoose: (zone: RealZone) => void }) {
  return (
    <section aria-label="구역 미니맵">
      <h2 className="mb-5 text-lg font-extrabold">구역을 선택하세요</h2>
      <div className="grid max-w-[520px] grid-cols-[1fr_1.6fr_1fr] gap-2 text-center">
        <div className="col-span-3 bg-[#0a0a0a] p-2.5 text-sm font-bold text-white">STAGE</div>
        {zones.map((zone) => {
          const entries = seats.filter((seat) => seat.section === zone);
          const count = entries.filter((seat) => seat.status === 'AVAILABLE').length;
          const grade = entries[0]?.grade;
          const soldOut = grade && entries.every((seat) => seat.status === 'SOLD');
          return (
            <button key={zone} type="button" disabled={count === 0} onClick={() => onChoose(zone)}
              aria-label={`${zone} 구역, 잔여 ${realNumber.format(count)}석${grade ? `, ${grade}석` : ''}`}
              className={`flex min-h-20 flex-col items-center justify-center gap-0.5 p-1 text-white disabled:bg-[#d1d1d6] disabled:text-[#444] ${grade && gradeColor[grade]} ${zone === 'F' ? 'col-start-2' : ''}`}
            >
              <span className="font-extrabold">{zone}</span>
              {grade && <span className="rounded bg-black/10 px-1 text-xs">{grade}석</span>}
              <span className="text-xs">{count ? `잔여 ${realNumber.format(count)}석` : soldOut ? '매진' : '잔여 없음'}</span>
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
  onSelect: (seat: Seat | undefined) => void;
  onZones: () => void;
}) {
  const rows = new Map<string, Seat[]>();
  for (const seat of seats) {
    if (seat.section !== zone) continue;
    const row = rows.get(seat.row) ?? [];
    row.push(seat);
    rows.set(seat.row, row);
  }
  const grade = seats.find((seat) => seat.section === zone)?.grade;

  return (
    <section aria-label="좌석 배치도">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-lg font-extrabold">{zone}구역 좌석을 선택하세요</h2>
        <button type="button" onClick={onZones} className="min-h-11 border border-[#c7c7cc] px-3 text-sm">구역 다시 선택</button>
      </div>
      <div className="mb-3 bg-[#0a0a0a] p-2 text-center text-xs font-bold text-white">STAGE 방향</div>
      <div className="space-y-2">
        {[...rows].sort(([left], [right]) => left.localeCompare(right, 'ko', { numeric: true })).map(([row, entries]) => (
          <div key={row} className="grid grid-cols-[2rem_minmax(0,1fr)] items-start gap-1">
            <span className="pt-3 text-xs text-[#666]">{row}행</span>
            <div className="flex flex-wrap gap-1">
              {entries.sort((left, right) => left.number - right.number).map((seat) => {
                const pressed = selected?.id === seat.id;
                return (
                  <button
                    key={seat.id} type="button" disabled={seat.status !== 'AVAILABLE'} aria-label={seatLabel(seat)}
                    aria-pressed={pressed} onClick={() => onSelect(pressed ? undefined : seat)}
                    className={`size-11 border-2 border-transparent text-xs font-bold text-white aria-pressed:border-[#ff3b6b] aria-pressed:bg-[#0a0a0a] disabled:bg-[#d1d1d6] disabled:text-[#444] ${gradeColor[seat.grade]}`}
                  >{seat.number}</button>
                );
              })}
            </div>
          </div>
        ))}
      </div>
      <ul aria-label="좌석 범례" className="mt-4 flex flex-wrap gap-4 text-xs text-[#555]">
        <li><span aria-hidden="true" className={`mr-1 inline-block size-3 align-middle ${grade ? gradeColor[grade] : 'bg-[#e8003d]'}`} />선택 가능</li>
        <li><span aria-hidden="true" className="mr-1 inline-block size-3 bg-[#d1d1d6] align-middle" />이미 선택됨</li>
        <li><span aria-hidden="true" className="mr-1 inline-block size-3 border border-[#ff3b6b] bg-[#0a0a0a] align-middle" />내 선택</li>
      </ul>
    </section>
  );
}
