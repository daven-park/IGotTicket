import { memo, useCallback, useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react';
import { allocateSeats, CAPTCHA_LENGTH, VENUES, type BestRecord, type Venue } from './engine';
import { isPuzzleAligned, type FailedRound, type RoundTimes } from './usePracticeGame';
import type { PracticePoster, PracticeSeat } from './usePracticeContent';
import { SourceSeatMap, sourceSeatLabel } from './SourceSeatMap';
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
      <div className="practice-captcha" data-testid="practice-captcha" data-code={seedMode ? code : undefined}
        role="img" aria-label={`보안문자 ${Array.from(code).join(' ')}`}>
        {Array.from(code, (letter, index) => <span key={index} aria-hidden="true">{letter}</span>)}
      </div>
      <label htmlFor="practice-captcha-input">보안문자 입력</label>
      <input id="practice-captcha-input" value={input} onChange={(event) => setInput(event.target.value)}
        aria-describedby="practice-captcha-help" autoComplete="off" autoCapitalize="characters" spellCheck={false} autoFocus />
      <button className="practice-primary" type="submit">입력 완료</button>
      <p className="practice-note" id="practice-captcha-help">{CAPTCHA_LENGTH}자리, 대소문자 구분 없음. 틀리면 새 문자가 나오고 입력이 지워집니다.</p>
    </form>
  );
}

