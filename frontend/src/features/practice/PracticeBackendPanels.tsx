import type { MyRecords, PracticeResultRequest, PracticeScope, RankingEntry, RankingResponse } from '../../api/practice';
import { SITE_PRESETS, VENUES } from './engine';
import { formatTime } from './PracticePanels';
import { uploadKey } from './practiceContinuation';
import type { UploadState } from './usePracticeBackend';

interface RemoteData<T> {
  data: T;
  loading: boolean;
  error: string;
}

export function rankingRows(items: RankingEntry[], me?: RankingEntry | null): RankingEntry[] {
  return me && items.every((entry) => entry.rank !== me.rank) ? [...items, me] : items;
}

export function PracticeRanking({ ranking, scope }: { ranking: RemoteData<RankingResponse | null>; scope: PracticeScope }) {
  const me = ranking.data?.me;
  const rows = rankingRows(ranking.data?.items ?? [], me);
  return (
    <section className="practice-score-card" aria-label="공개 랭킹">
      <h2 className="practice-kicker">RANKING</h2>
      <p className="practice-note">THIS WEEK</p>
      <p className="practice-note">{practiceScopeLabel(scope)}</p>
      {ranking.loading ? <p>랭킹을 불러오는 중</p> : ranking.error ? <p>{ranking.error}</p> : (
        <table className="practice-record-table" aria-label="랭킹">
          <thead><tr><th scope="col">순위</th><th scope="col">플레이어</th><th scope="col">도달 라운드</th><th scope="col">소요 시간</th></tr></thead>
          <tbody>
            {rows.map((entry) => {
              const personal = entry.rank === me?.rank;
              return (
                <tr key={entry.rank} className={personal ? 'bg-[#9e0000] font-bold text-white' : undefined}>
                  <td>{entry.rank}</td><td>{entry.nickname}{personal && <> <span>(나)</span></>}</td>
                  <td>{entry.reachedRound}라운드</td><td>{formatTime(entry.totalMs)}</td>
                </tr>
              );
            })}
            {rows.length === 0 && <tr><td colSpan={4}>등록된 기록이 없습니다.</td></tr>}
          </tbody>
        </table>
      )}
      <p className="practice-note">도달 라운드가 높은 순, 같으면 누적 시간이 짧은 순</p>
    </section>
  );
}

export function PracticeServerRecords({ records }: { records: RemoteData<MyRecords> }) {
  return (
    <section className="practice-score-card" aria-label="내 서버 기록">
      <h2 className="practice-kicker">내 서버 기록</h2>
      {records.loading ? <p>내 기록을 불러오는 중</p> : records.error ? <p>{records.error}</p> : (
        <table className="practice-record-table" aria-label="내 기록">
          <thead><tr><th scope="col">플레이 조건</th><th scope="col">최고 기록</th><th scope="col">누적 시간</th></tr></thead>
          <tbody>
            {Object.entries(records.data).map(([key, record]) => {
              const [mode, site, venue] = key.split(':');
              return (
                <tr key={key}>
                  <th scope="row">{recordLabel(mode, site, venue)}</th><td>{record.round}라운드</td><td>{formatTime(record.totalMs)}</td>
                </tr>
              );
            })}
            {Object.keys(records.data).length === 0 && <tr><td colSpan={3}>등록된 내 기록이 없습니다.</td></tr>}
          </tbody>
        </table>
      )}
    </section>
  );
}

export function practiceScopeLabel({ mode, siteId, venueId }: PracticeScope): string {
  return recordLabel(mode, siteId, venueId ?? 'all');
}

function recordLabel(mode: string, siteId: string, venueId: string): string {
  const modeName = mode === 'challenge' ? '챌린지' : '연습';
  const siteName = SITE_PRESETS.find((preset) => preset.id === siteId)?.name ?? siteId;
  const venueName = venueId === 'all' ? '전체 공연장' : VENUES.find((venue) => venue.id === venueId)?.name ?? venueId;
  return [modeName, siteName, venueName].join(', ');
}

export function UploadFeedback({ state, onRetry }: { state: UploadState; onRetry?: () => void }) {
  if (state.status === 'idle') return null;
  return (
    <div className="practice-upload-feedback">
      {state.status === 'uploading' && <p role="status">랭킹 등록 중</p>}
      {state.status === 'success' && <p role="status">랭킹 등록 완료</p>}
      {state.status === 'error' && (
        <><p role="alert">랭킹 등록에 실패했습니다. 다시 시도해 주세요.</p>{onRetry && <button onClick={onRetry}>등록 다시 시도</button>}</>
      )}
    </div>
  );
}

export function PracticeRegistration({ request, authenticated, state, onRegister }: {
  request: PracticeResultRequest | null; authenticated: boolean; state: UploadState; onRegister: () => void;
}) {
  const matches = request !== null && state.request !== null && uploadKey(request) === uploadKey(state.request);
  const registered = matches && state.status === 'success';
  const uploading = state.status === 'uploading';
  return (
    <section className="practice-registration" aria-label="랭킹 등록">
      <p>이 기록을 랭킹에 등록할까요?</p>
      {!request && <p>등록 가능한 완료 기록이 없습니다.</p>}
      <button disabled={!request || uploading || registered} onClick={onRegister}>
        {registered ? '등록 완료' : uploading ? '등록 중' : authenticated ? '랭킹 등록' : '랭킹 등록하기'}
      </button>
      {matches && <UploadFeedback state={state} />}
    </section>
  );
}
