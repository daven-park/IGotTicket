import { act, cleanup, renderHook } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest';
import { useAuth } from './useAuth';
import { useAuthStore } from '../store/authStore';
import type { User } from '../types/user';

const api = vi.hoisted(() => ({ login: vi.fn(), signup: vi.fn(), logout: vi.fn(), navigate: vi.fn() }));
vi.mock('../api/auth', () => ({ login: api.login, signup: api.signup, logout: api.logout }));
vi.mock('react-router-dom', () => ({ useNavigate: () => api.navigate }));

const member: User = { id: 1, email: 'fixture@example.test', name: 'Fixture', role: 'USER', createdAt: '2026-11-17T00:00:00Z' };
const credentials = () => ({ email: member.email, password: crypto.randomUUID() });
const response = () => ({ user: member, accessToken: crypto.randomUUID(), refreshToken: crypto.randomUUID() });

beforeEach(() => {
  vi.resetAllMocks();
  localStorage.clear();
  useAuthStore.getState().clearAuth();
});
afterEach(() => { cleanup(); vi.useRealTimers(); });

describe('R1-AUTH-01 login lifecycle', () => {
  test('saves the returned identity and navigates to the requested destination', async () => {
    const result = response();
    api.login.mockResolvedValue(result);
    const { result: hook } = renderHook(() => useAuth());
    await act(async () => { await hook.current.login(credentials(), '/bookings'); });
    expect(useAuthStore.getState()).toMatchObject({ accessToken: result.accessToken, refreshToken: result.refreshToken, user: member });
    expect(api.navigate).toHaveBeenCalledWith('/bookings');
    expect(hook.current.loading).toBe(false);
    expect(hook.current.error).toBeNull();
  });
  test('exposes pending work and clears loading after a rejection', async () => {
    let reject: (error: unknown) => void = () => {};
    api.login.mockReturnValue(new Promise((_resolve, rejectRequest) => { reject = rejectRequest; }));
    const { result: hook } = renderHook(() => useAuth());
    let pending: Promise<void> = Promise.resolve();
    act(() => { pending = hook.current.login(credentials()); });
    expect(hook.current.loading).toBe(true);
    await act(async () => { reject({ response: { data: { message: 'rejected' } } }); await pending; });
    expect(hook.current.loading).toBe(false);
    expect(hook.current.error).toBe('rejected');
    expect(api.navigate).not.toHaveBeenCalled();
  });
  test('uses fallback on an ordinary failure and clears it on the next success', async () => {
    api.login.mockRejectedValueOnce(new Error('fixture request failure')).mockResolvedValueOnce(response());
    const { result: hook } = renderHook(() => useAuth());
    await act(async () => { await hook.current.login(credentials()); });
    expect(hook.current.error).toBeTruthy();
    await act(async () => { await hook.current.login(credentials()); });
    expect(hook.current.error).toBeNull();
    expect(api.navigate).toHaveBeenCalledWith('/');
  });
});

describe('R1-AUTH-02 cooldown', () => {
  test('suppresses repeated login until countdown reaches zero', async () => {
    vi.useFakeTimers();
    api.login.mockRejectedValueOnce({ response: { status: 429, headers: { 'retry-after': '2' } } }).mockResolvedValueOnce(response());
    const { result: hook } = renderHook(() => useAuth());
    const data = credentials();
    await act(async () => { await hook.current.login(data); });
    expect(hook.current.retryAfterSeconds).toBe(2);
    await act(async () => { await hook.current.login(data); });
    expect(api.login).toHaveBeenCalledTimes(1);
    await act(async () => { await vi.advanceTimersByTimeAsync(1000); });
    expect(hook.current.retryAfterSeconds).toBe(1);
    await act(async () => { await vi.advanceTimersByTimeAsync(1000); });
    expect(hook.current.retryAfterSeconds).toBe(0);
    await act(async () => { await hook.current.login(data); });
    expect(api.login).toHaveBeenCalledTimes(2);
    expect(api.navigate).toHaveBeenCalledWith('/');
  });
  test('releases its scheduled timer when unmounted', async () => {
    vi.useFakeTimers();
    api.login.mockRejectedValue({ response: { status: 429 } });
    const { result: hook, unmount } = renderHook(() => useAuth());
    await act(async () => { await hook.current.login(credentials()); });
    expect(hook.current.retryAfterSeconds).toBe(1);
    expect(vi.getTimerCount()).toBe(1);
    unmount();
    expect(vi.getTimerCount()).toBe(0);
  });
});

describe('R1-AUTH-03 signup and logout', () => {
  test('signup success navigates to login', async () => {
    api.signup.mockResolvedValue(member);
    const { result: hook } = renderHook(() => useAuth());
    const data = { ...credentials(), name: member.name };
    await act(async () => { await hook.current.signup(data); });
    expect(api.signup).toHaveBeenCalledWith(data);
    expect(api.navigate).toHaveBeenCalledWith('/login');
    expect(hook.current.loading).toBe(false);
  });
  test.each([{ response: { data: { message: 'signup rejected' } } }, new Error('fixture rejection')])('signup failure releases loading without navigation', async (error) => {
    api.signup.mockRejectedValue(error);
    const { result: hook } = renderHook(() => useAuth());
    await act(async () => { await hook.current.signup({ ...credentials(), name: member.name }); });
    expect(hook.current.error).toBeTruthy();
    expect(hook.current.loading).toBe(false);
    expect(api.navigate).not.toHaveBeenCalled();
  });
  test.each([false, true])('logout clears auth even when the request fails=%s', async (fails) => {
    const state = response();
    useAuthStore.getState().setAuth(state.accessToken, state.refreshToken, member);
    if (fails) api.logout.mockRejectedValue(new Error('fixture rejection'));
    else api.logout.mockResolvedValue(undefined);
    const { result: hook } = renderHook(() => useAuth());
    await act(async () => { await hook.current.logout(); });
    expect(api.logout).toHaveBeenCalledWith(state.refreshToken);
    expect(useAuthStore.getState()).toMatchObject({ user: null, accessToken: null, refreshToken: null, isAdmin: false });
    expect(api.navigate).toHaveBeenCalledWith('/login');
  });
  test('logout without refresh state does not call the server', async () => {
    const { result: hook } = renderHook(() => useAuth());
    await act(async () => { await hook.current.logout(); });
    expect(api.logout).not.toHaveBeenCalled();
    expect(api.navigate).toHaveBeenCalledWith('/login');
  });
});
