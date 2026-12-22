import { act, cleanup, renderHook, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { getMyRecords, getPracticePointsStatus, getRanking, postResult, type PracticeScope, type PracticeResultRequest, type RankingResponse } from '../../api/practice';
import { getMyPoints } from '../../api/points';
import { useAuthStore } from '../../store/authStore';
import { usePracticeBackend } from './usePracticeBackend';

vi.mock('../../api/practice', () => ({ getMyRecords: vi.fn(), getPracticePointsStatus: vi.fn(), getRanking: vi.fn(), postResult: vi.fn() }));
vi.mock('../../api/points', () => ({ getMyPoints: vi.fn() }));
const scope: PracticeScope = { mode: 'practice', siteId: 'basic', venueId: 'kspo-dome' };
const request: PracticeResultRequest = { ...scope, reachedRound: 2, totalMs: 1234 };
const ranking: RankingResponse = { ...scope, period: 'WEEK_KST', generatedAt: '', items: [] };
function login(id = 1) { useAuthStore.setState({ accessToken: 'test-session', user: { id, name: '테스터', email: 'test@example.com', role: 'USER', createdAt: '' } }); }
function deferred<T>() { let resolve!: (value: T) => void; let reject!: () => void; const promise = new Promise<T>((yes, no) => { resolve = yes; reject = () => no(new Error()); }); return { promise, resolve, reject }; }
beforeEach(() => { localStorage.clear(); vi.resetAllMocks(); useAuthStore.getState().clearAuth(); vi.mocked(getRanking).mockResolvedValue(ranking); vi.mocked(getMyRecords).mockResolvedValue({ 'practice:basic:kspo-dome': { round: 2, totalMs: 1234 } }); vi.mocked(postResult).mockResolvedValue({ id: 1, bestUpdated: true, pointsGranted: 0 }); });
afterEach(cleanup);

it('GCTX-05 showsSavedResultWhilePointsArePending and refreshesBalanceWhenPointsSettle', async () => {
  login();
  const challenge: PracticeResultRequest = { ...request, mode: 'challenge', venueId: null };
  const settlement = deferred<{ pointsStatus: 'SETTLED'; pointsGranted: number }>();
  vi.mocked(postResult).mockResolvedValue({ id: 19, bestUpdated: true, pointsStatus: 'PENDING' });
  vi.mocked(getPracticePointsStatus).mockReturnValue(settlement.promise);
  vi.mocked(getMyPoints).mockRejectedValue(new Error());
  const { result } = renderHook(() => usePracticeBackend(challenge));

  await act(() => result.current.upload(challenge));
  expect(result.current.registeredKey).toBeTruthy();
  expect(result.current.uploadState).toMatchObject({ status: 'success', pointsStatus: 'PENDING' });
  expect(getMyPoints).not.toHaveBeenCalled();
  expect(getPracticePointsStatus).toHaveBeenCalledWith(19);

  await act(async () => { settlement.resolve({ pointsStatus: 'SETTLED', pointsGranted: 0 }); });
  expect(result.current.uploadState).toMatchObject({ pointsStatus: 'SETTLED', pointsGranted: 0 });
  expect(getMyPoints).toHaveBeenCalledOnce();
});

it('GCTX-05 retriesPendingStatusAndStopsAfterLeaving', async () => {
  vi.useFakeTimers();
  try {
    login();
    const challenge: PracticeResultRequest = { ...request, mode: 'challenge', venueId: null };
    const last = deferred<{ pointsStatus: 'SETTLED'; pointsGranted: number }>();
    vi.mocked(postResult).mockResolvedValue({ id: 23, bestUpdated: true, pointsStatus: 'PENDING' });
    vi.mocked(getPracticePointsStatus).mockResolvedValueOnce({ pointsStatus: 'PENDING' })
      .mockRejectedValueOnce(new Error()).mockReturnValueOnce(last.promise);
    const { result, unmount } = renderHook(() => usePracticeBackend(challenge));
    await act(() => result.current.upload(challenge));
    await act(() => vi.advanceTimersByTimeAsync(1000));
    await act(() => vi.advanceTimersByTimeAsync(3000));
    expect(getPracticePointsStatus).toHaveBeenCalledTimes(3);
    unmount();
    await act(async () => { last.resolve({ pointsStatus: 'SETTLED', pointsGranted: 20 }); });
    expect(getMyPoints).not.toHaveBeenCalled();
  } finally {
    vi.useRealTimers();
  }
});

it('GCTX-05 doesNotOverwriteNewerSubmissionWithLatePoints', async () => {
  login();
  const challenge: PracticeResultRequest = { ...request, mode: 'challenge', venueId: null };
  const balance = deferred<Awaited<ReturnType<typeof getMyPoints>>>();
  const second = deferred<{ pointsStatus: 'SETTLED'; pointsGranted: number }>();
  vi.mocked(postResult)
    .mockResolvedValueOnce({ id: 1, bestUpdated: true, pointsStatus: 'PENDING' })
    .mockResolvedValueOnce({ id: 2, bestUpdated: true, pointsStatus: 'PENDING' });
  vi.mocked(getPracticePointsStatus)
    .mockResolvedValueOnce({ pointsStatus: 'SETTLED', pointsGranted: 20 }).mockReturnValueOnce(second.promise);
  vi.mocked(getMyPoints).mockReturnValueOnce(balance.promise);
  const { result } = renderHook(() => usePracticeBackend(challenge));
  await act(() => result.current.upload(challenge));
  expect(result.current.uploadState.pointsStatus).toBe('SETTLED');
  await act(() => result.current.upload({ ...challenge, reachedRound: 3 }));
  await act(async () => { balance.reject(); });
  expect(result.current.uploadState).toMatchObject({ resultId: 2, pointsStatus: 'PENDING' });
  expect(result.current.uploadState.today).toBeUndefined();
});

it('GCTX-05 ignoresPointsAfterLeavingDuringBalanceRefresh', async () => {
  login();
  const challenge: PracticeResultRequest = { ...request, mode: 'challenge', venueId: null };
  const balance = deferred<Awaited<ReturnType<typeof getMyPoints>>>();
  vi.mocked(postResult).mockResolvedValue({ id: 1, bestUpdated: true, pointsStatus: 'PENDING' });
  vi.mocked(getPracticePointsStatus).mockResolvedValue({ pointsStatus: 'SETTLED', pointsGranted: 20 });
  vi.mocked(getMyPoints).mockReturnValueOnce(balance.promise);
  const dispatch = vi.spyOn(window, 'dispatchEvent');
  const { result, unmount } = renderHook(() => usePracticeBackend(challenge));
  await act(() => result.current.upload(challenge));
  expect(getMyPoints).toHaveBeenCalledOnce();
  unmount();
  await act(async () => { balance.resolve({ balance: 20, today: {
    challengeGranted: 20, gameGranted: 20, challengeCap: 300, personalPaidRounds: 0,
    personalCap: 5, betsPlaced: 0, betCap: 5,
  } }); });
  expect(dispatch).not.toHaveBeenCalled();
  dispatch.mockRestore();
});

describe('UIR-PT-04 challenge registration', () => {
  it('reuses the submission id when retrying the same registration', async () => {
    login();
    vi.mocked(getMyPoints).mockRejectedValue(new Error());
    const challenge: PracticeResultRequest = { ...request, mode: 'challenge', venueId: null };
    vi.mocked(postResult).mockRejectedValueOnce(new Error());
    const { result } = renderHook(() => usePracticeBackend(challenge));

    await act(() => result.current.upload(challenge));
    expect(result.current.uploadState.status).toBe('error');
    const first = vi.mocked(postResult).mock.calls[0][0];
    expect(first).toEqual({ ...challenge, submissionId: expect.stringMatching(
      /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/,
    ) });

    await act(() => result.current.upload({ ...challenge }));
    expect(postResult).toHaveBeenNthCalledWith(2, first);
    expect(result.current.uploadState.status).toBe('success');

    await act(() => result.current.upload(challenge));
    expect(postResult).toHaveBeenNthCalledWith(3, { ...first, submissionId: expect.any(String) });
    expect(postResult).not.toHaveBeenNthCalledWith(3, first);
  });

  it('reuses a pending submission id across remounts and clears it on success', async () => {
    login();
    vi.mocked(getMyPoints).mockRejectedValue(new Error());
    const challenge: PracticeResultRequest = { ...request, mode: 'challenge', venueId: null };
    vi.mocked(postResult).mockRejectedValueOnce(new Error());
    const first = renderHook(() => usePracticeBackend(challenge));
    await act(() => first.result.current.upload(challenge));
    const pending = vi.mocked(postResult).mock.calls[0][0];
    first.unmount();

    const retried = renderHook(() => usePracticeBackend(challenge));
    await act(() => retried.result.current.upload(challenge));
    expect(postResult).toHaveBeenNthCalledWith(2, pending);
    retried.unmount();

    const next = renderHook(() => usePracticeBackend(challenge));
    await act(() => next.result.current.upload(challenge));
    expect(postResult).not.toHaveBeenNthCalledWith(3, pending);
    expect(postResult).toHaveBeenNthCalledWith(3, { ...challenge, submissionId: expect.any(String) });
  });

  it('isolates pending submission ids by account and registration', async () => {
    login();
    vi.mocked(getMyPoints).mockRejectedValue(new Error());
    const challenge: PracticeResultRequest = { ...request, mode: 'challenge', venueId: null };
    const different = { ...challenge, totalMs: 4321 };
    vi.mocked(postResult).mockRejectedValue(new Error());
    const { result } = renderHook(() => usePracticeBackend(challenge));
    await act(() => result.current.upload(challenge));
    await act(() => result.current.upload(different));
    act(() => login(2));
    await act(() => result.current.upload(challenge));
    act(() => login(1));
    await act(() => result.current.upload(challenge));
    await act(() => result.current.upload(different));

    const ids = vi.mocked(postResult).mock.calls.map(([submission]) => submission.submissionId);
    expect(new Set(ids.slice(0, 3)).size).toBe(3);
    expect(ids.slice(3)).toEqual(ids.slice(0, 2));
  });

  it('reuses a submission id in memory when storage is unavailable', async () => {
    login();
    vi.mocked(getMyPoints).mockRejectedValue(new Error());
    const challenge: PracticeResultRequest = { ...request, mode: 'challenge', venueId: null };
    const failStorage = () => { throw new Error('Blocked'); };
    const read = vi.spyOn(Storage.prototype, 'getItem').mockImplementation(failStorage);
    const write = vi.spyOn(Storage.prototype, 'setItem').mockImplementation(failStorage);
    const remove = vi.spyOn(Storage.prototype, 'removeItem').mockImplementation(failStorage);
    try {
      vi.mocked(postResult).mockRejectedValueOnce(new Error());
      const { result } = renderHook(() => usePracticeBackend(challenge));
      await act(() => result.current.upload(challenge));
      await act(() => result.current.upload(challenge));

      const [first, second] = vi.mocked(postResult).mock.calls;
      expect(first[0].submissionId).toEqual(expect.any(String));
      expect(second).toEqual(first);
      expect(result.current.uploadState.status).toBe('success');
    } finally {
      read.mockRestore();
      write.mockRestore();
      remove.mockRestore();
    }
  });
});

describe('PRAC-01·08·15·16 서버 기록 훅', () => {
  it('익명_조회와등록_공개랭킹만허용', async () => {
    // Given / When
    const { result } = renderHook(() => usePracticeBackend(scope));
    await waitFor(() => expect(result.current.ranking.loading).toBe(false));
    await act(() => result.current.upload(request));
    // Then
    expect(result.current.userId).toBeNull();
    expect(result.current.ranking.data).toEqual(ranking);
    expect(result.current.records.data).toEqual({});
    expect(getMyRecords).not.toHaveBeenCalled();
    expect(postResult).not.toHaveBeenCalled();
    expect(result.current.registeredKey).toBeNull();
  });

  it('로그인_업로드성공_중복차단과조회갱신', async () => {
    // Given
    login();
    const pending = deferred<Awaited<ReturnType<typeof postResult>>>();
    vi.mocked(postResult).mockReturnValue(pending.promise);
    const { result, rerender } = renderHook(({ filter }) => usePracticeBackend(filter), { initialProps: { filter: scope } });
    await waitFor(() => expect(result.current.records.loading).toBe(false));
    expect(result.current.records.data['practice:basic:kspo-dome'].round).toBe(2);
    // When
    let upload!: Promise<void>;
    act(() => { upload = result.current.upload(request); });
    expect(result.current.uploadState.status).toBe('uploading');
    await act(() => result.current.upload(request));
    expect(postResult).toHaveBeenCalledTimes(1);
    await act(async () => { pending.resolve({ id: 1, bestUpdated: true, pointsGranted: 0 }); await upload; });
    // Then
    expect(result.current.uploadState.status).toBe('success');
    expect(result.current.registeredKey).toContain('1234');
    await waitFor(() => expect(getMyRecords).toHaveBeenCalledTimes(2));
    expect(getRanking).toHaveBeenCalledTimes(2);
    rerender({ filter: { mode: 'challenge', siteId: 'basic', venueId: null } });
    expect(result.current.uploadState.status).toBe('idle');
    await waitFor(() => expect(result.current.ranking.loading).toBe(false));
    expect(getRanking).toHaveBeenLastCalledWith('challenge', 'basic', undefined, 'WEEK_KST');
    act(() => useAuthStore.getState().clearAuth());
    expect(result.current.records.data).toEqual({});
  });

  it('서버_조회와등록실패_오류표시후재시도', async () => {
    // Given
    login(); vi.mocked(getRanking).mockRejectedValue(new Error()); vi.mocked(getMyRecords).mockRejectedValue(new Error());
    vi.mocked(postResult).mockRejectedValueOnce(new Error());
    const { result } = renderHook(() => usePracticeBackend(scope));
    await waitFor(() => expect(result.current.records.error).toContain('내 기록'));
    expect(result.current.ranking.error).toContain('랭킹');
    // When / Then
    await act(() => result.current.upload(request));
    expect(result.current.uploadState.status).toBe('error');
    vi.mocked(getRanking).mockResolvedValue(ranking); vi.mocked(getMyRecords).mockResolvedValue({});
    await act(() => result.current.upload(request));
    expect(result.current.uploadState.status).toBe('success');
  });

  it.each(['resolve', 'reject'] as const)('오래된조회_%s_조건과계정변경후무시', async (finish) => {
    // Given
    login();
    const oldRanking = deferred<typeof ranking>(); const oldRecords = deferred<Awaited<ReturnType<typeof getMyRecords>>>();
    vi.mocked(getRanking).mockReturnValueOnce(oldRanking.promise); vi.mocked(getMyRecords).mockReturnValueOnce(oldRecords.promise);
    const { result, rerender } = renderHook(({ filter }) => usePracticeBackend(filter), { initialProps: { filter: scope } });
    // When
    act(() => login(2));
    rerender({ filter: { ...scope, siteId: 'nol' } });
    await waitFor(() => expect(result.current.records.loading).toBe(false));
    await act(async () => {
      if (finish === 'resolve') { oldRanking.resolve({ ...ranking, items: [{ rank: 1, nickname: 'old', reachedRound: 1, totalMs: 1 }] }); oldRecords.resolve({ old: { round: 1, totalMs: 1 } }); }
      else { oldRanking.reject(); oldRecords.reject(); }
    });
    // Then
    expect(result.current.ranking.data).toEqual(ranking);
    expect(result.current.records.data).not.toHaveProperty('old');
    expect(result.current.records.error).toBe('');
    expect(result.current.ranking.error).toBe('');
  });

  it.each(['resolve', 'reject'] as const)('업로드_%s_계정변경과언마운트후결과무시', async (finish) => {
    // Given
    login();
    const pending = deferred<Awaited<ReturnType<typeof postResult>>>(); vi.mocked(postResult).mockReturnValue(pending.promise);
    const { result, unmount } = renderHook(() => usePracticeBackend(scope));
    await waitFor(() => expect(result.current.records.loading).toBe(false));
    const staleUpload = result.current.upload;
    // When
    act(() => login(2));
    await act(() => staleUpload(request));
    expect(postResult).not.toHaveBeenCalled();
    let upload!: Promise<void>;
    act(() => { upload = result.current.upload(request); });
    unmount();
    await act(async () => { if (finish === 'resolve') pending.resolve({ id: 1, bestUpdated: true, pointsGranted: 0 }); else pending.reject(); await upload; });
    // Then
    expect(postResult).toHaveBeenCalledTimes(1);
    expect(vi.mocked(getRanking).mock.calls).toEqual([
      ['practice', 'basic', 'kspo-dome', 'WEEK_KST'],
      ['practice', 'basic', 'kspo-dome', 'WEEK_KST'],
    ]);
  });

  it('인증_토큰만있고사용자없음_익명취급', async () => {
    // Given
    useAuthStore.setState({ accessToken: 'test-session', user: null });
    // When
    const { result } = renderHook(() => usePracticeBackend(scope));
    await waitFor(() => expect(result.current.ranking.loading).toBe(false));
    // Then
    expect(result.current.userId).toBeNull();
    expect(getMyRecords).not.toHaveBeenCalled();
  });
});

it('UIR-MK-21 restores my rank after token refresh', async () => {
  login();
  const { result } = renderHook(() => usePracticeBackend(scope));
  await waitFor(() => expect(result.current.ranking.loading).toBe(false));
  expect(result.current.ranking.data?.me).toBeUndefined();
  const me = { rank: 12, nickname: 'player', reachedRound: 3, totalMs: 900 };
  vi.mocked(getRanking).mockResolvedValueOnce({ ...ranking, me });
  await act(async () => useAuthStore.setState({ accessToken: 'renewed-session' }));
  expect(result.current.ranking.data?.me).toEqual(me);
});
