import { memo, useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react';
import { allocateSeats, type BestRecord, type Venue } from './engine';
import type { RoundTimes } from './usePracticeGame';
import type { PracticePoster, PracticeSeat } from './usePracticeContent';
import { SourceSeatMap } from './SourceSeatMap';
import { MAX_OVERVIEW_SEATS } from './roundSections';

const SEATS_PER_ROW = 25;
const PUZZLE_MAX_POSITION = 100;
const MS_PER_SECOND = 1_000;

export function formatTime(milliseconds: number): string {
  return `${(milliseconds / MS_PER_SECOND).toFixed(2)}초`;
}

export function CaptchaPanel({ code, seedMode, onSubmit }: {
  code: string; seedMode: boolean; onSubmit: (input: string) => void;
}) {
  const [input, setInput] = useState('');
  function submit(event: FormEvent): void {
    event.preventDefault();
    onSubmit(input);
    setInput('');
  }
  return (
    <form className="practice-panel" onSubmit={submit}>
      <h2>보안문자</h2>
      <div className="practice-captcha" data-testid="practice-captcha" data-code={seedMode ? code : undefined}>{code}</div>
      <label htmlFor="practice-captcha-input">보안문자 입력</label>
      <input id="practice-captcha-input" value={input} onChange={(event) => setInput(event.target.value)}
        autoComplete="off" autoCapitalize="characters" spellCheck={false} autoFocus />
      <button className="practice-primary" type="submit">입력 완료</button>
    </form>
  );
}

export function PosterPuzzle({ target, seedMode, poster, confirmLabel, onSubmit }: {
  target: number; seedMode: boolean; poster: PracticePoster | null; confirmLabel: string; onSubmit: (position: number) => void;
}) {
  const [position, setPosition] = useState(0);
  const [imageFailed, setImageFailed] = useState(false);
  const imageUrl = imageFailed ? undefined : poster?.imageUrl;
  return (
    <section className="practice-panel" aria-labelledby="practice-puzzle-title">
      <h2 id="practice-puzzle-title">포스터 퍼즐</h2>
      <div className="practice-poster" role={imageUrl ? undefined : 'img'} aria-label={imageUrl ? undefined : 'ARCADE LIVE 연습 포스터와 빈 칸'}>
        {imageUrl ? (
          <img className="practice-poster-image" src={imageUrl} alt={`${poster!.title} 공연 포스터`} onError={() => setImageFailed(true)} />
        ) : (
          <><span className="practice-poster-kicker">TICKETVAULT PRESENTS</span><strong>ARCADE<br />LIVE</strong></>
        )}
        <span className="practice-puzzle-track">
          <span className="practice-puzzle-gap" style={{ left: `${target}%` }}
            data-testid="practice-puzzle-gap" data-position={seedMode ? target : undefined} />
          <span className="practice-puzzle-piece" style={{
            left: `${position}%`,
            ...(imageUrl ? {
              backgroundImage: `url(${JSON.stringify(imageUrl)})`,
              backgroundSize: '100cqw 230px',
              backgroundPosition: `calc(${target / PUZZLE_MAX_POSITION} * (46px - 100cqw)) -76px`,
            } : {}),
          }} />
        </span>
      </div>
      <label htmlFor="practice-puzzle-slider">퍼즐 조각 위치</label>
      <input id="practice-puzzle-slider" type="range" min={0} max={PUZZLE_MAX_POSITION} value={position}
        onChange={(event) => setPosition(Number(event.target.value))} />
      <button className="practice-primary" onClick={() => onSubmit(position)}>{confirmLabel}</button>
    </section>
  );
}

const SeatMap = memo(function SeatMap({ venue, totalSeats, openSeats, selectedSeat, selectedSection, onSelect }: {
  venue: Venue; totalSeats: number; openSeats: number[];
  selectedSeat: number | null; selectedSection: string | null; onSelect: (seat: number) => void;
}) {
  const allocations = allocateSeats(venue, totalSeats);
  let sectionOffset = 0;
  return (
    <div className="practice-seat-map">
      <div className="practice-stage" aria-hidden="true">STAGE</div>
      {allocations.map((allocation) => {
        const firstSeat = sectionOffset;
        sectionOffset += allocation.count;
        const section = venue.sections.find((entry) => entry.id === allocation.sectionId)!;
        if (selectedSection !== null && section.id !== selectedSection) return null;
        const overviewCount = selectedSection === null && totalSeats > MAX_OVERVIEW_SEATS
          ? Math.ceil(MAX_OVERVIEW_SEATS * allocation.count / totalSeats) : allocation.count;
        return (
          <section key={section.id} aria-label={section.label}>
            <h3>{section.label}</h3>
            <div className="practice-seat-grid">
              {Array.from({ length: allocation.count }, (_, index) => {
                const seat = firstSeat + index;
                if (index >= overviewCount && !openSeats.includes(seat)) return null;
                const row = Math.floor(index / SEATS_PER_ROW) + 1;
                const seatNumber = index % SEATS_PER_ROW + 1;
                if (!openSeats.includes(seat)) return <span key={seat} className="practice-seat" aria-hidden="true" />;
                return (
                  <button key={seat} className="practice-seat practice-open-seat" aria-pressed={seat === selectedSeat}
                    aria-label={`예매 가능 좌석 ${section.label} ${row}열 ${seatNumber}번`} onClick={() => onSelect(seat)} />
                );
              })}
            </div>
          </section>
        );
      })}
    </div>
  );
});

export function SeatSelection({ venue, totalSeats, openSeats, seats, selectedSection, onSubmit }: {
  venue: Venue; totalSeats: number; openSeats: number[]; seats: PracticeSeat[] | null; selectedSection: string | null; onSubmit: (seat: number | null) => void;
}) {
  const [selectedSeat, setSelectedSeat] = useState<number | null>(null);
  return (
    <section className="practice-panel">
      <h2>좌석 선택</h2>
      {seats ? (
        <SourceSeatMap seats={seats} openSeats={openSeats} selectedSeat={selectedSeat} selectedSection={selectedSection} onSelect={setSelectedSeat} />
      ) : (
        <SeatMap venue={venue} totalSeats={totalSeats} openSeats={openSeats} selectedSeat={selectedSeat} selectedSection={selectedSection} onSelect={setSelectedSeat} />
      )}
      <button className="practice-primary" onClick={() => onSubmit(selectedSeat)}>예매하기</button>
    </section>
  );
}

export function RoundTimeTable({ times }: { times: RoundTimes }) {
  return (
    <table className="practice-record-table">
      <caption>구간 시간</caption>
      <thead><tr><th scope="col">구간</th><th scope="col">시간</th></tr></thead>
      <tbody>
        {times.dateMs > 0 && <tr><th scope="row">회차 선택</th><td>{formatTime(times.dateMs)}</td></tr>}
        <tr><th scope="row">보안문자</th><td>{formatTime(times.captchaMs)}</td></tr>
        <tr><th scope="row">포스터 퍼즐</th><td>{formatTime(times.puzzleMs)}</td></tr>
        {times.sectionMs > 0 && <tr><th scope="row">구역 선택</th><td>{formatTime(times.sectionMs)}</td></tr>}
        <tr><th scope="row">좌석 선택</th><td>{formatTime(times.seatMs)}</td></tr>
      </tbody>
    </table>
  );
}

export function GameOverDialog({ history, best, newRecord, onRestart, onChooseVenue, children }: {
  history: RoundTimes[]; best: BestRecord | undefined; newRecord: boolean;
  onRestart: () => void; onChooseVenue: () => void;
  children?: ReactNode;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const element = dialog.current;
    element?.showModal();
    return () => element?.close();
  }, []);
  return (
    <dialog className="practice-game-over" ref={dialog} aria-labelledby="practice-over-title"
      onCancel={(event) => event.preventDefault()}>
      <span className="practice-skull" aria-hidden="true">☠</span>
      <h2 id="practice-over-title">게임 종료</h2>
      <p className="practice-over-heading">GAME OVER</p>
      <p>제한 시간 초과</p>
      <p>도달 라운드 {history.length}</p>
      <h3>최고 기록</h3>
      <p>{best?.round ?? 0}라운드 · {formatTime(best?.totalMs ?? 0)}</p>
      {newRecord && <p className="practice-new-record">NEW RECORD</p>}
      {history.length > 0 && (
        <table className="practice-record-table">
          <caption>라운드별 기록</caption>
          <thead><tr><th scope="col">라운드</th><th scope="col">소요 시간</th></tr></thead>
          <tbody>{history.map((times, index) => (
            <tr key={index}><th scope="row">{index + 1}</th><td>{formatTime(times.totalMs)}</td></tr>
          ))}</tbody>
        </table>
      )}
      {children}
      <div className="practice-actions">
        <button className="practice-primary" onClick={onRestart}>다시 하기</button>
        <button onClick={onChooseVenue}>공연장 바꾸기</button>
      </div>
    </dialog>
  );
}