export function PosterPuzzle({ target, seedMode, poster, confirmLabel, onSubmit }: {
  target: number; seedMode: boolean; poster: PracticePoster | null; confirmLabel: string; onSubmit: (position: number) => void;
}) {
  const [position, setPosition] = useState(0);
  const [imageFailed, setImageFailed] = useState(false);
  const aligned = isPuzzleAligned(position, target);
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
        <span className="practice-puzzle-track" aria-hidden="true">
          <span className="practice-puzzle-gap" style={{ left: `${target}%` }}
            data-testid="practice-puzzle-gap" data-position={seedMode ? target : undefined} />
          <span className="practice-puzzle-piece" data-aligned={aligned} aria-hidden="true" style={{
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
      <p className="practice-note" role="status">{aligned ? '조각을 맞췄습니다.' : '조각을 빈 칸에 맞춰 주세요.'}</p>
      <button className="practice-primary practice-puzzle-confirm" data-aligned={aligned} onClick={() => onSubmit(position)}>{confirmLabel}</button>
    </section>
  );
}

function generatedSeatLabel(sectionLabel: string, index: number): string {
  const row = Math.floor(index / SEATS_PER_ROW) + 1;
  const number = index % SEATS_PER_ROW + 1;
  return `${sectionLabel} ${row}열 ${number}번`;
}

const SeatMap = memo(function SeatMap({ venue, totalSeats, openSeats, selectedSeat, selectedSection, onSelect }: {
  venue: Venue; totalSeats: number; openSeats: number[];
  selectedSeat: number | null; selectedSection: string | null; onSelect: (seat: number, label: string) => void;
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
        const openInSection = openSeats.filter((seat) => seat >= firstSeat && seat < sectionOffset);
        const visibleSeats = [
          ...Array.from({ length: overviewCount }, (_, index) => firstSeat + index),
          ...openInSection.filter((seat) => seat >= firstSeat + overviewCount),
        ];
        const openColumns = new Set<number>();
        visibleSeats.forEach((seat, index) => {
          if (openInSection.includes(seat)) openColumns.add(index % SEATS_PER_ROW);
        });
        const columns = Array.from({ length: SEATS_PER_ROW }, (_, column) => openColumns.has(column) ? '44px' : 'minmax(0, 1fr)').join(' ');
        return (
          <section key={section.id} aria-label={section.label}>
            <h3>{section.label}</h3>
            <div className="practice-seat-grid" style={{ gridTemplateColumns: columns }}>
              {visibleSeats.map((seat) => {
                const index = seat - firstSeat;
                if (!openInSection.includes(seat)) return <span key={seat} className="practice-seat" aria-hidden="true" />;
                return (
                  <button key={seat} className="practice-seat practice-open-seat" aria-pressed={seat === selectedSeat}
                    aria-label={`예매 가능 좌석 ${generatedSeatLabel(section.label, index)}`} onClick={() => onSelect(seat, generatedSeatLabel(section.label, index))} />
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
  const [selectedSeat, setSelectedSeat] = useState<{ index: number; label: string } | null>(null);
  let visibleOpenCount = openSeats.length;
  if (selectedSection !== null) {
    if (seats) {
      visibleOpenCount = openSeats.filter((index) => seats[index]?.section === selectedSection).length;
    } else {
      const allocations = allocateSeats(venue, totalSeats);
      const sectionIndex = allocations.findIndex((allocation) => allocation.sectionId === selectedSection);
      const start = allocations.slice(0, sectionIndex).reduce((count, allocation) => count + allocation.count, 0);
      const end = start + (allocations[sectionIndex]?.count ?? 0);
      visibleOpenCount = openSeats.filter((index) => index >= start && index < end).length;
    }
  }
  const select = useCallback((index: number, label: string) => setSelectedSeat({ index, label }), []);
  const selectSource = useCallback((index: number) => {
    if (seats) select(index, sourceSeatLabel(seats[index]));
  }, [seats, select]);
  return (
    <section className="practice-panel">
      <h2>좌석 선택</h2>
      {seats ? (
        <SourceSeatMap seats={seats} openSeats={openSeats} selectedSeat={selectedSeat?.index ?? null} selectedSection={selectedSection} onSelect={selectSource} />
      ) : (
        <SeatMap venue={venue} totalSeats={totalSeats} openSeats={openSeats} selectedSeat={selectedSeat?.index ?? null} selectedSection={selectedSection} onSelect={select} />
      )}
      <div className="practice-seat-footer">
        <ul className="practice-seat-legend" aria-label="좌석 범례" role="list">
          <li>예매 불가</li><li>예매 가능</li><li>선택</li>
        </ul>
        <div className="practice-seat-confirm">
          <div><p>예매 가능 {visibleOpenCount}석</p><p role="status">선택 좌석: {selectedSeat?.label ?? '없음'}</p></div>
          <button className="practice-primary" onClick={() => onSubmit(selectedSeat?.index ?? null)}>예매하기</button>
        </div>
      </div>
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

export function GameOverDialog({
  history, best, newRecord, round, failedRound, failedStepLabel, flowLabel, points, ranking, realLink,
  onRestart, onChooseVenue, children,
}: {
  history: RoundTimes[]; best: BestRecord | undefined; newRecord: boolean; round: number;
  failedRound?: FailedRound; failedStepLabel?: string; flowLabel: string; points?: number;
  ranking?: ReactNode; realLink?: ReactNode; children?: ReactNode;
  onRestart: () => void; onChooseVenue: () => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const heading = useRef<HTMLHeadingElement>(null);
  const completedMs = history.reduce((total, times) => total + times.totalMs, 0);

  useEffect(() => {
    const element = dialog.current;
    element?.showModal();
    heading.current?.focus();
    return () => element?.close();
  }, []);

  return (
    <dialog className="practice-game-over" ref={dialog} aria-labelledby="practice-over-title"
      onCancel={(event) => event.preventDefault()}>
      <header className="practice-over-header">
        <div>
          <h2 id="practice-over-title" ref={heading} tabIndex={-1}>게임 종료</h2>
          <p className="practice-over-heading">GAME OVER</p>
          <p className="practice-over-location">
            <span>제한 시간 초과</span>
            <span>{round}라운드{failedStepLabel ? ` ${failedStepLabel} 단계` : ''}</span>
            <span>{flowLabel}</span>
          </p>
        </div>
        {newRecord && <p className="practice-new-record">NEW BEST</p>}
      </header>
      <div className="practice-over-stats">
        <p>도달 라운드 <strong>{history.length}</strong></p>
        <p>누적 시간 <strong>{formatTime(completedMs)}</strong></p>
        {points !== undefined && <p className="practice-points-earned">획득 포인트 {points}P</p>}
      </div>
      <div className="practice-over-boards">
        <section className="practice-score-card" aria-label="라운드 결과">
          <h3 className="practice-kicker">ROUNDS</h3>
          {(history.length > 0 || failedRound) && (
            <table className="practice-record-table" aria-label="라운드별 기록">
              <thead><tr><th scope="col">라운드</th><th scope="col">공연장, 좌석</th><th scope="col">소요 시간</th></tr></thead>
              <tbody>
                {history.map((times, index) => {
                  const detail = times.details;
                  const venue = detail && VENUES.find((entry) => entry.id === detail.venueId);
                  return (
                    <tr key={index}>
                      <th scope="row">{index + 1}라운드</th>
                      <td>{detail && venue && `${venue.name}, ${detail.totalSeats.toLocaleString('ko-KR')}석`}</td>
                      <td>{formatTime(times.totalMs)}</td>
                    </tr>
                  );
                })}
                {failedRound && (
                  <tr className="practice-failed-round">
                    <th scope="row">{round}라운드</th><td>제한 시간 초과</td><td>실패 라운드 소요 {formatTime(failedRound.elapsedMs)}</td>
                  </tr>
                )}
              </tbody>
            </table>
          )}
          <p className="practice-note">최고 기록</p>
          <p>{best?.round ?? 0}라운드, {formatTime(best?.totalMs ?? 0)}</p>
        </section>
        {ranking}
      </div>
      {children}
      <div className="practice-actions">
        <button className="practice-primary" onClick={onRestart}>다시 하기</button>
        <button onClick={onChooseVenue}>공연장 바꾸기</button>
        {realLink}
      </div>
    </dialog>
  );
}
