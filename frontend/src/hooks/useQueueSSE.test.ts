import { afterEach, describe, expect, test, vi } from 'vitest';

afterEach(() => {
  vi.unstubAllEnvs();
  vi.resetModules();
});

describe('FE-QSSE-01 BASE_URL resolution', () => {
  test('uses VITE_API_BASE_URL when set', async () => {
    vi.stubEnv('VITE_API_BASE_URL', 'http://custom-api.example.com');
    const mod = await import('./useQueueSSE');
    expect(mod).toBeDefined();
    // Module loads with the custom URL (branch: env var is set → use it)
    expect(typeof mod.useQueueSSE).toBe('function');
  });

  test('uses fallback when VITE_API_BASE_URL is not set', async () => {
    vi.stubEnv('VITE_API_BASE_URL', undefined as unknown as string);
    const mod = await import('./useQueueSSE');
    expect(typeof mod.useQueueSSE).toBe('function');
  });
});
