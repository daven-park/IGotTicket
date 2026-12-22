import { useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { SITE_PRESETS, VENUES, nextStep, challengeVenueForRound, type VenueId, type SiteId, type GameMode } from '../features/practice/engine';
import {
  CaptchaPanel, GameOverDialog, PosterPuzzle, RoundTimeTable, SeatSelection, formatTime,
} from '../features/practice/PracticePanels';
import { usePracticeGame } from '../features/practice/usePracticeGame';
import { usePracticeContent } from '../features/practice/usePracticeContent';
import { DateSelection, SectionSelection } from '../features/practice/FlowSelections';
import { usePracticeBackend } from '../features/practice/usePracticeBackend';
import { PracticeRanking, PracticeRegistration, UploadFeedback } from '../features/practice/PracticeBackendPanels';
import { bestForUpload, clearContinuation, readContinuation, resultRequest, saveContinuation, uploadKey, type PracticeContinuation } from '../features/practice/practiceContinuation';
import type { PracticeScope } from '../api/practice';
import { PRACTICE_STEP_LABELS, PracticeReady } from '../features/practice/PracticeReady';
import './Practice.css';

export default function Practice() {
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  const rawSeed = searchParams.get('seed');
  const seed = rawSeed !== null && rawSeed.trim() !== '' && Number.isFinite(Number(rawSeed)) ? Number(rawSeed) : undefined;
  const [continuation] = useState(() => searchParams.get('practiceResume') === '1' ? readContinuation() : undefined);
  const [venueId, setVenueId] = useState<VenueId>(continuation?.scope.venueId ?? 'kspo-dome');
  const [siteId, setSiteId] = useState<SiteId>(continuation?.scope.siteId ?? 'basic');
  const [mode, setMode] = useState<GameMode>(continuation?.scope.mode ?? (searchParams.get('mode') === 'challenge' ? 'challenge' : 'practice'));
  const [competition, setCompetition] = useState(continuation?.kind === 'start' && continuation.competition === true);
  const compete = mode === 'practice' && competition;
  const [continuationError, setContinuationError] = useState('');
  const resumed = useRef(false);
  const contentVenueId = mode === 'challenge' ? challengeVenueForRound(1) : venueId;
  const { content, byVenue, loading, message: contentMessage } = usePracticeContent(contentVenueId, mode === 'challenge');
  const { game, config, start, submitCaptcha, submitPuzzle, submitDate, submitSection, submitSeat, backToSections, nextRound, chooseVenue } = usePracticeGame(seed);
  const readyScope: PracticeScope = { mode, siteId, venueId: mode === 'challenge' ? null : venueId };
  const scope: PracticeScope = game.phase === 'READY' ? readyScope : {
    mode: game.mode, siteId: game.siteId, venueId: game.mode === 'challenge' ? null : game.venueId,
  };
  const backend = usePracticeBackend(scope);
  const { pointsStatus, pointsGranted, today } = backend.uploadState;
  const uploadRecord = game.phase === 'GAME_OVER' ? bestForUpload(scope, game.best) : undefined;
  const uploadRequest = resultRequest(scope, uploadRecord);
  const registeredChallenge = game.mode === 'challenge' && backend.userId !== null
    && uploadRequest !== null && backend.registeredKey === uploadKey(uploadRequest);
  const showChallengePoints = registeredChallenge && pointsGranted !== undefined;

  function beginGame(): void {
    start({ venueId: contentVenueId, siteId, mode, sourceContent: content, byVenue, competition: compete });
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
      start({ venueId: contentVenueId, siteId, mode, sourceContent: content, byVenue, competition: compete });
    }
  }, [continuation, backend.userId, backend.upload, loading, searchParams, setSearchParams, contentVenueId, siteId, mode, content, byVenue, compete, start]);
  const venue = VENUES.find((entry) => entry.id === game.venueId)!;
  const remainingMs = Math.max(0, config.timeLimitMs - game.elapsedMs);
  const lastTimes = game.history[game.history.length - 1];
  const flow = SITE_PRESETS.find((preset) => preset.id === game.siteId)!;
  const ended = game.phase === 'GAME_OVER';
  const modeLabel = game.mode === 'challenge' ? '챌린지' : '연습';
  const flowLabel = `${modeLabel}, ${flow.name} 흐름`;
  const currentStep = flow.steps.findIndex((step) => step === (ended ? game.failedRound?.step : game.phase));
  const preview = game.nextRoundPreview;
  const confirmLabel = game.phase === 'READY' || game.phase === 'ROUND_CLEAR' || game.phase === 'GAME_OVER'
    ? '다음' : nextStep(flow.steps, game.phase) === null ? '예매하기' : '다음';

  return (
    <div className="practice-game">
      <div className={game.phase === 'READY' ? 'practice-content' : 'practice-content practice-playing'}>
        {game.phase === 'READY' ? (
          <PracticeReady venueId={venueId} siteId={siteId} mode={mode} loading={loading} scope={readyScope} backend={backend} onSelectVenue={setVenueId} onSelectSite={setSiteId} onSelectMode={setMode}
            competition={competition} onCompetition={setCompetition} onStart={beginGame}
            onLogin={() => backend.userId !== null ? beginGame() : loginToContinue({ kind: 'start', scope: readyScope, ...(compete && { competition: true }), issuedAt: Date.now() })}>
            <UploadFeedback state={backend.uploadState} onRetry={backend.uploadState.request ? () => { void backend.upload(backend.uploadState.request!); } : undefined} />
          </PracticeReady>
        ) : (
          <div className="practice-round-screen" inert={ended} aria-hidden={ended || undefined}>
            <div className="practice-hud">
              <span className="practice-round-number" data-testid="practice-round"><b>라운드 {game.round}</b> <small>{config.totalSeats.toLocaleString('ko-KR')}석</small></span>
              <p className="practice-venue">{flowLabel}, <span data-testid="practice-venue">{venue.name}</span></p>
              <div className="practice-time">
                <span aria-hidden="true">TIME</span>
                <div className="practice-time-track" aria-hidden="true"><div style={{ width: `${100 * remainingMs / config.timeLimitMs}%` }} /></div>
                <span className="practice-timer" role="timer" aria-label="남은 시간">{formatTime(remainingMs)}</span>
              </div>
            </div>
            <ol className="practice-stage-list" aria-label="라운드 단계" role="list">
              {flow.steps.map((step, index) => {
                const done = index < currentStep || game.phase === 'ROUND_CLEAR';
                return (
                  <li key={step} aria-current={index === currentStep ? 'step' : undefined} data-complete={done}>
                    <span>{PRACTICE_STEP_LABELS[step]}</span>
                    {index !== currentStep && <span className="sr-only">{done ? '완료' : '대기'}</span>}
                  </li>
                );
              })}
            </ol>
            {game.phase === 'DATE_SELECT' && <DateSelection target={game.dateTarget} confirmLabel={confirmLabel} onSubmit={submitDate} />}
            {game.phase === 'CAPTCHA' && <CaptchaPanel code={game.captcha} seedMode={seed !== undefined} onSubmit={submitCaptcha} />}
            {game.phase === 'POSTER_PUZZLE' && <PosterPuzzle target={game.puzzleTarget} poster={game.poster} confirmLabel={confirmLabel} seedMode={seed !== undefined} onSubmit={submitPuzzle} />}
            {game.phase === 'SECTION_SELECT' && <SectionSelection sections={game.sections} seats={game.seats} confirmLabel={confirmLabel} onSubmit={submitSection} />}
            {(game.phase === 'SEAT_SELECT' || game.failedRound?.step === 'SEAT_SELECT') && <SeatSelection
              key={game.openSeats.length} onBack={game.mode === 'practice' && game.selectedSection !== null ? backToSections : undefined}
              venue={venue} seats={game.seats} selectedSection={game.selectedSection} totalSeats={config.totalSeats} openSeats={game.openSeats} onSubmit={submitSeat} />}
            {game.phase === 'ROUND_CLEAR' && lastTimes && (
              <section className="practice-panel">
                <p className="practice-kicker">ROUND CLEAR</p>
                <h2>라운드 {game.round} 성공</h2>
                <h3>소요 시간</h3>
                <p className="practice-clear-time">{formatTime(lastTimes.totalMs)} / {formatTime(config.timeLimitMs)}</p>
                {preview && <p className="practice-round-preview">다음 라운드: {preview.totalSeats.toLocaleString('ko-KR')}석, 제한 시간 {formatTime(preview.timeLimitMs)}, {VENUES.find((entry) => entry.id === preview.venueId)!.name}</p>}
                <RoundTimeTable times={lastTimes} />
                <button className="practice-primary" onClick={nextRound}>다음 라운드</button>
              </section>
            )}
            {game.message && !ended && <p role="alert" className="practice-message">{game.message}</p>}
          </div>
        )}
        {ended && (
          <GameOverDialog history={game.history} best={game.best} newRecord={game.newRecord}
            round={game.round} failedRound={game.failedRound}
            failedStepLabel={game.failedRound && PRACTICE_STEP_LABELS[game.failedRound.step]}
            flowLabel={flowLabel} points={showChallengePoints ? pointsGranted : undefined}
            ranking={<PracticeRanking ranking={backend.ranking} scope={scope} />}
            realLink={<Link to="/real">실전 모의 티켓팅</Link>}
            onRestart={() => start({ venueId: game.venueId, siteId: game.siteId, mode: game.mode, ...(compete && { competition: true }) })} onChooseVenue={chooseVenue}>
            <PracticeRegistration request={uploadRequest} authenticated={backend.userId !== null} state={backend.uploadState} onRegister={registerResult} />
            {registeredChallenge && pointsStatus === 'PENDING'
              && <p className="practice-points-status" role="status">포인트 지급 처리 중</p>}
            {showChallengePoints && (
              <div className="practice-points-status">
                {today ? <p>오늘 챌린지 {today.challengeGranted}P / {today.challengeCap}P</p> : (
                  <p role="status">{today === null ? '오늘 챌린지 포인트를 불러오지 못했습니다.' : '오늘 챌린지 포인트를 불러오는 중'}</p>
                )}
              </div>
            )}
          </GameOverDialog>
        )}
        {continuationError && <p role="alert" className="practice-message">{continuationError}</p>}
        {(loading || contentMessage) && <p role="status" className="practice-content-status">{loading ? '연습 콘텐츠를 불러오는 중' : contentMessage}</p>}
        <p className="practice-disclaimer">실전 연습용이며 실제 예매가 되지 않습니다.</p>
      </div>
    </div>
  );
}
