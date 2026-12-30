import { describe, expect, it } from 'vitest';
import { available, seatName } from './competition';
import { totalSeats, venueSections, type Section } from './venueSeats';

const INSPIRE = '네이버 아레나 앳 인스파이어';

function totals(venue: string) {
  const tiers: Record<number, number> = {};
  for (const { tier, seats } of venueSections(venue)) tiers[tier] = (tiers[tier] ?? 0) + seats;
  return tiers;
}

function section(venue: string, id: string): Section {
  return venueSections(venue).find((entry) => entry.id === id)!;
}

describe('QC-08', () => {
  it('QC-08 matches the published seat totals', () => {
    expect(totals('KSPO DOME')).toEqual({ 0: 1051, 1: 6472, 2: 7477 });
    expect(section('KSPO DOME', '1').seats).toBe(282);
    expect(section('KSPO DOME', '18').seats).toBe(311);
    expect(section('KSPO DOME', '23').seats).toBe(417);
    expect(section('KSPO DOME', '49').seats).toBe(104);
    expect(section('KSPO DOME', '52').seats).toBe(233);

    expect(totals('고척스카이돔')).toEqual({ 0: 8616, 1: 2301, 2: 1285, 3: 1377, 4: 5404 });
    expect(section('고척스카이돔', 'F9').seats).toBe(188);
    expect(section('고척스카이돔', '101').seats).toBe(180);
    expect(section('고척스카이돔', '413').seats).toBe(277);
    expect(section('고척스카이돔', '115')).toBeUndefined();

    expect(totals(INSPIRE)).toEqual({ 0: 2040, 1: 3173, 2: 3602, 3: 2106 });
    expect(section(INSPIRE, '108').seats).toBe(336);
    expect(section(INSPIRE, '208').seats).toBe(250);
    expect(section(INSPIRE, '309').seats).toBe(350);
    expect(section(INSPIRE, '307')).toBeUndefined();

    expect(['KSPO DOME', '고척스카이돔', INSPIRE].map(totalSeats)).toEqual([15000, 18983, 10921]);
    for (const [venue, count] of [['KSPO DOME', 58], ['고척스카이돔', 90], [INSPIRE, 44]] as const) {
      const ids = venueSections(venue).map(({ id }) => id);
      expect(ids).toHaveLength(count);
      expect(new Set(ids).size).toBe(count);
    }
  });

  it('QC-08 sells every section in proportion to rank and time', () => {
    const floor = section('KSPO DOME', 'F1');
    const stand = section('KSPO DOME', '5');
    const share = (entry: Section, rank: number, seconds: number) => available(entry, rank, seconds).length / entry.seats;

    expect(share(stand, 1, 0)).toBeCloseTo(2 / 3, 1);
    expect(share(stand, 10000, 0)).toBeLessThan(share(stand, 1, 0));
    expect(share(stand, 1, 30)).toBeLessThan(share(stand, 1, 0));
    expect(share(floor, 5000, 10)).toBeLessThan(share(stand, 5000, 10));
    expect(available(floor, 10000, 9999)).toHaveLength(1);
    expect(available(stand, 10000, 9999)).toHaveLength(1);

    const later = available(stand, 5000, 20);
    expect(available(stand, 1, 0)).toEqual(expect.arrayContaining(later));
    expect(later.every((id) => id >= 1 && id <= stand.seats)).toBe(true);
    expect(seatName(stand, stand.cols + 2)).toBe('5구역 2열 2번');
  });

  it('QC-08 sells in steps from the front row', () => {
    const left = (entry: Section, rank: number, seconds: number) => available(entry, rank, seconds).length;
    for (const [id, step, interval] of [['F1', 800, 4], ['5', 1400, 6]] as const) {
      const entry = section('KSPO DOME', id);
      const start = left(entry, 1, 0);
      expect(start).toBe(entry.seats - Math.floor(entry.seats / 3));
      expect(left(entry, step - 1, 0)).toBe(start);
      expect(left(entry, 1, interval - 0.01)).toBe(start);
      const next = start - Math.floor(start / 16);
      expect(left(entry, step, 0)).toBe(next);
      expect(left(entry, 1, interval)).toBe(next);
      expect(left(entry, step, interval)).toBe(start - Math.floor(start / 8));

      const row = (seat: number) => Math.ceil(seat / entry.cols);
      for (let seconds = interval; seconds <= interval * 15; seconds += interval) {
        const remaining = available(entry, 1, seconds);
        const sold = available(entry, 1, seconds - interval).filter((seat) => !remaining.includes(seat));
        expect(sold.length).toBeGreaterThan(0);
        expect(Math.max(...sold.map(row))).toBeLessThanOrEqual(Math.min(...remaining.map(row)));
      }
    }
  });
});

it('QC-06 clamps elapsed time before the first inventory update', () => {
  const floor = section('KSPO DOME', 'F1');
  const stand = section('KSPO DOME', '5');
  expect(available(floor, 1, -0.1)).toEqual(available(floor, 1, 0));
  expect(available(stand, 5000, -8)).toEqual(available(stand, 5000, 0));
});
