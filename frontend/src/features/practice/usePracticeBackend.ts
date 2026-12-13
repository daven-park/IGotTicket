import { useCallback, useEffect, useRef, useState } from 'react';
import { getMyRecords, getRanking, postResult, type MyRecords, type PracticeResultRequest, type PracticeScope, type RankingResponse } from '../../api/practice';
import { getMyPoints, POINTS_BALANCE_UPDATED, type PointsBalanceUpdate } from '../../api/points';
import { useAuthStore } from '../../store/authStore';
import type { PointsToday } from '../../types/points';
import { scopeKey, uploadKey } from './practiceContinuation';

export interface UploadState {
  status: 'idle' | 'uploading' | 'success' | 'error';
  request: PracticeResultRequest | null;
  ownerId: number | null;
  pointsGranted?: number;
  today?: PointsToday | null;
}

export function usePracticeBackend(scope: PracticeScope) {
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
  const challengeSubmission = useRef<{ ownerId: number; key: string; id: string } | null>(null);
  const key = scopeKey(scope);

  useEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; };
  }, []);

  useEffect(() => {
    let cancelled = false;
    setRanking({ key, loading: true, data: null, error: '' });
    void getRanking(scope.mode, scope.siteId, scope.venueId ?? undefined).then((data) => {
      if (!cancelled) setRanking({ key, loading: false, data, error: '' });
    }).catch(() => {
      if (!cancelled) setRanking({ key, loading: false, data: null, error: '랭킹을 불러오지 못했습니다.' });
    });
    return () => { cancelled = true; };
  }, [key, scope.mode, scope.siteId, scope.venueId, revision]);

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

  const upload = useCallback(async (request: PracticeResultRequest): Promise<void> => {
    const session = useAuthStore.getState();
    if (!session.accessToken || session.user?.id !== userId || userId === null || uploading.current) return;
    uploading.current = true;
    setUploadState({ status: 'uploading', request, ownerId: userId });
    try {
      let submission = request;
      if (request.mode === 'challenge') {
        const registrationKey = uploadKey(request);
        const previous = challengeSubmission.current;
        const id = previous?.ownerId === userId && previous.key === registrationKey ? previous.id : crypto.randomUUID();
        challengeSubmission.current = { ownerId: userId, key: registrationKey, id };
        submission = { ...request, submissionId: id };
      } else {
        challengeSubmission.current = null;
      }
      const { pointsGranted } = await postResult(submission);
      challengeSubmission.current = null;
      if (!mounted.current || useAuthStore.getState().user?.id !== userId) return;
      setUploadState({ status: 'success', request, ownerId: userId, pointsGranted });
      setRevision((current) => current + 1);
      if (request.mode !== 'challenge') return;

      const points = await getMyPoints().catch(() => null);
      if (mounted.current && useAuthStore.getState().user?.id === userId) {
        setUploadState({ status: 'success', request, ownerId: userId, pointsGranted, today: points?.today ?? null });
        if (points) {
          const event: PointsBalanceUpdate = new CustomEvent(POINTS_BALANCE_UPDATED, { detail: { userId, balance: points.balance } });
          window.dispatchEvent(event);
        }
      }
    } catch {
      if (mounted.current && useAuthStore.getState().user?.id === userId) setUploadState({ status: 'error', request, ownerId: userId });
    } finally {
      uploading.current = false;
    }
  }, [userId]);

  const visibleUpload = uploadState.ownerId === userId && uploadState.request && scopeKey(uploadState.request) === key
    ? uploadState : { status: 'idle' as const, request: null, ownerId: userId };
  return {
    ranking: ranking.key === key ? ranking : { key, loading: true, data: null, error: '' },
    records: records.ownerId === userId ? records : { ownerId: userId, loading: true, data: {}, error: '' },
    uploadState: visibleUpload, upload, userId,
    registeredKey: visibleUpload.status === 'success' && visibleUpload.request ? uploadKey(visibleUpload.request) : null,
  };
}
