import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest';
import { renderHook, act } from '@testing-library/react';

vi.mock('../store/authStore', () => ({
  useAuthStore: vi.fn(),
}));

vi.mock('react-router-dom', () => ({
  useNavigate: vi.fn(),
}));

vi.mock('../api/auth', () => ({
  login: vi.fn(),
  signup: vi.fn(),
  logout: vi.fn(),
}));

import { useAuth } from './useAuth';
import { useAuthStore } from '../store/authStore';
import { useNavigate } from 'react-router-dom';
import * as authApi from '../api/auth';

const mockNavigate = vi.fn();
const mockSetAuth = vi.fn();
const mockClearAuth = vi.fn();

const LOGIN_RES = {
  accessToken: 'at',
  refreshToken: 'rt',
  user: { id: 1, email: 'e@e.com', name: 'User', role: 'USER' as const, createdAt: '2026-11-17T00:00:00Z' },
};

function setupAuthStore(overrides: { refreshToken?: string | null } = {}) {
  vi.mocked(useAuthStore).mockReturnValue({
    setAuth: mockSetAuth,
    clearAuth: mockClearAuth,
    refreshToken: overrides.refreshToken !== undefined ? overrides.refreshToken : 'stored-rt',
  } as ReturnType<typeof useAuthStore>);
}

beforeEach(() => {
  mockNavigate.mockReset();
  mockSetAuth.mockReset();
  mockClearAuth.mockReset();
  vi.mocked(useNavigate).mockReturnValue(mockNavigate);
  vi.mocked(authApi.login).mockReset();
  vi.mocked(authApi.signup).mockReset();
  vi.mocked(authApi.logout).mockReset();
  setupAuthStore();
});

afterEach(() => vi.useRealTimers());

describe('FE-AUTH-02 useAuth login', () => {
  test('successful login sets auth and navigates to default path', async () => {
    vi.mocked(authApi.login).mockResolvedValueOnce(LOGIN_RES);

    const { result } = renderHook(() => useAuth());
    await act(async () => {
      await result.current.login({ email: 'e@e.com', password: 'pass' });
    });

    expect(mockSetAuth).toHaveBeenCalledWith('at', 'rt', LOGIN_RES.user);
    expect(mockNavigate).toHaveBeenCalledWith('/');
    expect(result.current.error).toBeNull();
  });

  test('successful login navigates to custom redirect path', async () => {
    vi.mocked(authApi.login).mockResolvedValueOnce(LOGIN_RES);

    const { result } = renderHook(() => useAuth());
    await act(async () => {
      await result.current.login({ email: 'e@e.com', password: 'pass' }, '/concerts');
    });

    expect(mockNavigate).toHaveBeenCalledWith('/concerts');
  });

  test('429 response sets retryAfterSeconds and error from header', async () => {
    vi.mocked(authApi.login).mockRejectedValueOnce({
      response: {
        status: 429,
        headers: { 'retry-after': '10' },
        data: {},
      },
    });

    const { result } = renderHook(() => useAuth());
    await act(async () => {
      await result.current.login({ email: 'e@e.com', password: 'pass' });
    });

    expect(result.current.retryAfterSeconds).toBe(10);
    expect(result.current.error).toContain('10초');
    expect(mockSetAuth).not.toHaveBeenCalled();
  });

  test('429 response without retry-after header defaults to 1 second', async () => {
    vi.mocked(authApi.login).mockRejectedValueOnce({
      response: { status: 429, headers: {}, data: {} },
    });

    const { result } = renderHook(() => useAuth());
    await act(async () => {
      await result.current.login({ email: 'e@e.com', password: 'pass' });
    });

    expect(result.current.retryAfterSeconds).toBe(1);
  });

  test('login is blocked while retryAfterSeconds > 0', async () => {
    vi.mocked(authApi.login).mockRejectedValueOnce({
      response: { status: 429, headers: { 'retry-after': '5' }, data: {} },
    });

    const { result } = renderHook(() => useAuth());
    await act(async () => {
      await result.current.login({ email: 'e@e.com', password: 'pass' });
    });

    // Now retryAfterSeconds = 5; second login attempt should be blocked
    vi.mocked(authApi.login).mockResolvedValueOnce(LOGIN_RES);
    await act(async () => {
      await result.current.login({ email: 'e@e.com', password: 'pass' });
    });

    // authApi.login should have been called only once (the first call)
    expect(authApi.login).toHaveBeenCalledTimes(1);
  });

  test('non-429 error sets error message from response body', async () => {
    vi.mocked(authApi.login).mockRejectedValueOnce({
      response: { status: 401, data: { message: '이메일 또는 비밀번호가 올바르지 않습니다.' } },
    });

    const { result } = renderHook(() => useAuth());
    await act(async () => {
      await result.current.login({ email: 'e@e.com', password: 'wrong' });
    });

    expect(result.current.error).toBe('이메일 또는 비밀번호가 올바르지 않습니다.');
    expect(mockSetAuth).not.toHaveBeenCalled();
  });

  test('error without response message falls back to default message', async () => {
    vi.mocked(authApi.login).mockRejectedValueOnce(new Error('network'));

    const { result } = renderHook(() => useAuth());
    await act(async () => {
      await result.current.login({ email: 'e@e.com', password: 'pass' });
    });

    expect(result.current.error).toBe('로그인에 실패했습니다.');
  });
});

