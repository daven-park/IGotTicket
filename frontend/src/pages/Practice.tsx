import { useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { SITE_PRESETS, VENUES, nextStep, CHALLENGE_VENUE_ORDER, challengeVenueForRound, type VenueId, type SiteId, type GameMode } from '../features/practice/engine';
import {
  CaptchaPanel, GameOverDialog, PosterPuzzle, RoundTimeTable, SeatSelection, formatTime,
} from '../features/practice/PracticePanels';
import { usePracticeGame } from '../features/practice/usePracticeGame';
import { usePracticeContent } from '../features/practice/usePracticeContent';
import { DateSelection, SectionSelection } from '../features/practice/FlowSelections';
import './Practice.css';

function ReadyScreen({ venueId, siteId, mode, loading, onSelectVenue, onSelectSite, onSelectMode, onStart, onLogin }: {
  venueId: VenueId; siteId: SiteId; mode: GameMode; loading: boolean; onSelectVenue: (id: VenueId) => void;
  onSelectSite: (id: SiteId) => void; onSelectMode: (mode: GameMode) => void; onStart: () => void; onLogin: () => void;
}) {
  return (
    <section className="practice-ready" aria-label="연습 설정">
      <p className="practice-kicker">INSERT COURAGE · START PRACTICE</p>
      <h1>TICKETING<br /><span>PRACTICE</span></h1>
      <fieldset>
        <legend>게임 모드</legend>
        <div className="practice-choices">
          <button aria-pressed={mode === 'practice'} onClick={() => onSelectMode('practice')}>연습 모드</button>
          <button aria-pressed={mode === 'challenge'} onClick={() => onSelectMode('challenge')}>챌린지 모드</button>
        </div>
      </fieldset>
      <fieldset>
        <legend>예매 흐름</legend>
        <div className="practice-choices">
          {SITE_PRESETS.map((preset) => (
            <button key={preset.id} aria-pressed={preset.id === siteId} onClick={() => onSelectSite(preset.id)}>{preset.name}</button>
          ))}
        </div>
      </fieldset>
      {mode === 'practice' ? <fieldset>
        <legend>공연장</legend>
        <div className="practice-choices">
          {VENUES.map((venue) => (
            <button key={venue.id} aria-pressed={venue.id === venueId} onClick={() => onSelectVenue(venue.id)}>{venue.name}</button>
          ))}
        </div>
      </fieldset> : (
        <section className="practice-challenge-guide" aria-label="챌린지 공연장 변화">
          <h2>공연장 변화</h2>
          <p data-testid="practice-challenge-order">{CHALLENGE_VENUE_ORDER.map((id) => VENUES.find((venue) => venue.id === id)!.name).join(' → ')}</p>
        </section>
      )}
      <div className="practice-actions">
        <button className="practice-primary" onClick={onStart} disabled={loading}>익명으로 시작</button>
        <button onClick={onLogin}>랭킹 등록하기</button>
      </div>
    </section>
  );
}

export default function Practice() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const rawSeed = searchParams.get('seed');
  const seed = rawSeed !== null && rawSeed.trim() !== '' && Number.isFinite(Number(rawSeed)) ? Number(rawSeed) : undefined;
  const [venueId, setVenueId] = useState<VenueId>('kspo-dome');
  const [siteId, setSiteId] = useState<SiteId>('basic');
  const [mode, setMode] = useState<GameMode>('practice');
  const contentVenueId = mode === 'challenge' ? challengeVenueForRound(1) : venueId;
  const { content, byVenue, loading, message: contentMessage } = usePracticeContent(contentVenueId, mode === 'challenge');
  const { game, config, start, submitCaptcha, submitPuzzle, submitDate, submitSection, submitSeat, nextRound, chooseVenue } = usePracticeGame(seed);
  const venue = VENUES.find((entry) => entry.id === game.venueId)!;
  const remainingMs = Math.max(0, config.timeLimitMs - game.elapsedMs);
  const lastTimes = game.history[game.history.length - 1];
  const flow = SITE_PRESETS.find((preset) => preset.id === game.siteId)!;
  const confirmLabel = game.phase === 'READY' || game.phase === 'ROUND_CLEAR' || game.phase === 'GAME_OVER'
    ? '다음' : nextStep(flow.steps, game.phase) === null ? '예매하기' : '다음';

  return (
    <div className="practice-game">
      <div className="practice-content">
        {game.phase === 'READY' ? (
          <ReadyScreen venueId={venueId} siteId={siteId} mode={mode} loading={loading} onSelectVenue={setVenueId} onSelectSite={setSiteId} onSelectMode={setMode}
            onStart={() => start({ venueId: contentVenueId, siteId, mode, sourceContent: content, byVenue })}
            onLogin={() => navigate('/login', { state: { from: { pathname: '/practice' } } })} />
        ) : (
          <>
            <div className="practice-hud">
              <span data-testid="practice-round">라운드 {game.round} · {config.totalSeats.toLocaleString('ko-KR')}석</span>
              <span>익명</span>
              <span className="practice-timer" role="timer" aria-label="남은 시간">{formatTime(remainingMs)}</span>
            </div>
            <p className="practice-venue" data-testid="practice-venue">{venue.name}</p>
            {game.phase === 'DATE_SELECT' && <DateSelection target={game.dateTarget} confirmLabel={confirmLabel} onSubmit={submitDate} />}
            {game.phase === 'CAPTCHA' && <CaptchaPanel code={game.captcha} seedMode={seed !== undefined} onSubmit={submitCaptcha} />}
            {game.phase === 'POSTER_PUZZLE' && <PosterPuzzle target={game.puzzleTarget} poster={game.poster} confirmLabel={confirmLabel} seedMode={seed !== undefined} onSubmit={submitPuzzle} />}
            {game.phase === 'SECTION_SELECT' && <SectionSelection sections={game.sections} confirmLabel={confirmLabel} onSubmit={submitSection} />}
            {game.phase === 'SEAT_SELECT' && <SeatSelection venue={venue} seats={game.seats} selectedSection={game.selectedSection} totalSeats={config.totalSeats} openSeats={game.openSeats} onSubmit={submitSeat} />}
            {game.phase === 'ROUND_CLEAR' && lastTimes && (
              <section className="practice-panel">
                <p className="practice-kicker">ROUND CLEAR</p>
                <h2>라운드 {game.round} 성공</h2>
                <h3>소요 시간</h3>
                <p className="practice-clear-time">{formatTime(lastTimes.totalMs)}</p>
                <RoundTimeTable times={lastTimes} />
                <button className="practice-primary" onClick={nextRound}>다음 라운드</button>
              </section>
            )}
            {game.phase === 'GAME_OVER' && (
              <GameOverDialog history={game.history} best={game.best} newRecord={game.newRecord}
                onRestart={() => start({ venueId: game.venueId, siteId: game.siteId, mode: game.mode })} onChooseVenue={chooseVenue} />
            )}
            {game.message && game.phase !== 'GAME_OVER' && <p role="alert" className="practice-message">{game.message}</p>}
          </>
        )}
        {(loading || contentMessage) && <p role="status" className="practice-content-status">{loading ? '연습 콘텐츠를 불러오는 중' : contentMessage}</p>}
        <p className="practice-disclaimer">실전 연습용이며 실제 예매가 되지 않습니다.</p>
      </div>
    </div>
  );
}
