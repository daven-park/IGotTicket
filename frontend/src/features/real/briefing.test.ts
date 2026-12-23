import { describe, expect, it } from 'vitest';
import { formatCountdown, formatDuration, formatRealSeconds, formatServerClock } from './briefing';

describe('UIR-CLOCK-07', () => {
  it('formats clocks to whole seconds and real records to hundredths', () => {
    expect(formatServerClock(Date.parse('2027-01-15T10:59:59.999Z'))).toBe('19:59:59');
    expect(formatServerClock(Date.parse('2027-01-15T15:00:00.000Z'))).toBe('00:00:00');

    expect(formatCountdown(3000)).toBe('00:03');
    expect(formatCountdown(2010)).toBe('00:03');
    expect(formatCountdown(1)).toBe('00:01');
    expect(formatCountdown(0)).toBe('00:00');
    expect(formatCountdown(61_000)).toBe('01:01');
    expect(formatDuration(1800)).toBe('00:01');
    expect(formatDuration(999)).toBe('00:00');

    expect(formatRealSeconds(3512)).toBe('3.51초');
    expect(formatRealSeconds(38_086)).toBe('38.09초');
    expect(formatRealSeconds(0)).toBe('0.00초');
  });
});
