import type { ReactNode } from 'react';
import type { PracticeScope } from '../../api/practice';
import {
  CHALLENGE_VENUE_ORDER, CHALLENGE_VENUE_ROUNDS, getRoundConfig, SITE_PRESETS, VENUES,
  type FlowStep, type GameMode, type SiteId, type VenueId,
} from './engine';
import { PracticeRanking, PracticeServerRecords, practiceScopeLabel } from './PracticeBackendPanels';
import { formatTime } from './PracticePanels';
import { bestForUpload, scopeKey } from './practiceContinuation';
import type { usePracticeBackend } from './usePracticeBackend';

export const PRACTICE_STEP_LABELS: Record<FlowStep, string> = {
  DATE_SELECT: '회차', CAPTCHA: '보안문자', POSTER_PUZZLE: '포스터 퍼즐', SECTION_SELECT: '구역', SEAT_SELECT: '좌석',
};

const LEVEL_ROUNDS = [1, 2, 3, 4, 5, 6, 7];

export function PracticeReady({ competition, onCompetition, venueId, siteId, mode, loading, scope, backend, children, onSelectVenue, onSelectSite, onSelectMode, onStart, onLogin }: {
  competition: boolean; onCompetition: (enabled: boolean) => void;
  venueId: VenueId; siteId: SiteId; mode: GameMode; loading: boolean; scope: PracticeScope;
  backend: ReturnType<typeof usePracticeBackend>; children: ReactNode;
  onSelectVenue: (id: VenueId) => void; onSelectSite: (id: SiteId) => void;
  onSelectMode: (mode: GameMode) => void; onStart: () => void; onLogin: () => void;
}) {
  const steps = SITE_PRESETS.find((preset) => preset.id === siteId)!.steps;
  const guest = backend.userId === null;
  const { data, loading: recordsLoading, error: recordsError } = backend.records;
  const record = guest ? bestForUpload(scope) : data[scopeKey(scope)];

  return (
    <div className="practice-start">
      <header>
        <p className="practice-kicker">SEAT GAME</p>
        <h1>좌석 게임</h1>
        <p>고른 예매 흐름의 단계를 제한 시간 안에 통과하는 라운드제 게임입니다. 매 라운드 무작위로 열리는 좌석 1~4개 중 하나를 예매하세요.</p>
      </header>
      <div className="practice-start-grid">
        <section className="practice-ready practice-score-card" aria-label="연습 설정">
          <fieldset className="practice-mode">
            <legend aria-label="게임 모드">MODE</legend>
            <div className="practice-choices">
              <button aria-label="연습 모드" aria-describedby="practice-mode-help" aria-pressed={mode === 'practice'} onClick={() => onSelectMode('practice')}>
                <b>연습 모드</b><span id="practice-mode-help">공연장 하나를 고정해 반복</span>
              </button>
              <button aria-label="챌린지 모드" aria-describedby="challenge-mode-help" aria-pressed={mode === 'challenge'} onClick={() => onSelectMode('challenge')}>
                <b>챌린지 모드</b><span id="challenge-mode-help">두 라운드마다 더 큰 공연장</span>
              </button>
            </div>
          </fieldset>
          <fieldset className="practice-flow">
            <legend aria-label="예매 흐름">FLOW</legend>
            <div className="practice-choices">
              {SITE_PRESETS.map((preset) => (
                <button key={preset.id} aria-pressed={preset.id === siteId} onClick={() => onSelectSite(preset.id)}>{preset.name}</button>
              ))}
            </div>
            <ol className="practice-flow-steps" aria-label="예매 흐름 단계">
              {steps.map((step, index) => <li key={step}><span>{index + 1}</span>{PRACTICE_STEP_LABELS[step]}</li>)}
            </ol>
          </fieldset>
          {mode === 'practice' ? (
            <fieldset className="practice-venue-choices">
              <legend aria-label="공연장">VENUE</legend>
              <div className="practice-choices">
                {CHALLENGE_VENUE_ORDER.map((id) => {
                  const venue = VENUES.find((entry) => entry.id === id)!;
                  return (
                    <button key={venue.id} aria-label={venue.name} aria-describedby={`${venue.id}-capacity`} aria-pressed={venue.id === venueId} onClick={() => onSelectVenue(venue.id)}>
                      <b>{venue.name}</b><span id={`${venue.id}-capacity`}>약 {venue.capacity.toLocaleString('ko-KR')}석</span>
                    </button>
                  );
                })}
              </div>
            </fieldset>
          ) : (
            <section className="practice-challenge-guide" aria-label="챌린지 공연장 변화">
              <h2 className="practice-kicker">VENUE</h2>
              <p className="practice-venue-order" data-testid="practice-challenge-order">{CHALLENGE_VENUE_ORDER.map((id) => VENUES.find((venue) => venue.id === id)!.name).join(' → ')}</p>
              <p className="practice-note">챌린지는 {CHALLENGE_VENUE_ROUNDS}라운드마다 더 큰 공연장으로 자동 전환됩니다.</p>
            </section>
          )}
          {mode === 'practice' && (
            <label className="practice-competition">
              <input type="checkbox" checked={competition} onChange={(event) => onCompetition(event.target.checked)} />
              <span><b>모의 선점 연습</b><span className="practice-note">남은 좌석이 2석 이상이면 매 라운드 첫 좌석을 다른 사람이 먼저 가져갑니다. 시간 안에 다시 선택하세요.</span></span>
            </label>
          )}
          <div className="practice-actions">
            <button className="practice-primary" onClick={onStart} disabled={loading}>익명으로 시작</button>
            <button onClick={onLogin} disabled={!guest && loading} >랭킹 등록하기</button>
          </div>
          <p className="practice-note">익명 최고 기록은 이 기기에 저장됩니다. 로그인하면 같은 설정으로 시작하고, 게임 종료 후 최고 기록을 랭킹에 등록할 수 있습니다. 챌린지 기록을 등록하면 완료 라운드에 따라 포인트를 받습니다.</p>
          {children}
        </section>
        <aside className="practice-start-records" aria-label="좌석 게임 기록과 레벨">
          <section className="practice-score-card practice-best-card" aria-label="내 최고 기록">
            <h2 className="practice-kicker">MY BEST</h2>
            {guest || (!recordsLoading && !recordsError) ? record ? (
              <p className="practice-best-value"><span>ROUND {record.round}</span> <span>{formatTime(record.totalMs)}</span></p>
            ) : <p>등록된 내 기록이 없습니다.</p> : <p>{recordsLoading ? '내 기록을 불러오는 중' : recordsError}</p>}
            <p className="practice-note">{practiceScopeLabel(scope)}</p>
          </section>
          <PracticeRanking ranking={backend.ranking} scope={scope} />
          <section className="practice-score-card" aria-label="레벨 안내">
            <h2 className="practice-kicker">LEVELS</h2>
            <table className="practice-record-table" aria-label="기본 연습 레벨">
              <thead><tr><th scope="col">라운드</th><th scope="col">전체 좌석</th><th scope="col">제한 시간</th></tr></thead>
              <tbody>
                {LEVEL_ROUNDS.map((round) => {
                  const { totalSeats, timeLimitMs } = getRoundConfig(round);
                  return <tr key={round}><th scope="row">R{round}{round === LEVEL_ROUNDS[LEVEL_ROUNDS.length - 1] ? '+' : ''}</th><td>{totalSeats.toLocaleString('ko-KR')}석</td><td>{formatTime(timeLimitMs)}</td></tr>;
                })}
              </tbody>
            </table>
            <p className="practice-note">연습 모드 기준입니다. 실제 좌석표가 라운드 좌석 수보다 작으면 선택한 공연장의 구역 비율로 좌석을 배치합니다.</p>
          </section>
          {!guest && <PracticeServerRecords records={backend.records} />}
        </aside>
      </div>
    </div>
  );
}
