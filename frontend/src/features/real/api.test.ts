import { describe, expect, it, vi } from 'vitest';
import * as api from '../../api/real';
import type { RealResult } from '../../types/real';
import { room, templates } from './fixtures';

const { get, post } = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn() }));
vi.mock('../../api/axios', () => ({ apiClient: { get, post } }));

const envelope = <T>(data: T, status = 200) => ({ status, data: { success: true, data, message: null } });

describe('UIR-REAL-06 shared API client', () => {
  it('unwraps each real-mode endpoint and handles an empty active room response', async () => {
    const request = { templateId: 'last-train', seatCount: 300, botCount: 1000 } as const;
    const result: RealResult = {
      outcome: 'NOT_FINISHED', clickMs: null, queuePosition: null, queueTotal: null,
      realCount: 1, botCount: 1000, seat: null, totalMs: null,
    };
    get.mockResolvedValueOnce(envelope(templates))
      .mockResolvedValueOnce({ status: 204, data: '' })
      .mockResolvedValueOnce(envelope(room))
      .mockResolvedValueOnce(envelope(room))
      .mockResolvedValueOnce(envelope(result));
    post.mockResolvedValueOnce(envelope(room, 201));

    expect(await api.getRealTemplates()).toEqual(templates);
    expect(await api.createRealRoom(request)).toEqual(room);
    expect(await api.getActiveRealRoom()).toBeNull();
    expect(await api.getActiveRealRoom()).toEqual(room);
    expect(await api.getRealRoom(42)).toEqual(room);
    expect(await api.getRealResult(42)).toEqual(result);
    expect(get.mock.calls).toEqual([
      ['/api/real/templates'], ['/api/real/rooms/active'], ['/api/real/rooms/active'],
      ['/api/real/rooms/42'], ['/api/real/rooms/42/result'],
    ]);
    expect(post).toHaveBeenCalledExactlyOnceWith('/api/real/rooms', request);
  });
});
