import { afterEach, describe, expect, test, vi } from 'vitest';

afterEach(() => { vi.unstubAllEnvs(); vi.resetModules(); });

describe('FE-FLAG-01 feature activation', () => {
  test.each([undefined, '', 'false', 'TRUE', '1', ' true '])('does not activate nonliteral value %s', async (value) => {
    vi.stubEnv('VITE_ENABLE_INQUIRY', value);
    vi.stubEnv('VITE_ENABLE_ADMIN_DASHBOARD', value);
    const { features } = await import('./features');
    expect(features).toEqual({ inquiry: false, adminDashboard: false });
  });
  test('activates only the selected feature', async () => {
    vi.stubEnv('VITE_ENABLE_INQUIRY', 'true');
    vi.stubEnv('VITE_ENABLE_ADMIN_DASHBOARD', 'false');
    const { features } = await import('./features');
    expect(features).toEqual({ inquiry: true, adminDashboard: false });
  });
  test('activates admin independently', async () => {
    vi.stubEnv('VITE_ENABLE_INQUIRY', 'false');
    vi.stubEnv('VITE_ENABLE_ADMIN_DASHBOARD', 'true');
    const { features } = await import('./features');
    expect(features).toEqual({ inquiry: false, adminDashboard: true });
  });
});
