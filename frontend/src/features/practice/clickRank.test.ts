// @vitest-environment node
import { describe, expect, test } from 'vitest';
import { clickRank, fasterVirtual, formatSeconds, N, TAU, W } from './clickRank';

describe('UIR-CLICK-01', () => {
  test('counts faster virtual participants for the reference times', () => {
    expect([N, W, TAU]).toEqual([10_000, 120, 10]);
    const times = [0, 214, 3512, 10_000, 30_000, 120_000, 120_001];
    expect(times.map((ms) => fasterVirtual(ms))).toEqual([0, 211, 2961, 6320, 9501, 9998, 9999]);
  });

  test('never decreases as the click time grows', () => {
    let previous = fasterVirtual(0);
    for (let ms = 100; ms <= 120_100; ms += 100) {
      const current = fasterVirtual(ms);
      expect(current).toBeGreaterThanOrEqual(previous);
      previous = current;
    }
  });

  test('returns zero virtual participants when real participants fill N', () => {
    expect(fasterVirtual(3512, 10_000)).toBe(0);
    expect(fasterVirtual(120_001, 10_001)).toBe(0);
  });

  test('computes rank, total and top percent', () => {
    expect(clickRank(3512)).toEqual({ rank: 2962, total: 10_000, topPercent: 30, real: 1, virtual: 9999 });
    expect(clickRank(120_001, { fasterReal: 1, realCount: 3 })).toEqual({
      rank: 9999, total: 10_000, topPercent: 100, real: 3, virtual: 9997,
    });
    expect(clickRank(0, { fasterReal: 100, realCount: 10_001 })).toEqual({
      rank: 101, total: 10_001, topPercent: 2, real: 10_001, virtual: 0,
    });
  });

  test('uses the supplied distribution options', () => {
    const options = { N: 11, W: 2, TAU: 1 };
    expect(fasterVirtual(1000, 1, options)).toBe(7);
    expect(fasterVirtual(2000, 1, options)).toBe(9);
    expect(fasterVirtual(2001, 1, options)).toBe(10);
  });
});

describe('UIR-CLICK-02', () => {
  test('formats milliseconds as seconds with three decimals', () => {
    expect(formatSeconds(3512)).toBe('3.512초');
    expect(formatSeconds(0)).toBe('0.000초');
  });
});
