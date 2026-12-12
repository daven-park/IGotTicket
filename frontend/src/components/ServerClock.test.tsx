import { act, cleanup, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { apiClient } from '../api/axios';
import { __resetServerOffsetForTests } from '../hooks/useServerOffset';
import ServerClock from './ServerClock';

vi.mock('../api/axios', () => ({ apiClient: { get: vi.fn() } }));

const get = vi.mocked(apiClient.get);
const start = new Date(2026, 0, 15, 3, 4, 5, 6).getTime();

function response(serverEpochMs: number) {
  return { data: { success: true, data: { serverEpochMs } } };
}

function clock() {
  return screen.getByRole('timer', { name: '서버 시간' });
}

beforeEach(() => {
  __resetServerOffsetForTests();
  vi.useFakeTimers();
  vi.setSystemTime(start);
  get.mockReset();
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

describe('UIR-CLOCK-03', () => {
  it('shows server time as HH:mm:ss.SSS after syncing', async () => {
    get.mockRejectedValueOnce(new Error('Request failed'));
    const samples = [
      { delay: 20, offset: 400 },
      { delay: 10, offset: 1200 },
      { delay: 20, offset: 700 },
      { delay: 25, offset: 900 },
    ];
    for (const { delay, offset } of samples) {
      get.mockImplementationOnce(() => {
        const serverEpochMs = Date.now() + delay / 2 + offset;
        return new Promise((resolve) => setTimeout(() => resolve(response(serverEpochMs)), delay));
      });
    }

    render(<ServerClock />);
    await act(async () => { await vi.advanceTimersByTimeAsync(75); });

    expect(get.mock.calls).toEqual(Array.from({ length: 5 }, () => ['/api/time']));
    expect(clock().textContent).toBe('03:04:06.281');
  });

  it('shows a failure notice when syncing fails', async () => {
    get.mockRejectedValue(new Error('Request failed'));

    await act(async () => { render(<ServerClock />); });

    expect(get).toHaveBeenCalledTimes(5);
    expect(clock().textContent).toBe('서버 시간 확인 실패');
    expect(vi.getTimerCount()).toBe(0);
  });
});

describe('UIR-CLOCK-04', () => {
  it('updates every 100ms without re-rendering its parent', async () => {
    get.mockResolvedValue(response(start + 1000));
    const Parent = vi.fn(() => <ServerClock />);
    const view = render(<Parent />);
    await act(async () => { await vi.advanceTimersByTimeAsync(0); });

    expect(clock().textContent).toBe('03:04:06.006');
    act(() => { vi.advanceTimersByTime(99); });
    expect(clock().textContent).toBe('03:04:06.006');
    act(() => { vi.advanceTimersByTime(1); });
    expect(clock().textContent).toBe('03:04:06.106');
    act(() => { vi.advanceTimersByTime(100); });
    expect(clock().textContent).toBe('03:04:06.206');
    expect(Parent).toHaveBeenCalledTimes(1);
    expect(get).toHaveBeenCalledTimes(5);

    view.unmount();
    expect(vi.getTimerCount()).toBe(0);

    __resetServerOffsetForTests();
    get.mockClear();
    const pending = render(<ServerClock />);
    pending.unmount();
    await act(async () => { await vi.advanceTimersByTimeAsync(0); });
    expect(get).toHaveBeenCalledTimes(1);
    expect(vi.getTimerCount()).toBe(0);
  });
});
