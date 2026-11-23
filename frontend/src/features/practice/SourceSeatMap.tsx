import { memo } from 'react';
import type { PracticeSeat } from './usePracticeContent';
import { MAX_OVERVIEW_SEATS } from './roundSections';

interface IndexedSeat {
  seat: PracticeSeat;
  index: number;
}

function groupSeats(seats: PracticeSeat[], openSeats: number[], selectedSection: string | null): Map<string, Map<string, IndexedSeat[]>> {
  const sections = new Map<string, Map<string, IndexedSeat[]>>();
  seats.forEach((seat, index) => {
    if (selectedSection === null && index >= MAX_OVERVIEW_SEATS && !openSeats.includes(index)) return;
    if (selectedSection !== null && seat.section !== selectedSection) return;
    const rows = sections.get(seat.section) ?? new Map<string, IndexedSeat[]>();
    const rowSeats = rows.get(seat.row) ?? [];
    rowSeats.push({ seat, index });
    rows.set(seat.row, rowSeats);
    sections.set(seat.section, rows);
  });
  return sections;
}

export const SourceSeatMap = memo(function SourceSeatMap({ seats, openSeats, selectedSeat, selectedSection, onSelect }: {
  seats: PracticeSeat[]; openSeats: number[]; selectedSeat: number | null; selectedSection: string | null; onSelect: (index: number) => void;
}) {
  return (
    <div className="practice-seat-map">
      <div className="practice-stage" aria-hidden="true">STAGE</div>
      <p className="practice-grade-legend">VIP · R · S · A</p>
      {Array.from(groupSeats(seats, openSeats, selectedSection), ([section, rows]) => (
        <section key={section} aria-label={section}>
          <h3>{section}</h3>
          <div className="practice-source-section">
            {Array.from(rows, ([row, rowSeats]) => (
              <div className="practice-source-row" key={row}>
                <span className="practice-row-label" aria-hidden="true">{row}열</span>
                <div className="practice-source-grid" style={{ gridTemplateColumns: `repeat(${Math.max(...rowSeats.map(({ seat }) => seat.number))}, 18px)` }}>
                  {rowSeats.map(({ seat, index }) => {
                    const isOpen = openSeats.includes(index);
                    const props = {
                      'data-testid': 'practice-source-seat', 'data-seat-id': seat.id,
                      'data-section': seat.section, 'data-row': seat.row, 'data-number': seat.number, 'data-grade': seat.grade,
                      title: `${seat.section} ${seat.row}열 ${seat.number}번 · ${seat.grade}`,
                      style: { gridColumn: seat.number },
                      className: `practice-seat practice-source-seat practice-grade-${seat.grade}${isOpen ? ' practice-open-seat' : ''}`,
                    };
                    if (!isOpen) return <span key={seat.id} {...props} aria-hidden="true">{seat.number}</span>;
                    return (
                      <button key={seat.id} {...props} aria-pressed={selectedSeat === index}
                        aria-label={`예매 가능 좌석 ${seat.section} ${seat.row}열 ${seat.number}번 ${seat.grade}`}
                        onClick={() => onSelect(index)}>{seat.number}</button>
                    );
                  })}
                </div>
              </div>
            ))}
          </div>
        </section>
      ))}
    </div>
  );
});
