import { available, sections, seatIds, seatName } from './competition';
import { ticketGrade, type Concert } from './concertExamples';

type Props = { concert: Concert; rank: number; elapsed: number };

export function VenuePicker({ concert, rank, elapsed, choose }: Props & { choose: (name: string) => void }) {
  const zones = sections(concert.venue);
  return (
    <section aria-label="구역 미니맵">
      <h2 className="text-lg font-extrabold">관람할 구역을 선택하세요</h2>
      <p className="mt-1 text-sm text-slate-600">{concert.venue} / 구역별 잔여석</p>
      <div className="venue-plan" data-tiers={zones.length - 3}>
        <div className="ticket-stage">STAGE</div>
        {zones.map((name, i) => {
          const { grade, price } = ticketGrade(concert, name);
          const label = zoneLabel(concert, name);
          return <button key={name} aria-label={label + ' 구역'} className="practice-zone" onClick={() => choose(name)}>
            <b>{label}</b>
            <span>{grade}석</span>
            <span>{available(name, rank, elapsed).length}석 남음</span>
            {i > 2 && <span>{price.toLocaleString('ko-KR')}원</span>}
          </button>;
        })}
      </div>
      <p className="mt-4 text-xs text-slate-500">공연장을 축약한 연습용 배치도예요. 대기 순번과 시간에 따라 남은 좌석이 줄어들어요.</p>
    </section>
  );
}

export function SeatPicker({ concert, rank, elapsed, zone, selected, onSelect, back, confirm }: Props & {
  zone: string; selected: number; onSelect: (id: number) => void; back: () => void; confirm: () => void;
}) {
  const free = available(zone, rank, elapsed);
  const label = zoneLabel(concert, zone);
  return (
    <section aria-label="좌석 배치도">
      <div className="flex flex-wrap items-center justify-between">
        <h2 className="text-lg font-extrabold">{label} 구역 / {free.length}석 남음</h2>
        <button className="min-h-11 text-sm underline" onClick={back}>구역 다시 선택</button>
      </div>
      <div className="ticket-stage">STAGE</div>
      <div className="mx-auto grid max-w-[420px] grid-cols-6 gap-1.5">
        {seatIds.map(id => <button key={id} className="practice-seat" aria-label={seatName(label, id)}
          aria-pressed={selected === id} disabled={!free.includes(id) && selected !== id}
          onClick={() => onSelect(selected === id ? 0 : id)}>{(id - 1) % 6 + 1}</button>)}
      </div>
      <p className="my-3 text-sm text-slate-600">회색은 매진입니다. 선택 완료 시 선점 여부를 확인해요.</p>
      <button className="ticket-primary w-full" disabled={!selected} onClick={confirm}>좌석 선택 완료</button>
    </section>
  );
}

export function zoneLabel(concert: Concert, zone: string) {
  return concert.id === 'link' && zone === 'VIP' ? '중앙' : zone;
}
