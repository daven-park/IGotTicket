import { describe, expect, test } from 'vitest';
import { PASSWORD_LIMITS, passwordValidationError } from './validation';

const generated = (length: number) => crypto.randomUUID().repeat(4).slice(0, length);

describe('R1-AUTH-04 / R1-USER-01 shared password boundaries', () => {
  test('declares the existing backend limits', () => {
    expect(PASSWORD_LIMITS).toEqual({ min: 8, max: 100 });
  });
  test.each([0, 6, 7, 101])('rejects password length %s', (length) => {
    expect(passwordValidationError(generated(length))).toMatch(/8.*100/);
  });
  test.each([8, 9, 99, 100])('accepts password length %s', (length) => {
    expect(passwordValidationError(generated(length))).toBeNull();
  });
});
