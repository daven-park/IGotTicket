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

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.restoreAllMocks();
});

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

describe('UIR-CLOCK-05 server offset refresh', () => {
  function setVisibility(state: DocumentVisibilityState) {
    vi.spyOn(document, 'visibilityState', 'get').mockReturnValue(state);
    document.dispatchEvent(new Event('visibilitychange'));
  }

  it('resyncs once for all consumers when the tab becomes visible', async () => {
    const { useServerOffset } = await import('./useServerOffset');
    mockSuccessfulSync();
    const first = renderHook(useServerOffset);
    const second = renderHook(useServerOffset);
    await act(async () => { setVisibility('hidden'); });
    expect(get).toHaveBeenCalledTimes(5);

    let finishSample = () => {};
    const response = { data: { data: { serverEpochMs: Date.now() + 5678 } } };
    get.mockResolvedValue(response).mockImplementationOnce(() => new Promise((resolve) => {
      finishSample = () => resolve(response);
    }));
    await act(async () => { setVisibility('visible'); });
    expect(first.result.current.offset).toBe(offset);
    expect(get).toHaveBeenCalledTimes(6);
    await act(async () => { finishSample(); });

    expect(first.result.current).toEqual({ offset: 5678, failed: false });
    expect(second.result.current).toEqual(first.result.current);
    expect(get).toHaveBeenCalledTimes(10);
  });

  it('keeps the last good offset when a resync fails', async () => {
    const { useServerOffset } = await import('./useServerOffset');
    vi.useFakeTimers();
    vi.setSystemTime(1_800_000_000_000);
    setVisibility('hidden');
    mockSuccessfulSync();
    const { result } = renderHook(useServerOffset);
    await act(async () => {});

    expect(result.current).toEqual({ offset, failed: false });
    expect(get).toHaveBeenCalledTimes(5);

    get.mockRejectedValue(new Error('Request failed'));
    await act(async () => { setVisibility('visible'); });

    expect(get).toHaveBeenCalledTimes(10);
    expect(result.current).toEqual({ offset, failed: false });
  });

  it('resyncs every ten foreground minutes and stops after the last consumer unmounts', async () => {
    const { useServerOffset } = await import('./useServerOffset');
    vi.useFakeTimers();
    const tenMinutes = 600_000;
    vi.spyOn(document, 'visibilityState', 'get').mockReturnValue('visible');
    mockSuccessfulSync();
    const first = renderHook(useServerOffset);
    const second = renderHook(useServerOffset);
    const advance = (ms: number) => act(async () => { await vi.advanceTimersByTimeAsync(ms); });

    await advance(tenMinutes - 1);
    expect(get).toHaveBeenCalledTimes(5);
    get.mockImplementation(async () => ({ data: { data: { serverEpochMs: Date.now() + 2026 } } }));
    await advance(1);
    expect(get).toHaveBeenCalledTimes(10);
    expect(first.result.current.offset).toBe(2026);
    first.unmount();
    await advance(tenMinutes);
    expect(get).toHaveBeenCalledTimes(15);

    await act(async () => { setVisibility('hidden'); });
    await advance(tenMinutes);
    expect(get).toHaveBeenCalledTimes(15);
    second.unmount();
    await act(async () => { setVisibility('visible'); });
    await advance(tenMinutes);
    expect(get).toHaveBeenCalledTimes(15);
    expect(vi.getTimerCount()).toBe(0);
  });
});
