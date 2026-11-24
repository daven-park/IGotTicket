import { beforeEach, describe, expect, it, vi } from 'vitest';
import { apiClient } from './axios';
import { getExternalConcerts } from './externalConcert';

vi.mock('./axios', () => ({ apiClient: { get: vi.fn() } }));

beforeEach(() => vi.resetAllMocks());

describe('AGG-14 외부 공연 조회 API', () => {
  it('출처·페이지·크기를 보내고 data를 돌려준다', async () => {
    // Given
    const page = { content: [], totalElements: 0, totalPages: 0, page: 1, size: 20 };
    vi.mocked(apiClient.get).mockResolvedValue({ data: { data: page } });

    // When / Then
    expect(await getExternalConcerts({ source: 'YES24', page: 1, size: 20 })).toEqual(page);
    expect(apiClient.get).toHaveBeenCalledWith('/api/external-concerts', {
      params: { source: 'YES24', page: 1, size: 20 },
    });
  });

  it('전체 조회는 source를 보내지 않는다', async () => {
    vi.mocked(apiClient.get).mockResolvedValue({ data: { data: { content: [] } } });

    await getExternalConcerts({ page: 0, size: 20 });

    expect(apiClient.get).toHaveBeenCalledWith('/api/external-concerts', {
      params: { source: undefined, page: 0, size: 20 },
    });
  });

  it('요청 실패는 호출자에게 전파한다', async () => {
    const error = new Error('offline');
    vi.mocked(apiClient.get).mockRejectedValue(error);

    await expect(getExternalConcerts({ page: 0, size: 20 })).rejects.toBe(error);
  });
});
