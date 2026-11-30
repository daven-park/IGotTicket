import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest';

vi.mock('./axios', () => ({
  apiClient: { post: vi.fn(), get: vi.fn() },
}));

import { apiClient } from './axios';
import {
  enterQueue,
  exitQueue,
  getQueueStatus,
  getQueueToken,
  replaceQueue,
  takeOverQueue,
} from './queue';

const post = vi.mocked(apiClient.post);
const get = vi.mocked(apiClient.get);

const REQ = { concertId: 1, clientId: 'cid-1' };
const ENTER_RES = {
  uuid: 'q-uuid',
  position: 1,
  totalWaiting: 10,
  estimatedWaitSeconds: 60,
  status: 'WAITING' as const,
  reused: false,
  owner: true,
  ownerClientId: 'cid-1',
};

const axiosErr = (status: number) => ({ isAxiosError: true, response: { status } });
const networkErr = () => ({ isAxiosError: true, response: undefined });

beforeEach(() => {
  post.mockReset();
  get.mockReset();
});

describe('FE-QUEUE-02 enterQueue retry contract', () => {
  afterEach(() => vi.useRealTimers());

  test('UX-07 single-attempt entry exposes Retry-After and passes cancellation', async () => {
    const controller = new AbortController();
    const failure = { response: { status: 503, headers: { 'retry-after': '30' } } };
    post.mockRejectedValueOnce(failure);
    await expect(enterQueue(REQ, { signal: controller.signal, retry: false })).rejects.toBe(failure);
    expect(post).toHaveBeenCalledTimes(1);
    expect(post).toHaveBeenCalledWith('/api/queue/enter', REQ, { signal: controller.signal });
  });
  test('UX-07 single-attempt success returns the server session with cancellation enabled', async () => {
    const controller = new AbortController();
    post.mockResolvedValueOnce({ data: { data: ENTER_RES } });
    expect(await enterQueue(REQ, { signal: controller.signal, retry: false })).toEqual(ENTER_RES);
    expect(post).toHaveBeenCalledTimes(1);
  });

  test('succeeds on first attempt without retry', async () => {
    post.mockResolvedValueOnce({ data: { data: ENTER_RES } });
    const result = await enterQueue(REQ);
    expect(result).toEqual(ENTER_RES);
    expect(post).toHaveBeenCalledTimes(1);
  });

  test('retries on 503 and succeeds on second attempt', async () => {
    vi.useFakeTimers();
    post
      .mockRejectedValueOnce(axiosErr(503))
      .mockResolvedValueOnce({ data: { data: ENTER_RES } });

    const promise = enterQueue(REQ);
    await vi.runAllTimersAsync();
    const result = await promise;

    expect(result).toEqual(ENTER_RES);
    expect(post).toHaveBeenCalledTimes(2);
  });

  test('retries on 500 and succeeds on second attempt', async () => {
    vi.useFakeTimers();
    post
      .mockRejectedValueOnce(axiosErr(500))
      .mockResolvedValueOnce({ data: { data: ENTER_RES } });

    const promise = enterQueue(REQ);
    await vi.runAllTimersAsync();
    const result = await promise;

    expect(result).toEqual(ENTER_RES);
    expect(post).toHaveBeenCalledTimes(2);
  });

  test('retries on network timeout (no response) and succeeds', async () => {
    vi.useFakeTimers();
    post
      .mockRejectedValueOnce(networkErr())
      .mockResolvedValueOnce({ data: { data: ENTER_RES } });

    const promise = enterQueue(REQ);
    await vi.runAllTimersAsync();
    const result = await promise;

    expect(result).toEqual(ENTER_RES);
    expect(post).toHaveBeenCalledTimes(2);
  });

  test('throws immediately on non-transient 404 without retrying', async () => {
    post.mockRejectedValueOnce(axiosErr(404));
    await expect(enterQueue(REQ)).rejects.toMatchObject({ response: { status: 404 } });
    expect(post).toHaveBeenCalledTimes(1);
  });

  test('throws immediately on non-transient 400 without retrying', async () => {
    post.mockRejectedValueOnce(axiosErr(400));
    await expect(enterQueue(REQ)).rejects.toMatchObject({ response: { status: 400 } });
    expect(post).toHaveBeenCalledTimes(1);
  });

  test('exhausts all retries and rethrows on three consecutive transient failures', async () => {
    vi.useFakeTimers();
    post
      .mockRejectedValueOnce(axiosErr(503))
      .mockRejectedValueOnce(axiosErr(503))
      .mockRejectedValueOnce(axiosErr(503));

    const promise = enterQueue(REQ);
    // Attach rejection handler before advancing timers to prevent unhandled rejection warning
    const assertion = expect(promise).rejects.toMatchObject({ response: { status: 503 } });
    await vi.runAllTimersAsync();
    await assertion;

    expect(post).toHaveBeenCalledTimes(3);
  });
});

describe('FE-QUEUE-03 queue API calls', () => {
  test('getQueueStatus calls correct snapshot endpoint', async () => {
    const statusRes = {
      uuid: 'q-uuid',
      position: 1,
      totalWaiting: 5,
      estimatedWaitSeconds: 30,
      status: 'WAITING' as const,
    };
    get.mockResolvedValueOnce({ data: { data: statusRes } });

    const result = await getQueueStatus('q-uuid');
    expect(result).toEqual(statusRes);
    expect(get).toHaveBeenCalledWith('/api/queue/status/q-uuid/snapshot');
  });

  test('getQueueToken sends X-Queue-Client-Id header', async () => {
    const tokenRes = { token: 'jwt-tok', concertId: 1, expiresAt: '2026-11-17T23:00:00Z' };
    get.mockResolvedValueOnce({ data: { data: tokenRes } });

    const result = await getQueueToken('q-uuid', 'cid-1');
    expect(result).toEqual(tokenRes);
    expect(get).toHaveBeenCalledWith('/api/queue/token/q-uuid', {
      headers: { 'X-Queue-Client-Id': 'cid-1' },
    });
  });

  test('exitQueue posts uuid', async () => {
    post.mockResolvedValueOnce({ data: {} });
    await exitQueue('q-uuid');
    expect(post).toHaveBeenCalledWith('/api/queue/exit', { uuid: 'q-uuid' });
  });

  test('replaceQueue returns new session', async () => {
    post.mockResolvedValueOnce({ data: { data: ENTER_RES } });
    const result = await replaceQueue({ uuid: 'q-uuid', concertId: 1, clientId: 'cid-1' });
    expect(result).toEqual(ENTER_RES);
    expect(post).toHaveBeenCalledWith('/api/queue/replace', {
      uuid: 'q-uuid',
      concertId: 1,
      clientId: 'cid-1',
    });
  });

  test('takeOverQueue returns new session', async () => {
    post.mockResolvedValueOnce({ data: { data: ENTER_RES } });
    const result = await takeOverQueue({ uuid: 'q-uuid', clientId: 'cid-1' });
    expect(result).toEqual(ENTER_RES);
    expect(post).toHaveBeenCalledWith('/api/queue/takeover', {
      uuid: 'q-uuid',
      clientId: 'cid-1',
    });
  });
});
