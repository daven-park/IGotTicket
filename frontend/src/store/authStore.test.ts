import { beforeEach, describe, expect, test, vi } from 'vitest';
import type { User } from '../types/user';

beforeEach(() => { localStorage.clear(); vi.resetModules(); });

const user = (role: User['role']): User => ({ id: 1, email: 'fixture@example.test', name: 'fixture', role, createdAt: '2026-11-17T00:00:00Z' });

describe('FE-AUTH-01 auth state lifecycle', () => {
  test.each(['ADMIN', 'USER'] as const)('persists login and derives role %s', async (role) => {
    const { useAuthStore } = await import('./authStore');
    const access = crypto.randomUUID();
    const refresh = crypto.randomUUID();
    useAuthStore.getState().setAuth(access, refresh, user(role));
    expect(useAuthStore.getState()).toMatchObject({ accessToken: access, refreshToken: refresh, user: user(role), isAdmin: role === 'ADMIN' });
    vi.resetModules();
    const restored = await import('./authStore');
    expect(restored.useAuthStore.getState()).toMatchObject({ accessToken: access, refreshToken: refresh, user: user(role), isAdmin: role === 'ADMIN' });
  });
  test('starts anonymous and clears all persisted login fields', async () => {
    const { useAuthStore } = await import('./authStore');
    expect(useAuthStore.getState()).toMatchObject({ accessToken: null, refreshToken: null, user: null, isAdmin: false });
    useAuthStore.getState().setAuth(crypto.randomUUID(), crypto.randomUUID(), user('ADMIN'));
    useAuthStore.getState().clearAuth();
    vi.resetModules();
    const { useAuthStore: restored } = await import('./authStore');
    expect(restored.getState()).toMatchObject({ accessToken: null, refreshToken: null, user: null, isAdmin: false });
  });
});
