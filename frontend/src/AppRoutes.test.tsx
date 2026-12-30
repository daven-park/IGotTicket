import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter, useLocation, useNavigationType } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { AppRoutes } from './AppRoutes';
import { features } from './config/features';
import { useAuthStore } from './store/authStore';

vi.mock('./api/axios', () => ({
  apiClient: {
    get: vi.fn().mockRejectedValue(new Error('Unexpected GET')),
    post: vi.fn().mockRejectedValue(new Error('Unexpected POST')),
  },
}));
vi.mock('./api/practice', () => ({ getRanking: vi.fn(async () => ({ items: [] })) }));
vi.mock('./api/time', () => ({ getServerTime: vi.fn(async () => Date.now()) }));
vi.mock('./config/features', () => ({
  features: { inquiry: false, adminDashboard: false, externalConcerts: false },
}));
vi.mock('./pages/Concerts', () => ({ default: () => <h1>Concerts page</h1> }));

beforeEach(() => {
  Object.assign(features, { inquiry: false, adminDashboard: false, externalConcerts: false });
  useAuthStore.getState().clearAuth();
});
afterEach(() => {
  cleanup();
  useAuthStore.getState().clearAuth();
});

function renderRoutes(path: string) {
  const observeLocation = vi.fn();

  function LocationProbe() {
    observeLocation(useLocation(), useNavigationType());
    return null;
  }

  render(
    <MemoryRouter initialEntries={[path]}>
      <LocationProbe />
      <AppRoutes />
    </MemoryRouter>,
  );

  return observeLocation;
}

describe('UIR-HOME-02', () => {
  it('redirects guests from /concerts to login with the return path', () => {
    const location = renderRoutes('/concerts');

    expect(location).toHaveBeenLastCalledWith(expect.objectContaining({
      pathname: '/login',
      state: { from: expect.objectContaining({ pathname: '/concerts' }) },
    }), 'REPLACE');
  });

  it('renders the practice home at /', async () => {
    await act(async () => { renderRoutes('/'); });

    expect(screen.getByRole('heading', { name: '티켓팅 연습', level: 1 })).toBeTruthy();
  });
});

describe('UIR-HOME-04', () => {
  it('redirects /external-concerts to /concerts', () => {
    Object.assign(features, { inquiry: true, adminDashboard: true, externalConcerts: true });
    useAuthStore.setState({ user: { id: 1, name: 'Tester', email: 'tester@example.com', createdAt: '', role: 'USER' } });
    const location = renderRoutes('/external-concerts');

    expect(location).toHaveBeenLastCalledWith(expect.objectContaining({ pathname: '/concerts' }), 'REPLACE');
    expect(screen.getByRole('heading', { name: 'Concerts page' })).toBeTruthy();
  });
});

describe('UIR-CLICK-03', () => {
  it('renders the quick click game at /practice/quick-click', async () => {
    Object.defineProperties(HTMLDialogElement.prototype, {
      showModal: { configurable: true, value(this: HTMLDialogElement) { this.open = true; } },
      close: { configurable: true, value(this: HTMLDialogElement) { this.open = false; } },
    });
    await act(async () => { renderRoutes('/practice/quick-click'); });
    fireEvent.click(screen.getByRole('button', { name: '공지 닫기' }));

    expect(screen.getByRole('heading', { name: '빠른 클릭', level: 1 })).toBeTruthy();
    expect(screen.getByRole<HTMLButtonElement>('button', { name: '연습 시작' }).disabled).toBe(false);
  });
});

describe('UIR-REAL-06 routes', () => {
  it('protects both the real-mode lobby and detail routes', () => {
    for (const path of ['/real', '/real/42']) {
      const location = renderRoutes(path);

      expect(location).toHaveBeenLastCalledWith(expect.objectContaining({
        pathname: '/login',
        state: { from: expect.objectContaining({ pathname: path }) },
      }), 'REPLACE');
      cleanup();
    }
  });
});

describe('UIR-REAL-07 and UIR-REAL-08 routes', () => {
  it('preserves the return path when a guest opens a real-mode queue, booking or result route', () => {
    for (const screen of ['queue', 'booking', 'result']) {
      const path = `/real/42/${screen}`;
      const location = renderRoutes(path);

      expect(location).toHaveBeenLastCalledWith(expect.objectContaining({
        pathname: '/login',
        state: { from: expect.objectContaining({ pathname: path }) },
      }), 'REPLACE');
      cleanup();
    }
  });
});

describe('UIR-PET-05 protected route', () => {
  it('preserves the pet return path and query for signed-out visitors', () => {
    const location = renderRoutes('/pet?from=menu');

    expect(location).toHaveBeenLastCalledWith(expect.objectContaining({
      pathname: '/login',
      state: { from: expect.objectContaining({ pathname: '/pet', search: '?from=menu' }) },
    }), 'REPLACE');
  });
});
