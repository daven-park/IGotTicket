import { act, cleanup, renderHook } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { apiClient } from '../api/axios';

vi.mock('../api/axios', () => ({ apiClient: { get: vi.fn() } }));

const get = vi.mocked(apiClient.get);
const offset = 1234;

beforeEach(() => {
  vi.resetModules();
  vi.spyOn(Date, 'now').mockReturnValue(1_800_000_000_000);
  get.mockReset();
});

afterEach(cleanup);

function mockSuccessfulSync() {
  get.mockResolvedValue({ data: { data: { serverEpochMs: Date.now() + offset } } });
}

describe('UIR-REAL-06', () => {
  it('measures once and shares the offset across consumers', async () => {
    const { useServerOffset } = await import('./useServerOffset');
    mockSuccessfulSync();

    const first = renderHook(useServerOffset);
    const second = renderHook(useServerOffset);
    await act(async () => {});

    expect(first.result.current).toEqual({ offset, failed: false });
    expect(second.result.current).toEqual(first.result.current);
    expect(get.mock.calls).toEqual(Array.from({ length: 5 }, () => ['/api/time']));

    first.unmount();
    second.unmount();
    const remounted = renderHook(useServerOffset);
    await act(async () => {});

    expect(remounted.result.current).toEqual({ offset, failed: false });
    expect(get).toHaveBeenCalledTimes(5);
  });

  it('remeasures after a failed sync when a new consumer mounts', async () => {
    const { useServerOffset } = await import('./useServerOffset');
    get.mockRejectedValue(new Error('Request failed'));

    const first = renderHook(useServerOffset);
    const second = renderHook(useServerOffset);
    await act(async () => {});

    expect(first.result.current).toEqual({ offset: null, failed: true });
    expect(second.result.current).toEqual(first.result.current);
    mockSuccessfulSync();

    const retry = renderHook(useServerOffset);
    await act(async () => {});

    expect(retry.result.current).toEqual({ offset, failed: false });
    expect(get).toHaveBeenCalledTimes(10);
  });

  it('ignores a pending response from before the cache reset', async () => {
    const { __resetServerOffsetForTests, useServerOffset } = await import('./useServerOffset');
    let finishFirstRequest = () => {};
    get.mockImplementationOnce(() => new Promise((resolve) => {
      finishFirstRequest = () => resolve({ data: { data: { serverEpochMs: Date.now() } } });
    }));

    const first = renderHook(useServerOffset);
    first.unmount();
    __resetServerOffsetForTests();
    mockSuccessfulSync();

    const next = renderHook(useServerOffset);
    await act(async () => {});
    await act(async () => { finishFirstRequest(); });

    expect(next.result.current).toEqual({ offset, failed: false });
    expect(get).toHaveBeenCalledTimes(6);
  });
});
