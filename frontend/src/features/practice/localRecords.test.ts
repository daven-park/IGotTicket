import { beforeEach, describe, expect, test, vi } from 'vitest';
import { BEST_RECORD_KEY } from './engine';
import { isBestRecord, readLocalRecords, saveLocalRecord } from './localRecords';

beforeEach(() => localStorage.clear());

describe('PRAC-08 로컬 기록 검증과 저장', () => {
  test.each([null, undefined, 1, 'bad', {}, [], { round: '1', totalMs: 1 },
    { round: 1.5, totalMs: 1 }, { round: -1, totalMs: 1 }, { round: 1, totalMs: '1' },
    { round: 1, totalMs: Number.NaN }, { round: 1, totalMs: Infinity }, { round: 1, totalMs: -1 }])
  ('잘못된 기록 %j를 거부한다', (value) => {
    expect(isBestRecord(value)).toBe(false);
  });

  test('0라운드와 소수 밀리초 기록을 허용하고 손상된 항목은 걸러낸다', () => {
    expect(isBestRecord({ round: 0, totalMs: 0 })).toBe(true);
    expect(isBestRecord({ round: 3, totalMs: 12.5 })).toBe(true);
    localStorage.setItem(BEST_RECORD_KEY, JSON.stringify({
      'basic:kspo-dome': { round: 3, totalMs: 12.5 }, invalid: { round: -1, totalMs: 1 },
    }));
    expect(readLocalRecords()).toEqual({ 'basic:kspo-dome': { round: 3, totalMs: 12.5 } });
  });

  test.each(['null', '[]', '3', '"text"', '{broken'])('손상된 저장 값 %s는 빈 기록으로 읽는다', (value) => {
    localStorage.setItem(BEST_RECORD_KEY, value);
    expect(readLocalRecords()).toEqual({});
  });

  test('없는 저장소는 빈 기록이며 더 좋은 기록만 갱신하고 다른 키를 보존한다', () => {
    expect(readLocalRecords()).toEqual({});
    saveLocalRecord('basic:kspo-dome', { round: 3, totalMs: 100 });
    saveLocalRecord('challenge:nol', { round: 5, totalMs: 500 });
    saveLocalRecord('basic:kspo-dome', { round: 2, totalMs: 1 });
    saveLocalRecord('basic:kspo-dome', { round: 3, totalMs: 100 });
    expect(readLocalRecords()['basic:kspo-dome']).toEqual({ round: 3, totalMs: 100 });
    saveLocalRecord('basic:kspo-dome', { round: 3, totalMs: 99 });
    expect(readLocalRecords()).toEqual({
      'basic:kspo-dome': { round: 3, totalMs: 99 }, 'challenge:nol': { round: 5, totalMs: 500 },
    });
  });

  test('저장소 읽기/쓰기 차단은 예외를 전파하지 않는다', () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => { throw new DOMException('blocked', 'SecurityError'); });
    expect(readLocalRecords()).toEqual({});
    expect(() => saveLocalRecord('basic:kspo-dome', { round: 1, totalMs: 10 })).not.toThrow();
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new DOMException('blocked', 'SecurityError'); });
    expect(() => saveLocalRecord('basic:kspo-dome', { round: 1, totalMs: 10 })).not.toThrow();
  });
});
