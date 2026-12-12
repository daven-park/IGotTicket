import { useEffect, useRef, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { SITE_PRESETS, VENUES, nextStep, CHALLENGE_VENUE_ORDER, challengeVenueForRound, type VenueId, type SiteId, type GameMode } from '../features/practice/engine';
import {
  CaptchaPanel, GameOverDialog, PosterPuzzle, RoundTimeTable, SeatSelection, formatTime,
} from '../features/practice/PracticePanels';
import { usePracticeGame } from '../features/practice/usePracticeGame';
import { usePracticeContent } from '../features/practice/usePracticeContent';
import { DateSelection, SectionSelection } from '../features/practice/FlowSelections';
import { usePracticeBackend } from '../features/practice/usePracticeBackend';
import { PracticeBackendPanels, PracticeRegistration, UploadFeedback } from '../features/practice/PracticeBackendPanels';
import { bestForUpload, clearContinuation, readContinuation, resultRequest, saveContinuation, uploadKey, type PracticeContinuation } from '../features/practice/practiceContinuation';
import type { PracticeScope } from '../api/practice';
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
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  const rawSeed = searchParams.get('seed');
  const seed = rawSeed !== null && rawSeed.trim() !== '' && Number.isFinite(Number(rawSeed)) ? Number(rawSeed) : undefined;
  const [continuation] = useState(() => searchParams.get('practiceResume') === '1' ? readContinuation() : undefined);
  const [venueId, setVenueId] = useState<VenueId>(continuation?.scope.venueId ?? 'kspo-dome');
  const [siteId, setSiteId] = useState<SiteId>(continuation?.scope.siteId ?? 'basic');
  const [mode, setMode] = useState<GameMode>(continuation?.scope.mode ?? 'practice');
  const [continuationError, setContinuationError] = useState('');
  const resumed = useRef(false);
  const contentVenueId = mode === 'challenge' ? challengeVenueForRound(1) : venueId;
  const { content, byVenue, loading, message: contentMessage } = usePracticeContent(contentVenueId, mode === 'challenge');
  const { game, config, start, submitCaptcha, submitPuzzle, submitDate, submitSection, submitSeat, nextRound, chooseVenue } = usePracticeGame(seed);
  const readyScope: PracticeScope = { mode, siteId, venueId: mode === 'challenge' ? null : venueId };
  const scope: PracticeScope = game.phase === 'READY' ? readyScope : {
    mode: game.mode, siteId: game.siteId, venueId: game.mode === 'challenge' ? null : game.venueId,
  };
  const backend = usePracticeBackend(scope);
  const { pointsGranted, today } = backend.uploadState;
  const uploadRecord = game.phase === 'GAME_OVER' ? bestForUpload(scope, game.best) : undefined;
  const uploadRequest = resultRequest(scope, uploadRecord);
  const showChallengePoints = game.mode === 'challenge' && backend.userId !== null && pointsGranted !== undefined
    && uploadRequest !== null && backend.registeredKey === uploadKey(uploadRequest);

  function beginGame(): void {
    start({ venueId: contentVenueId, siteId, mode, sourceContent: content, byVenue });
  }

  function loginToContinue(action: PracticeContinuation): void {
    if (!saveContinuation(action)) {
      setContinuationError('로그인 복귀 정보를 보관하지 못했습니다. 이 화면에서 다시 시도해 주세요.');
      return;
    }
    const returnSearch = new URLSearchParams(searchParams);
    returnSearch.set('practiceResume', '1');
    navigate('/login', { state: { from: { pathname: '/practice', search: `?${returnSearch}` } } });
  }

  function registerResult(): void {
    if (!uploadRequest || !uploadRecord) return;
    if (backend.userId !== null) {
      void backend.upload(uploadRequest);
      return;
    }
    loginToContinue({ kind: 'upload', scope, record: uploadRecord, issuedAt: Date.now() });
  }

  useEffect(() => {
    if (!continuation || backend.userId === null || resumed.current || (continuation.kind === 'start' && loading)) return;
    if (!clearContinuation()) {
      setContinuationError('로그인 복귀 요청을 완료하지 못했습니다. 다시 등록해 주세요.');
      return;
    }
    resumed.current = true;
    const remainingSearch = new URLSearchParams(searchParams);
    remainingSearch.delete('practiceResume');
    setSearchParams(remainingSearch, { replace: true });
    if (continuation.kind === 'upload') {
      const request = resultRequest(continuation.scope, bestForUpload(continuation.scope, continuation.record));
      if (request) void backend.upload(request);
    } else {
      start({ venueId: contentVenueId, siteId, mode, sourceContent: content, byVenue });
    }
  }, [continuation, backend.userId, backend.upload, loading, searchParams, setSearchParams, contentVenueId, siteId, mode, content, byVenue, start]);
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
            onStart={beginGame}
            onLogin={() => backend.userId !== null ? beginGame() : loginToContinue({ kind: 'start', scope: readyScope, issuedAt: Date.now() })} />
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
                onRestart={() => start({ venueId: game.venueId, siteId: game.siteId, mode: game.mode })} onChooseVenue={chooseVenue}>
                <PracticeRegistration request={uploadRequest} authenticated={backend.userId !== null} state={backend.uploadState} onRegister={registerResult} />
                {showChallengePoints && (
                  <div className="practice-registration">
                    <p>획득 포인트 {pointsGranted}P</p>
                    {today ? <p>오늘 챌린지 {today.challengeGranted}P / {today.challengeCap}P</p> : (
                      <p role="status">{today === null ? '오늘 챌린지 포인트를 불러오지 못했습니다.' : '오늘 챌린지 포인트를 불러오는 중'}</p>
                    )}
                  </div>
                )}
                <PracticeBackendPanels ranking={backend.ranking} records={backend.records} authenticated={backend.userId !== null} />
              </GameOverDialog>
            )}
            {game.message && game.phase !== 'GAME_OVER' && <p role="alert" className="practice-message">{game.message}</p>}
          </>
        )}
        {game.phase === 'READY' && (
          <>
            <UploadFeedback state={backend.uploadState} onRetry={backend.uploadState.request ? () => { void backend.upload(backend.uploadState.request!); } : undefined} />
            <PracticeBackendPanels ranking={backend.ranking} records={backend.records} authenticated={backend.userId !== null} />
          </>
        )}
        {continuationError && <p role="alert" className="practice-message">{continuationError}</p>}
        {(loading || contentMessage) && <p role="status" className="practice-content-status">{loading ? '연습 콘텐츠를 불러오는 중' : contentMessage}</p>}
        <p className="practice-disclaimer">실전 연습용이며 실제 예매가 되지 않습니다.</p>
      </div>
    </div>
  );
}
