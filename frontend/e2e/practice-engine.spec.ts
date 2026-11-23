// 티켓팅 연습 게임 엔진 단위 테스트. 브라우저 없이 Playwright runner로 실행한다.
// 요구사항: docs/CONTENT_SPEC.md PRAC-*, 계약: docs/services/practice.md
import { expect, test } from '@playwright/test';
import {
  CAPTCHA_LENGTH,
  MAX_OPEN_SEATS,
  MIN_OPEN_SEATS,
  SITE_PRESETS,
  CHALLENGE_VENUE_ROUNDS,
  challengeVenueForRound,
  challengeTotalSeats,
  VENUES,
  allocateSeats,
  createRng,
  generateCaptcha,
  getRoundConfig,
  isBetterRecord,
  isValidFlow,
  nextStep,
  judgeRound,
  pickOpenSeats,
  verifyCaptcha,
  type FlowStep,
} from '../src/features/practice/engine';

test.describe('PRAC-02 보안문자', () => {
  test('6자리 대문자 알파벳을 만든다', () => {
    const rng = createRng(1);
    expect(CAPTCHA_LENGTH).toBe(6);
    for (let i = 0; i < 200; i++) {
      expect(generateCaptcha(rng)).toMatch(/^[A-Z]{6}$/);
    }
  });

  test('대소문자와 앞뒤 공백을 무시하고 비교한다', () => {
    expect(verifyCaptcha('ABCDEF', 'ABCDEF')).toBe(true);
    expect(verifyCaptcha('ABCDEF', ' abcdef ')).toBe(true);
    expect(verifyCaptcha('ABCDEF', 'AbCdEf')).toBe(true);
  });

  test('글자가 다르거나 길이가 다르면 거부한다', () => {
    expect(verifyCaptcha('ABCDEF', 'ABCDEG')).toBe(false);
    expect(verifyCaptcha('ABCDEF', 'ABCDE')).toBe(false);
    expect(verifyCaptcha('ABCDEF', 'ABCDEFG')).toBe(false);
    expect(verifyCaptcha('ABCDEF', '')).toBe(false);
    expect(verifyCaptcha('ABCDEF', 'ABC DEF')).toBe(false);
  });
});

test.describe('PRAC-12 단계 흐름', () => {
  test('모든 사이트 preset이 필수 단계와 흐름 규칙을 지킨다', () => {
    expect(SITE_PRESETS.map((preset) => preset.id)).toEqual(['basic', 'nol', 'interpark', 'melon', 'yes24']);
    for (const preset of SITE_PRESETS) expect(isValidFlow(preset.steps)).toBe(true);
    expect(isValidFlow(['SEAT_SELECT', 'CAPTCHA', 'POSTER_PUZZLE'])).toBe(true);
  });

  test('필수 단계 누락·중복·퍼즐 위치·구역 위치 위반을 거부한다', () => {
    const invalidFlows: FlowStep[][] = [
      [], ['CAPTCHA', 'SEAT_SELECT'], ['POSTER_PUZZLE', 'SEAT_SELECT'], ['CAPTCHA', 'POSTER_PUZZLE'],
      ['CAPTCHA', 'POSTER_PUZZLE', 'CAPTCHA', 'SEAT_SELECT'],
      ['CAPTCHA', 'POSTER_PUZZLE', 'POSTER_PUZZLE', 'SEAT_SELECT'],
      ['CAPTCHA', 'POSTER_PUZZLE', 'SEAT_SELECT', 'SEAT_SELECT'],
      ['DATE_SELECT', 'DATE_SELECT', 'CAPTCHA', 'POSTER_PUZZLE', 'SEAT_SELECT'],
      ['CAPTCHA', 'POSTER_PUZZLE', 'SECTION_SELECT', 'SECTION_SELECT', 'SEAT_SELECT'],
      ['POSTER_PUZZLE', 'CAPTCHA', 'SEAT_SELECT'],
      ['CAPTCHA', 'DATE_SELECT', 'POSTER_PUZZLE', 'SEAT_SELECT'],
      ['CAPTCHA', 'POSTER_PUZZLE', 'SEAT_SELECT', 'SECTION_SELECT'],
    ];
    for (const steps of invalidFlows) expect(isValidFlow(steps)).toBe(false);
  });

  test('처음부터 끝까지 다음 단계를 반환하고 끝·빈 흐름은 null이다', () => {
    for (const preset of SITE_PRESETS) {
      expect(nextStep(preset.steps, null)).toBe(preset.steps[0]);
      preset.steps.forEach((step, index) => {
        expect(nextStep(preset.steps, step)).toBe(preset.steps[index + 1] ?? null);
      });
    }
    expect(nextStep([], null)).toBeNull();
    expect(nextStep(['CAPTCHA', 'POSTER_PUZZLE', 'SEAT_SELECT'], 'DATE_SELECT')).toBeNull();
  });
});

