import { describe, expect, it } from 'vitest';
import { available, seatName } from './competition';
import { venueSections, type Section } from './venueSeats';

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

    const gocheok = totals('고척스카이돔');
    expect(gocheok[0]).toBe(2400);
    expect(gocheok[1] + gocheok[2] + gocheok[3] + gocheok[4]).toBe(16601);
    expect(section('고척스카이돔', '435').tier).toBe(4);

    const inspire = totals('네이버 아레나 앳 인스파이어');
    expect(Object.values(inspire).reduce((sum, seats) => sum + seats, 0)).toBe(15000);
    expect(section('네이버 아레나 앳 인스파이어', '315').tier).toBe(3);

    for (const [venue, count] of [['KSPO DOME', 58], ['고척스카이돔', 131], ['네이버 아레나 앳 인스파이어', 51]] as const) {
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
    const averageRow = (ids: number[]) => ids.reduce((sum, id) => sum + Math.ceil(id / stand.cols), 0) / ids.length;
    expect(averageRow(later)).toBeGreaterThan(averageRow(available(stand, 1, 0)));
    expect(later.every((id) => id >= 1 && id <= stand.seats)).toBe(true);
    expect(seatName(stand, stand.cols + 2)).toBe('5구역 2열 2번');
  });
});

it('QC-06 clamps elapsed time before the first inventory update', () => {
  const floor = section('KSPO DOME', 'F1');
  const stand = section('KSPO DOME', '5');
  expect(available(floor, 1, -0.1)).toEqual(available(floor, 1, 0));
  expect(available(stand, 5000, -8)).toEqual(available(stand, 5000, 0));
});
