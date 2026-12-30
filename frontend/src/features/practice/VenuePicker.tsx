import { useState, type CSSProperties, type KeyboardEvent } from 'react';
import { available, seatName } from './competition';
import { ticketGrade, ticketPrices, type Concert } from './concertExamples';
import { totalSeats, venueLayout, type Section } from './venueSeats';

const number = new Intl.NumberFormat('ko-KR');
const CENTER = { x: 500, y: 430 };
const SQUASH = 0.86;
const OUTER = 490;
const SEAT_SIZES = [18, 26, 36];

type Stock = { rank: number; elapsed: number };

function gradeIndex(concert: Concert, section: Section): number {
  const { grade } = ticketGrade(concert, section);
  return ticketPrices(concert).findIndex((entry) => entry.grade === grade);
}

function point(radius: number, degrees: number) {
  const angle = (degrees - 90) * Math.PI / 180;
  return `${(CENTER.x + radius * Math.cos(angle)).toFixed(1)} ${(CENTER.y + radius * SQUASH * Math.sin(angle)).toFixed(1)}`;
}

function ringSection(inner: number, outer: number, from: number, to: number) {
  const arc = (radius: number, sweep: number, end: number) =>
    `A ${radius} ${radius * SQUASH} 0 0 ${sweep} ${point(radius, end)}`;
  return `M ${point(inner, from)} ${arc(inner, 1, to)} L ${point(outer, to)} ${arc(outer, 0, from)} Z`;
}

function mapShapes(venue: string) {
  const { sections, starts } = venueLayout(venue);
  const inner = starts.length === 4 ? 210 : 250;
  const depth = (OUTER - inner) / starts.length;
  const floor = sections.filter(({ tier }) => tier === 0);
  const columns = floor.length / 2;
  const width = inner * 1.28 / columns;
  const height = inner * SQUASH * 0.5;
  const shapes = floor.map((section, index) => {
    const x = CENTER.x - inner * 0.64 + index % columns * width;
    const y = CENTER.y - inner * SQUASH * 0.42 + Math.floor(index / columns) * height;
    return {
      section, x: x + width / 2, y: y + height / 2,
      path: `M ${x + 2} ${y + 2} h ${width - 4} v ${height - 4} h ${4 - width} Z`,
    };
  });
  starts.forEach((start, level) => {
    const ring = sections.filter(({ tier }) => tier === level + 1);
    const seats = ring.reduce((sum, entry) => sum + entry.seats, 0);
    let from = start;
    for (const section of ring) {
      const to = from + section.seats / seats * 360;
      const near = inner + level * depth + 5;
      const [x, y] = point(near + depth / 2 - 2, (from + to) / 2).split(' ').map(Number);
      shapes.push({ section, x, y, path: ringSection(near, near + depth - 5, from + 0.35, to - 0.35) });
      from = to;
    }
  });
  const stage = { x: CENTER.x - inner / 2, y: CENTER.y - inner * SQUASH * 0.8, width: inner, height: inner * SQUASH * 0.3 };
  return { shapes, stage };
}

/** 고를 수 없는 자리에서는 안내용 그림으로만 쓴다. */
export function VenueMap({ concert, stock, current, choose }: {
  concert: Concert; stock?: Stock; current?: Section; choose?: (section: Section) => void;
}) {
  const { shapes, stage } = mapShapes(concert.venue);
  return (
    <svg viewBox="0 0 1000 860" className="venue-map" aria-hidden={choose ? undefined : true}
      role={choose ? 'group' : undefined} aria-label={choose ? '구역 선택' : undefined}>
      <rect {...stage} className="venue-stage" />
      <text x={CENTER.x} y={stage.y + stage.height / 2} className="venue-stage-label">STAGE</text>
      {shapes.map(({ section, path, x, y }) => {
        const { grade } = ticketGrade(concert, section);
        const left = choose && stock ? available(section, stock.rank, stock.elapsed).length : 0;
        const action = choose && {
          role: 'button', tabIndex: 0,
          'aria-label': `${section.id}구역, ${grade}석, 잔여 ${number.format(left)}석`,
          onClick: () => choose(section),
          onKeyDown: (event: KeyboardEvent) => {
            if (event.key !== 'Enter' && event.key !== ' ') return;
            event.preventDefault();
            choose(section);
          },
        };
        return (
          <g key={section.id} data-grade={gradeIndex(concert, section)} data-dimmed={current && current !== section} {...action}>
            {choose && <title>{`${section.level} ${section.id}구역 잔여 ${left}석`}</title>}
            <path d={path} />
            <text x={x} y={y}>{section.id}</text>
          </g>
        );
      })}
    </svg>
  );
}

