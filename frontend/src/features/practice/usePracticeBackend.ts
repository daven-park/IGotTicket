import { useCallback, useEffect, useRef, useState } from 'react';
import { getMyRecords, getPracticePointsStatus, getRanking, postResult, type MyRecords, type PracticePointsStatus, type PracticeResultRequest, type PracticeScope, type RankingResponse } from '../../api/practice';
import { getMyPoints, POINTS_BALANCE_UPDATED, type PointsBalanceUpdate } from '../../api/points';
import { useAuthStore } from '../../store/authStore';
import type { PointsToday } from '../../types/points';
import { scopeKey, uploadKey } from './practiceContinuation';

export interface UploadState {
  status: 'idle' | 'uploading' | 'success' | 'error';
  request: PracticeResultRequest | null;
  ownerId: number | null;
  resultId?: number;
  pointsStatus?: PracticePointsStatus['pointsStatus'];
  pointsGranted?: number;
  today?: PointsToday | null;
}

function pendingSubmissionId(key: string, fallback: Map<string, string>): string {
  let stored: string | null = null;
  try {
    stored = localStorage.getItem(key);
  } catch {
    // Retain the UUID in memory if browser storage is unavailable.
  }
  if (stored) return stored;

  const id = fallback.get(key) ?? crypto.randomUUID();
  fallback.set(key, id);
  try {
    localStorage.setItem(key, id);
  } catch {
    // In-memory retries still reuse the UUID.
  }
  return id;
}

function clearSubmissionId(key: string, id: string, fallback: Map<string, string>) {
  fallback.delete(key);
  try {
    if (localStorage.getItem(key) === id) localStorage.removeItem(key);
  } catch {
    // The submission succeeded even if browser storage cannot be updated.
  }
}

export function usePracticeBackend(scope: PracticeScope) {
  const accessToken = useAuthStore((state) => state.accessToken);
  const userId = useAuthStore((state) => state.accessToken ? state.user?.id ?? null : null);
  const [revision, setRevision] = useState(0);
  const [ranking, setRanking] = useState<{ key: string; loading: boolean; data: RankingResponse | null; error: string }>({
    key: '', loading: true, data: null, error: '',
  });
  const [records, setRecords] = useState<{ ownerId: number | null; loading: boolean; data: MyRecords; error: string }>({
    ownerId: null, loading: false, data: {}, error: '',
  });
  const [uploadState, setUploadState] = useState<UploadState>({ status: 'idle', request: null, ownerId: null });
  const mounted = useRef(false);
  const uploading = useRef(false);
  const submissionIds = useRef(new Map<string, string>());
  const key = scopeKey(scope);
  const rankingKey = `${key}:${userId}`;

  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; };
  }, []);

  useEffect(() => {
    let cancelled = false;
    setRanking({ key: rankingKey, loading: true, data: null, error: '' });
    void getRanking(scope.mode, scope.siteId, scope.venueId ?? undefined, 'WEEK_KST').then((data) => {
      if (!cancelled) {
        const visibleData = userId === null && data.me ? { ...data, me: null } : data;
        setRanking({ key: rankingKey, loading: false, data: visibleData, error: '' });
      }
    }).catch(() => {
      if (!cancelled) setRanking({ key: rankingKey, loading: false, data: null, error: '랭킹을 불러오지 못했습니다.' });
    });
    return () => { cancelled = true; };
  }, [rankingKey, scope.mode, scope.siteId, scope.venueId, revision, userId, accessToken]);

  useEffect(() => {
    let cancelled = false;
    if (userId === null) {
      setRecords({ ownerId: null, loading: false, data: {}, error: '' });
      return;
    }
    setRecords({ ownerId: userId, loading: true, data: {}, error: '' });
    void getMyRecords().then((data) => {
      if (!cancelled) setRecords({ ownerId: userId, loading: false, data, error: '' });
    }).catch(() => {
      if (!cancelled) setRecords({ ownerId: userId, loading: false, data: {}, error: '내 기록을 불러오지 못했습니다.' });
    });
    return () => { cancelled = true; };
  }, [userId, revision]);

  const refreshPoints = useCallback(async (resultId: number, ownerId: number) => {
    const points = await getMyPoints().catch(() => null);
    if (!mounted.current || useAuthStore.getState().user?.id !== ownerId) return;
    setUploadState((current) => current.status === 'success' && current.resultId === resultId && current.ownerId === ownerId
      ? { ...current, today: points?.today ?? null } : current);
    if (points) {
      const event: PointsBalanceUpdate = new CustomEvent(POINTS_BALANCE_UPDATED, { detail: { userId: ownerId, balance: points.balance } });
      window.dispatchEvent(event);
    }
  }, []);

  const pendingResultId = uploadState.ownerId === userId && uploadState.pointsStatus === 'PENDING'
    ? uploadState.resultId : undefined;
  useEffect(() => {
    if (pendingResultId === undefined || userId === null) return;
    let cancelled = false;
    let timer: ReturnType<typeof setTimeout> | undefined;
    async function poll(resultId: number, ownerId: number): Promise<void> {
      const settlement = await getPracticePointsStatus(resultId).catch(() => null);
      if (cancelled || useAuthStore.getState().user?.id !== ownerId) return;
      if (settlement?.pointsStatus === 'SETTLED') {
        setUploadState((current) => current.resultId === resultId && current.ownerId === ownerId
          ? { ...current, ...settlement } : current);
        await refreshPoints(resultId, ownerId);
        return;
      }
      timer = setTimeout(() => { void poll(resultId, ownerId); }, settlement ? 1000 : 3000);
    }

    void poll(pendingResultId, userId);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [pendingResultId, userId, refreshPoints]);

  const upload = useCallback(async (request: PracticeResultRequest): Promise<void> => {
    const session = useAuthStore.getState();
    if (!session.accessToken || session.user?.id !== userId || userId === null || uploading.current) return;
    uploading.current = true;
    setUploadState({ status: 'uploading', request, ownerId: userId });
    try {
      const submissionKey = request.mode === 'challenge'
        ? `igt.challengeSubmission.v1:${userId}:${uploadKey(request)}`
        : null;
      const submissionId = submissionKey ? pendingSubmissionId(submissionKey, submissionIds.current) : null;
      const { id, pointsGranted, pointsStatus } = await postResult(submissionId ? { ...request, submissionId } : request);
      if (submissionKey && submissionId) clearSubmissionId(submissionKey, submissionId, submissionIds.current);
      if (!mounted.current || useAuthStore.getState().user?.id !== userId) return;
      setUploadState({ status: 'success', request, ownerId: userId, resultId: id, pointsGranted, pointsStatus });
      setRevision((current) => current + 1);
      if (request.mode === 'challenge' && pointsStatus !== 'PENDING') await refreshPoints(id, userId);
    } catch {
      if (mounted.current && useAuthStore.getState().user?.id === userId) setUploadState({ status: 'error', request, ownerId: userId });
    } finally {
      uploading.current = false;
    }
  }, [refreshPoints, userId]);

  const visibleUpload = uploadState.ownerId === userId && uploadState.request && scopeKey(uploadState.request) === key
    ? uploadState : { status: 'idle' as const, request: null, ownerId: userId };
  return {
    ranking: ranking.key === rankingKey ? ranking : { key: rankingKey, loading: true, data: null, error: '' },
    records: records.ownerId === userId ? records : { ownerId: userId, loading: true, data: {}, error: '' },
    uploadState: visibleUpload, upload, userId,
    registeredKey: visibleUpload.status === 'success' && visibleUpload.request ? uploadKey(visibleUpload.request) : null,
  };
}
