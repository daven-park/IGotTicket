import { afterEach, describe, expect, test, vi } from 'vitest';

afterEach(() => {
  vi.unstubAllEnvs();
  vi.resetModules();
});

describe('FE-AXIOS-01 BASE_URL resolution', () => {
  test('uses VITE_API_BASE_URL when set', async () => {
    vi.stubEnv('VITE_API_BASE_URL', 'http://custom-api.example.com');
    const { apiClient } = await import('./axios');
    expect(apiClient.defaults.baseURL).toBe('http://custom-api.example.com');
  });

  test('falls back to localhost when VITE_API_BASE_URL is not set', async () => {
    vi.stubEnv('VITE_API_BASE_URL', undefined as unknown as string);
    const { apiClient } = await import('./axios');
    expect(apiClient.defaults.baseURL).toBe('http://localhost:8080');
  });
});
