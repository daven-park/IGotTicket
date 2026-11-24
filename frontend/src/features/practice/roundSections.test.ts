// @vitest-environment node
import { describe, expect, test } from 'vitest';
import { getRoundSections } from './roundSections';
import type { Venue } from './engine';
import type { PracticeSeat } from './usePracticeContent';

const venue: Venue = {
  id: 'kspo-dome', name: 'KSPO DOME', capacity: 10,
  sections: [{ id: 'A', label: 'A구역', weight: 1 }, { id: 'B', label: 'B구역', weight: 1 }],
};

describe('PRAC-14 구역별 게임 잔여석', () => {
  test('기본 배분 경계의 첫 좌석과 마지막 좌석을 올바른 구역에 센다', () => {
    expect(getRoundSections(venue, null, 10, [0, 4, 5, 9])).toEqual([
      { id: 'A', label: 'A구역', openCount: 2 }, { id: 'B', label: 'B구역', openCount: 2 },
    ]);
    expect(getRoundSections(venue, null, 10, [5])).toEqual([
      { id: 'A', label: 'A구역', openCount: 0 }, { id: 'B', label: 'B구역', openCount: 1 },
    ]);
  });

  test('실제 좌석은 원래 인덱스와 구역 등장 순서를 유지한다', () => {
    const seats: PracticeSeat[] = [
      { id: 4, section: '발코니', row: 'B', number: 9, grade: 'S' },
      { id: 5, section: 'VIP', row: 'A', number: 7, grade: 'VIP' },
      { id: 6, section: '발코니', row: 'C', number: 1, grade: 'A' },
      { id: 7, section: 'VIP', row: 'A', number: 8, grade: 'VIP' },
    ];
    expect(getRoundSections(venue, seats, 4, [1, 3])).toEqual([
      { id: '발코니', label: '발코니', openCount: 0 }, { id: 'VIP', label: 'VIP', openCount: 2 },
    ]);
    expect(getRoundSections(venue, [], 0, [])).toEqual([]);
  });
});