test.describe('PRAC-17 챌린지 공연장', () => {
  test('두 라운드마다 다음 공연장으로 전환하고 마지막은 반복한다', () => {
    expect(CHALLENGE_VENUE_ROUNDS).toBe(2);
    const table = [
      [1, 'olympic-hall', 3000], [2, 'olympic-hall', 3000],
      [3, 'kspo-dome', 15000], [4, 'kspo-dome', 15000],
      [5, 'gocheok-skydome', 17000], [6, 'gocheok-skydome', 17000],
      [7, 'gocheok-skydome', 17000], [50, 'gocheok-skydome', 17000],
    ] as const;
    for (const [round, venueId, totalSeats] of table) {
      expect(challengeVenueForRound(round)).toBe(venueId);
      const venue = VENUES.find((entry) => entry.id === venueId)!;
      expect(challengeTotalSeats(round, venue)).toBe(totalSeats);
    }
    expect(challengeTotalSeats(1, { ...VENUES[0], capacity: 3210 })).toBe(3210);
  });

  test('잘못된 라운드는 전환과 좌석 계산 모두 RangeError로 거부한다', () => {
    for (const round of [0, -1, 1.5, Number.NaN, Number.POSITIVE_INFINITY]) {
      expect(() => challengeVenueForRound(round)).toThrow(RangeError);
      expect(() => challengeTotalSeats(round, VENUES[0])).toThrow(RangeError);
    }
  });
});

test.describe('PRAC-03 공연장 좌석 배분', () => {
  test('공연장 3곳이 정의되어 있다', () => {
    expect(VENUES.map((v) => v.id).sort()).toEqual(['gocheok-skydome', 'kspo-dome', 'olympic-hall']);
    for (const venue of VENUES) {
      expect(venue.sections.length).toBeGreaterThan(0);
      for (const section of venue.sections) expect(section.weight).toBeGreaterThan(0);
    }
  });

  for (const venue of VENUES) {
    test(`${venue.id}: 합계가 정확하고 비율 ±1석 이내`, () => {
      for (const total of [1000, 3000, 6000, 1001, 999]) {
        const allocations = allocateSeats(venue, total);
        expect(allocations.map((a) => a.sectionId)).toEqual(venue.sections.map((s) => s.id));
        expect(allocations.reduce((sum, a) => sum + a.count, 0)).toBe(total);

        const weightSum = venue.sections.reduce((sum, s) => sum + s.weight, 0);
        venue.sections.forEach((section, i) => {
          const exact = (total * section.weight) / weightSum;
          expect(Math.abs(allocations[i].count - exact)).toBeLessThanOrEqual(1);
        });
      }
    });
  }
});

test.describe('PRAC-04 예매 가능 좌석', () => {
  test('1~4석, 중복 없음, 오름차순, 범위 안', () => {
    const rng = createRng(7);
    const seenCounts = new Set<number>();
    for (let i = 0; i < 500; i++) {
      const total = 1000 * (1 + (i % 6));
      const seats = pickOpenSeats(total, rng);
      seenCounts.add(seats.length);

      expect(seats.length).toBeGreaterThanOrEqual(MIN_OPEN_SEATS);
      expect(seats.length).toBeLessThanOrEqual(MAX_OPEN_SEATS);
      expect(new Set(seats).size).toBe(seats.length);
      expect([...seats].sort((a, b) => a - b)).toEqual(seats);
      for (const seat of seats) {
        expect(Number.isInteger(seat)).toBe(true);
        expect(seat).toBeGreaterThanOrEqual(0);
        expect(seat).toBeLessThan(total);
      }
    }
    // 500회면 1~4개가 모두 한 번 이상 나와야 한다 (무작위 개수 확인)
    expect([...seenCounts].sort()).toEqual([1, 2, 3, 4]);
  });

  test('좌석이 4석 미만인 맵에서도 범위를 넘지 않는다', () => {
    const rng = createRng(3);
    for (let i = 0; i < 50; i++) {
      const seats = pickOpenSeats(2, rng);
      expect(seats.length).toBeGreaterThanOrEqual(1);
      expect(seats.length).toBeLessThanOrEqual(2);
      expect(new Set(seats).size).toBe(seats.length);
    }
  });
});

