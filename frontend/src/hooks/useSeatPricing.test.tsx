import { act, cleanup, renderHook, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { getSeats } from '../api/concert';
import { minimumSeatPrice, useSeatPricing } from './useSeatPricing';
import type { Seat } from '../types/concert';

vi.mock('../api/concert', () => ({ getSeats: vi.fn() }));
const seat: Seat = { id: 1, concertId: 1, section: 'A', row: '1', number: 1, grade: 'VIP', price: 50000, status: 'AVAILABLE' };
beforeEach(() => vi.mocked(getSeats).mockReset());
afterEach(cleanup);

describe('PRICE-03 seat pricing requests', () => {
  it('uses actual minimum prices including sold seats and handles empty inventory', () => {
    expect(minimumSeatPrice([])).toBeNull();
    expect(minimumSeatPrice([seat, { ...seat, price: 30000, status: 'SOLD' }])).toBe(30000);
  });

  it('distinguishes loading, success and failed lookup without fabricated prices', async () => {
    vi.mocked(getSeats).mockResolvedValueOnce([seat]).mockRejectedValueOnce(new Error());
    const { result, rerender } = renderHook(({ id }) => useSeatPricing(id), { initialProps: { id: 1 } });
    expect(result.current).toEqual({ seats: null, failed: false });
    await waitFor(() => expect(result.current.seats).toEqual([seat]));
    rerender({ id: 2 });
    await waitFor(() => expect(result.current).toEqual({ seats: null, failed: true }));
    expect(getSeats).toHaveBeenLastCalledWith(2);
  });

  it.each(['resolve', 'reject'] as const)('ignores stale %s after concert navigation', async (outcome) => {
    let resolve!: (value: Seat[]) => void;
    let reject!: (reason: Error) => void;
    vi.mocked(getSeats).mockReturnValueOnce(new Promise<Seat[]>((yes, no) => { resolve = yes; reject = no; }));
    const second = { ...seat, id: 2, concertId: 2, price: 70000 };
    vi.mocked(getSeats).mockResolvedValueOnce([second]);
    const { result, rerender } = renderHook(({ id }) => useSeatPricing(id), { initialProps: { id: 1 } });
    rerender({ id: 2 });
    await waitFor(() => expect(result.current.seats).toEqual([second]));
    await act(async () => { if (outcome === 'resolve') resolve([seat]); else reject(new Error()); });
    expect(result.current).toEqual({ seats: [second], failed: false });
  });
});
