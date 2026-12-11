import { describe, expect, it } from 'vitest';
import { computeOffset } from './serverTime';

describe('UIR-CLOCK-02', () => {
  it('uses the sample with the shortest round trip', () => {
    expect(computeOffset([
      { t0: 100, serverMs: 80, t1: 140 },
      { t0: 200, serverMs: 194, t1: 205 },
      { t0: 300, serverMs: 325, t1: 320 },
    ])).toBe(-8.5);
  });

  it('returns null when there are no samples', () => {
    expect(computeOffset([])).toBeNull();
  });
});