test.describe('PRAC-05 / PRAC-07 판정', () => {
  const base = { openSeats: [10, 500], timeLimitMs: 20_000 };

  test('제한 시간 안에 예매 가능 좌석을 고르면 성공', () => {
    expect(judgeRound({ ...base, selectedSeat: 500, elapsedMs: 19_999 })).toBe('SUCCESS');
    expect(judgeRound({ ...base, selectedSeat: 10, elapsedMs: 20_000 })).toBe('SUCCESS');
  });

  test('시간 초과가 다른 판정보다 우선한다', () => {
    expect(judgeRound({ ...base, selectedSeat: 10, elapsedMs: 20_001 })).toBe('TIMEOUT');
    expect(judgeRound({ ...base, selectedSeat: null, elapsedMs: 20_001 })).toBe('TIMEOUT');
    expect(judgeRound({ ...base, selectedSeat: 11, elapsedMs: 20_001 })).toBe('TIMEOUT');
  });

  test('미선택과 잘못된 좌석을 구분한다', () => {
    expect(judgeRound({ ...base, selectedSeat: null, elapsedMs: 1_000 })).toBe('NO_SELECTION');
    expect(judgeRound({ ...base, selectedSeat: 11, elapsedMs: 1_000 })).toBe('INVALID_SEAT');
  });
});

test.describe('PRAC-06 난이도', () => {
  test('난이도 표와 같다', () => {
    const table = [
      [1, 1000, 20_000],
      [2, 2000, 18_000],
      [3, 3000, 16_000],
      [4, 4000, 14_000],
      [5, 5000, 12_000],
      [6, 6000, 10_000],
      [7, 6000, 8_000],
      [8, 6000, 8_000],
      [50, 6000, 8_000],
    ];
    for (const [round, totalSeats, timeLimitMs] of table) {
      expect(getRoundConfig(round)).toEqual({ round, totalSeats, timeLimitMs });
    }
  });

  test('잘못된 라운드는 RangeError', () => {
    for (const round of [0, -1, 1.5, Number.NaN]) {
      expect(() => getRoundConfig(round)).toThrow(RangeError);
    }
  });
});

test.describe('PRAC-08 최고 기록 비교', () => {
  test('기록이 없으면 항상 갱신한다', () => {
    expect(isBetterRecord({ round: 0, totalMs: 0 }, undefined)).toBe(true);
  });

  test('라운드가 많을수록, 같으면 시간이 짧을수록 좋다', () => {
    const current = { round: 3, totalMs: 30_000 };
    expect(isBetterRecord({ round: 4, totalMs: 90_000 }, current)).toBe(true);
    expect(isBetterRecord({ round: 3, totalMs: 29_999 }, current)).toBe(true);
    expect(isBetterRecord({ round: 3, totalMs: 30_000 }, current)).toBe(false);
    expect(isBetterRecord({ round: 2, totalMs: 1_000 }, current)).toBe(false);
  });
});

test.describe('PRAC-09 결정적 모드', () => {
  test('같은 seed는 같은 수열, 다른 seed는 다른 수열', () => {
    const run = (seed: number) => {
      const rng = createRng(seed);
      return [generateCaptcha(rng), pickOpenSeats(6000, rng), generateCaptcha(rng)];
    };
    expect(run(42)).toEqual(run(42));
    expect(run(42)).not.toEqual(run(43));
  });

  test('rng는 [0, 1) 범위', () => {
    const rng = createRng(123);
    for (let i = 0; i < 1000; i++) {
      const value = rng();
      expect(value).toBeGreaterThanOrEqual(0);
      expect(value).toBeLessThan(1);
    }
  });
});
