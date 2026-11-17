import { describe, expect, test } from 'vitest';
import { authErrorMessage, loginRetryAfterSeconds } from './feedback';

describe('R1-AUTH-01 HTTP feedback conversion', () => {
  test('uses a nonempty server message', () => {
    expect(authErrorMessage({ response: { data: { message: 'server rejection' } } }, 'fallback')).toBe('server rejection');
  });
  test.each([undefined, null, {}, { response: {} }, { response: { data: {} } }, { response: { data: { message: '' } } }, { response: { data: { message: 4 } } }])('uses fallback for unknown or empty response', (error) => {
    expect(authErrorMessage(error, 'fallback')).toBe('fallback');
  });
});

describe('R1-AUTH-02 login cooldown conversion', () => {
  test.each([undefined, null, {}, { response: { status: 401 } }])('ignores non-overload failures', (error) => {
    expect(loginRetryAfterSeconds(error)).toBeNull();
  });
  test('reads a positive Retry-After value', () => {
    expect(loginRetryAfterSeconds({ response: { status: 429, headers: { 'retry-after': '3' } } })).toBe(3);
  });
  test.each([undefined, '', 'invalid', '0', '-4'])('preserves the minimum1 fallback', (value) => {
    expect(loginRetryAfterSeconds({ response: { status: 429, headers: { 'retry-after': value } } })).toBe(1);
  });
  test('handles an absent header map', () => {
    expect(loginRetryAfterSeconds({ response: { status: 429 } })).toBe(1);
  });
});
