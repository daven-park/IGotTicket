import { beforeEach, describe, expect, it, vi } from 'vitest';
import { apiClient } from './axios';
import { getMyRecords, getRanking, postResult } from './practice';

vi.mock('./axios', () => ({ apiClient: { get: vi.fn(), post: vi.fn() } }));

beforeEach(() => vi.resetAllMocks());

describe('PRAC-08·15·16 게임 API 계약', () => {
  it('postResult_완료기록_게임전용경로로제출', async () => {
    // Given
    const request = { mode: 'practice' as const, siteId: 'basic' as const, venueId: 'kspo-dome' as const, reachedRound: 2, totalMs: 1234 };
    vi.mocked(apiClient.post).mockResolvedValue({ data: { data: { id: 1, bestUpdated: true } } });
    // When / Then
    expect(await postResult(request)).toEqual({ id: 1, bestUpdated: true });
    expect(apiClient.post).toHaveBeenCalledWith('/api/practice/results', request);
  });

  it('getRanking_모드와기간_그룹별조회', async () => {
    // Given
    vi.mocked(apiClient.get).mockResolvedValue({ data: { data: { items: [] } } });
    // When / Then
    expect(await getRanking('practice', 'basic', 'kspo-dome')).toEqual({ items: [] });
    expect(apiClient.get).toHaveBeenLastCalledWith('/api/practice/ranking', { params: { mode: 'practice', siteId: 'basic', venueId: 'kspo-dome', period: 'ALL' } });
    await getRanking('challenge', 'nol', 'kspo-dome', 'WEEKLY');
    expect(apiClient.get).toHaveBeenLastCalledWith('/api/practice/ranking', { params: { mode: 'challenge', siteId: 'nol', venueId: undefined, period: 'WEEKLY' } });
    await getMyRecords();
    expect(apiClient.get).toHaveBeenLastCalledWith('/api/practice/records/me');
  });

  it('요청_네트워크실패_호출자에게전파', async () => {
    // Given
    const error = new Error('offline');
    vi.mocked(apiClient.get).mockRejectedValue(error);
    vi.mocked(apiClient.post).mockRejectedValue(error);
    // When / Then
    await expect(getMyRecords()).rejects.toBe(error);
    await expect(getRanking('challenge', 'basic')).rejects.toBe(error);
    await expect(postResult({ mode: 'challenge', siteId: 'basic', venueId: null, reachedRound: 1, totalMs: 1 })).rejects.toBe(error);
  });
});