describe('FE-AUTH-03 useAuth signup', () => {
  test('successful signup navigates to login', async () => {
    vi.mocked(authApi.signup).mockResolvedValueOnce({
      id: 1, email: 'e@e.com', name: 'User', role: 'USER' as const, createdAt: '2026-11-17',
    });

    const { result } = renderHook(() => useAuth());
    await act(async () => {
      await result.current.signup({ email: 'e@e.com', password: 'pass', name: 'User' });
    });

    expect(mockNavigate).toHaveBeenCalledWith('/login');
    expect(result.current.error).toBeNull();
  });

  test('failed signup sets error message', async () => {
    vi.mocked(authApi.signup).mockRejectedValueOnce({
      response: { data: { message: '이미 사용 중인 이메일입니다.' } },
    });

    const { result } = renderHook(() => useAuth());
    await act(async () => {
      await result.current.signup({ email: 'e@e.com', password: 'pass', name: 'User' });
    });

    expect(result.current.error).toBe('이미 사용 중인 이메일입니다.');
  });
});

describe('FE-AUTH-04 useAuth logout', () => {
  test('logout with refreshToken calls logoutApi then clears auth', async () => {
    setupAuthStore({ refreshToken: 'stored-rt' });
    vi.mocked(authApi.logout).mockResolvedValueOnce(undefined);

    const { result } = renderHook(() => useAuth());
    await act(async () => {
      await result.current.logout();
    });

    expect(authApi.logout).toHaveBeenCalledWith('stored-rt');
    expect(mockClearAuth).toHaveBeenCalled();
    expect(mockNavigate).toHaveBeenCalledWith('/login');
  });

  test('logout without refreshToken skips API call and clears auth', async () => {
    setupAuthStore({ refreshToken: null });

    const { result } = renderHook(() => useAuth());
    await act(async () => {
      await result.current.logout();
    });

    expect(authApi.logout).not.toHaveBeenCalled();
    expect(mockClearAuth).toHaveBeenCalled();
    expect(mockNavigate).toHaveBeenCalledWith('/login');
  });

  test('logout clears auth even when logoutApi throws', async () => {
    setupAuthStore({ refreshToken: 'stored-rt' });
    vi.mocked(authApi.logout).mockRejectedValueOnce(new Error('server error'));

    const { result } = renderHook(() => useAuth());
    await act(async () => {
      await result.current.logout();
    });

    expect(mockClearAuth).toHaveBeenCalled();
    expect(mockNavigate).toHaveBeenCalledWith('/login');
  });
});

describe('FE-AUTH-05 retryAfterSeconds countdown', () => {
  test('countdown timer decrements retryAfterSeconds each second', async () => {
    vi.useFakeTimers();
    vi.mocked(authApi.login).mockRejectedValueOnce({
      response: { status: 429, headers: { 'retry-after': '3' }, data: {} },
    });

    const { result } = renderHook(() => useAuth());
    await act(async () => {
      await result.current.login({ email: 'e@e.com', password: 'pass' });
    });

    expect(result.current.retryAfterSeconds).toBe(3);

    await act(async () => {
      await vi.advanceTimersByTimeAsync(1000);
    });
    expect(result.current.retryAfterSeconds).toBe(2);

    await act(async () => {
      await vi.advanceTimersByTimeAsync(1000);
    });
    expect(result.current.retryAfterSeconds).toBe(1);
  });
});
