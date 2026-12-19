import { beforeEach, describe, expect, test, vi } from 'vitest';
import type { PracticeScope } from '../../api/practice';
import { BEST_RECORD_KEY } from './engine';
import {
  bestForUpload, clearContinuation, readContinuation, resultRequest, saveContinuation, scopeKey, uploadKey,
  type PracticeContinuation,
} from './practiceContinuation';

const practice: PracticeScope = { mode: 'practice', siteId: 'basic', venueId: 'kspo-dome' };
const challenge: PracticeScope = { mode: 'challenge', siteId: 'nol', venueId: null };
const intentKey = 'ticketvault-practice-continuation';
const now = Date.parse('2026-11-24T00:00:00Z');

beforeEach(() => {
  localStorage.clear();
  sessionStorage.clear();
  vi.spyOn(Date, 'now').mockReturnValue(now);
});

describe('PRAC-08 업로드할 최고 기록', () => {
  test('모드별 키와 업로드 식별자를 구분한다', () => {
    expect(scopeKey(practice)).toBe('practice:basic:kspo-dome');
    expect(scopeKey(challenge)).toBe('challenge:nol:all');
    expect(uploadKey({ ...challenge, reachedRound: 2, totalMs: 12 })).toBe('challenge:nol:all:2:12');
  });

  test('현재 조건의 로컬/메모리 기록 중 더 좋은 것을 사용한다', () => {
    expect(bestForUpload(practice)).toBeUndefined();
    expect(bestForUpload(practice, { round: 1, totalMs: 10 })).toEqual({ round: 1, totalMs: 10 });
    localStorage.setItem(BEST_RECORD_KEY, JSON.stringify({
      'basic:kspo-dome': { round: 2, totalMs: 20 }, 'challenge:nol': { round: 3, totalMs: 40 },
    }));
    expect(bestForUpload(practice, { round: 1, totalMs: 10 })).toEqual({ round: 2, totalMs: 20 });
    expect(bestForUpload(practice, { round: 4, totalMs: 50 })).toEqual({ round: 4, totalMs: 50 });
    expect(bestForUpload(practice, { round: 2, totalMs: 20 })).toEqual({ round: 2, totalMs: 20 });
    expect(bestForUpload(challenge)).toEqual({ round: 3, totalMs: 40 });
  });

  test('소수 밀리초를 반올림하고 0ms는 양수 정수로 만든다', () => {
    expect(resultRequest(practice, { round: 2, totalMs: 12.6 })).toEqual({ ...practice, reachedRound: 2, totalMs: 13 });
    expect(resultRequest(challenge, { round: 1, totalMs: 0 })).toEqual({ ...challenge, reachedRound: 1, totalMs: 1 });
    expect(resultRequest(practice, { round: 10000, totalMs: 86400000 })).toMatchObject({ reachedRound: 10000, totalMs: 86400000 });
  });

  test.each([undefined, { round: 0, totalMs: 1 }, { round: 10001, totalMs: 1 },
    { round: -1, totalMs: 1 }, { round: 1.5, totalMs: 1 }, { round: 1, totalMs: -1 },
    { round: 1, totalMs: Infinity }, { round: 1, totalMs: 86400001 }])
  ('완료되지 않았거나 서버 범위를 벗어난 기록 %j는 제출하지 않는다', (record) => {
    expect(resultRequest(practice, record)).toBeNull();
  });
});

describe('PRAC-01/08 일회성 로그인 복귀 요청', () => {
  test('시작/업로드 의도를 저장·읽고 소비 후 제거한다', () => {
    expect(readContinuation()).toBeUndefined();
    const start: PracticeContinuation = { kind: 'start', scope: practice, issuedAt: now };
    expect(saveContinuation(start)).toBe(true);
    expect(readContinuation()).toEqual(start);
    const upload: PracticeContinuation = { kind: 'upload', scope: challenge, issuedAt: now, record: { round: 3, totalMs: 10 } };
    expect(saveContinuation(upload)).toBe(true);
    expect(readContinuation()).toEqual(upload);
    expect(clearContinuation()).toBe(true);
    expect(readContinuation()).toBeUndefined();
  });

  test('15분의 경계는 허용하고 이후와 미래 시각은 거부한다', () => {
    for (const [age, accepted] of [[900000, true], [900001, false], [-1, false]] as const) {
      sessionStorage.setItem(intentKey, JSON.stringify({ kind: 'start', scope: practice, issuedAt: now - age }));
      expect(readContinuation() !== undefined).toBe(accepted);
    }
  });

  test.each([
    'null', '3', '{broken', JSON.stringify({}),
    JSON.stringify({ kind: 'start', scope: null, issuedAt: now }),
    JSON.stringify({ kind: 'start', scope: 'bad', issuedAt: now }),
    JSON.stringify({ kind: 'start', scope: { ...practice, mode: 'invalid' }, issuedAt: now }),
    JSON.stringify({ kind: 'start', scope: { ...practice, siteId: 'invalid' }, issuedAt: now }),
    JSON.stringify({ kind: 'start', scope: { ...practice, venueId: null }, issuedAt: now }),
    JSON.stringify({ kind: 'start', scope: { ...challenge, venueId: 'kspo-dome' }, issuedAt: now }),
    JSON.stringify({ kind: 'start', scope: practice, issuedAt: 'bad' }),
    JSON.stringify({ kind: 'start', scope: practice }),
    JSON.stringify({ kind: 'invalid', scope: practice, issuedAt: now }),
    JSON.stringify({ kind: 'upload', scope: practice, issuedAt: now, record: {} }),
    JSON.stringify({ kind: 'upload', scope: practice, issuedAt: now, record: { round: 0, totalMs: 0 } }),
  ])('손상·잘못된 조건의 복귀 요청 %s를 거부한다', (value) => {
    sessionStorage.setItem(intentKey, value);
    expect(readContinuation()).toBeUndefined();
  });

  test('저장소 오류를 전파하지 않는다', () => {
    vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => { throw new DOMException('blocked', 'SecurityError'); });
    expect(readContinuation()).toBeUndefined();
    vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => { throw new DOMException('blocked', 'SecurityError'); });
    expect(saveContinuation({ kind: 'start', scope: practice, issuedAt: now })).toBe(false);
    vi.spyOn(Storage.prototype, 'removeItem').mockImplementation(() => { throw new DOMException('blocked', 'SecurityError'); });
    expect(clearContinuation()).toBe(false);
  });
});

test('GC-03 로그인 복귀', () => {
  const action = { kind: 'start', scope: practice, issuedAt: now } as const;
  saveContinuation({ ...action, competition: true });
  expect(readContinuation()).toEqual({ ...action, competition: true });
  for (const value of [action, { ...action, competition: 'true' }, { ...action, scope: challenge, competition: true },
    { ...action, kind: 'upload', record: { round: 1, totalMs: 10 }, competition: true }]) {
    sessionStorage.setItem(intentKey, JSON.stringify(value));
    expect(readContinuation()).toMatchObject({ kind: value.kind, scope: value.scope });
    expect(readContinuation()).not.toHaveProperty('competition');
  }
});