export function GradeTable({ concert, stock }: { concert: Concert; stock: Stock }) {
  const left = ticketPrices(concert).map(() => 0);
  for (const section of venueLayout(concert.venue).sections) {
    left[gradeIndex(concert, section)] += available(section, stock.rank, stock.elapsed).length;
  }
  return (
    <table className="grade-table">
      <caption className="sr-only">등급별 가격과 잔여석</caption>
      <thead><tr><th scope="col">등급</th><th scope="col">가격</th><th scope="col">잔여</th></tr></thead>
      <tbody>
        {ticketPrices(concert).map(({ grade, price }, index) => (
          <tr key={grade}>
            <th scope="row"><i data-grade={index} aria-hidden="true" />{grade}석</th>
            <td>{number.format(price)}원</td>
            <td>{number.format(left[index])}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function centerMap(element: HTMLDivElement | null) {
  if (element) element.scrollLeft = (element.scrollWidth - element.clientWidth) / 2;
}

export function VenuePicker({ concert, stock, choose }: { concert: Concert; stock: Stock; choose: (section: Section) => void }) {
  return (
    <section aria-label="구역 배치도">
      <div className="seat-heading">
        <h2>구역을 선택해 주세요</h2>
        <p>{concert.venue} 전체 {number.format(totalSeats(concert.venue))}석</p>
      </div>
      <div className="venue-scroll" ref={centerMap}><VenueMap concert={concert} stock={stock} choose={choose} /></div>
      <p className="seat-note">{venueLayout(concert.venue).note}</p>
    </section>
  );
}

export function SeatPicker({ concert, stock, section, selected, onSelect, back }: {
  concert: Concert; stock: Stock; section: Section; selected: number; onSelect: (id: number) => void; back: () => void;
}) {
  const [zoom, setZoom] = useState(0);
  const free = new Set(available(section, stock.rank, stock.elapsed));
  const rows = Array.from({ length: Math.ceil(section.seats / section.cols) }, (_, row) => row);
  return (
    <section aria-label="좌석 배치도">
      <div className="seat-heading">
        <h2>{section.level} {section.id}구역</h2>
        <p>전체 {number.format(section.seats)}석 중 {number.format(free.size)}석 남음</p>
        <button type="button" onClick={back}>구역 다시 선택</button>
      </div>
      <div className="seat-tools">
        <div className="seat-minimap"><VenueMap concert={concert} current={section} /></div>
        <ul aria-label="좌석 범례">
          <li><i data-grade={gradeIndex(concert, section)} aria-hidden="true" />선택 가능</li>
          <li><i className="sold" aria-hidden="true" />판매 완료</li>
          <li><i className="mine" aria-hidden="true" />내 선택</li>
        </ul>
        <div className="seat-zoom">
          <button type="button" aria-label="좌석 축소" disabled={zoom === 0} onClick={() => setZoom(zoom - 1)}>−</button>
          <button type="button" aria-label="좌석 확대" disabled={zoom === SEAT_SIZES.length - 1} onClick={() => setZoom(zoom + 1)}>+</button>
        </div>
      </div>
      <div className="seat-scroll" ref={centerMap}>
        <div className="seat-field" data-zoom={zoom} data-grade={gradeIndex(concert, section)}
          style={{ '--seat': `${SEAT_SIZES[zoom]}px`, '--cols': section.cols } as CSSProperties}>
          <p className="seat-front">무대 방향</p>
          {rows.map((row) => (
            <div key={row} className="seat-row">
              <span aria-hidden="true">{row + 1}열</span>
              {Array.from({ length: Math.min(section.cols, section.seats - row * section.cols) }, (_, column) => {
                const id = row * section.cols + column + 1;
                const label = seatName(section, id);
                return (
                  <button key={id} type="button" title={label} aria-label={label} aria-pressed={selected === id}
                    disabled={!free.has(id) && selected !== id} onClick={() => onSelect(selected === id ? 0 : id)}>
                    {column + 1}
                  </button>
                );
              })}
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
