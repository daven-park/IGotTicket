import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { MemoryRouter, useLocation } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { AppRoutes } from '../AppRoutes';
import { apiClient } from '../api/axios';
import { useAuthStore } from '../store/authStore';
import type { PetItemId } from '../types/pet';

vi.mock('../api/axios', () => ({ apiClient: { get: vi.fn(), post: vi.fn() } }));
vi.mock('../components/ServerClock', () => ({ default: () => null }));

const user = { id: 1, email: 'pet@example.test', name: 'Tester', role: 'USER', createdAt: '' } as const;
const shop = [
  { itemId: 'SNACK', price: 10, xp: 25, kind: 'FOOD' },
  { itemId: 'MEAL', price: 25, xp: 70, kind: 'FOOD' },
  { itemId: 'RIBBON', price: 30, xp: 0, kind: 'DECORATION' },
];
const initialState = {
  pet: null,
  balance: 40,
  idle: { pointsEarnedToday: 0, dailyPointCap: 12 },
  species: ['CAT', 'RABBIT', 'SLIME'],
  shop,
};
const adopted = {
  ...initialState,
  pet: { species: 'RABBIT', level: 1, xp: 0, xpToNextLevel: 100, decorationId: null },
};
const zeroReward = { hours: 0, pointsGranted: 0, xpGained: 0 };
const response = <T,>(data: T) => ({ data: { success: true, data, message: null } });

function show(path: string) {
  function LocationProbe() {
    return <output aria-label="현재 경로">{useLocation().pathname}</output>;
  }
  return render(<MemoryRouter initialEntries={[path]}><LocationProbe /><AppRoutes /></MemoryRouter>);
}

function signIn() {
  useAuthStore.getState().setAuth('synthetic-access', 'synthetic-refresh', user);
}

function menuBalance() {
  return within(screen.getByRole('button', { name: 'Tester님' }));
}

beforeEach(() => {
  vi.resetAllMocks();
  useAuthStore.getState().clearAuth();
  vi.mocked(apiClient.get).mockImplementation(async (url) => {
    if (url === '/api/points/me') return response({ balance: 40 });
    if (url === '/api/pet') return response(initialState);
    return response({ items: [] });
  });
  vi.mocked(apiClient.post).mockImplementation(async (url) => {
    if (url === '/api/pet/collect') return response({ state: initialState, reward: zeroReward });
    if (url === '/api/auth/login') return response({ accessToken: 'synthetic-access', refreshToken: 'synthetic-refresh', user });
    if (url === '/api/pet/adopt') return response(adopted);
    throw new Error('Unexpected POST');
  });
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  useAuthStore.getState().clearAuth();
});

describe('UIR-PET-05 pet access and adoption', () => {
  it('returns to the pet page after login and adopts a selected CSS pet', async () => {
    show('/pet');
    expect(screen.getByLabelText('현재 경로').textContent).toBe('/login');
    fireEvent.change(screen.getByLabelText('이메일'), { target: { value: user.email } });
    fireEvent.change(screen.getByLabelText('비밀번호'), { target: { value: 'synthetic-password' } });
    await act(async () => {
      fireEvent.submit(screen.getByRole<HTMLButtonElement>('button', { name: '로그인' }).form!);
    });
    const rabbit = await screen.findByRole('button', { name: '토끼 무료 입양' });
    expect(screen.getByLabelText('현재 경로').textContent).toBe('/pet');
    expect(apiClient.get).toHaveBeenCalledWith('/api/pet');
    for (const [species, name] of [['CAT', '고양이'], ['RABBIT', '토끼'], ['SLIME', '슬라임']]) {
      const option = screen.getByRole('button', { name: `${name} 무료 입양` });
      expect(option.querySelector(`[data-species="${species}"]`)).toBeTruthy();
    }
    expect(document.querySelector('img, canvas')).toBeNull();

    fireEvent.click(rabbit);
    expect(await screen.findByText('Lv. 1')).toBeTruthy();
    expect(screen.getByRole('progressbar', { name: '경험치' }).getAttribute('value')).toBe('0');
    expect(screen.getByText('0 / 100 XP')).toBeTruthy();
    expect(apiClient.post).toHaveBeenCalledWith('/api/pet/adopt', { species: 'RABBIT' });
    expect(screen.queryByRole('button', { name: /무료 입양/ })).toBeNull();
  });

  it('opens the pet page from the signed-in user menu', async () => {
    signIn();
    show('/');
    fireEvent.click(screen.getByRole('button', { name: 'Tester님' }));
    fireEvent.click(screen.getByRole('link', { name: '내 펫' }));
    expect(await screen.findByRole('heading', { name: '내 펫', level: 1 })).toBeTruthy();
    expect(screen.getByLabelText('현재 경로').textContent).toBe('/pet');
  });
});

describe('UIR-PET-06 pet shop and rewards', () => {
  it('shows the collected rewards and applies the server purchase state', async () => {
    const before = { ...adopted, balance: 30, pet: { ...adopted.pet, xp: 70 } };
    const collected = { ...before, balance: 36, idle: { ...before.idle, pointsEarnedToday: 6 },
      pet: { ...before.pet, xp: 85 } };
    const fed = { ...collected, balance: 11, pet: { ...collected.pet, level: 2, xp: 55, xpToNextLevel: 200 } };
    const decorated = { ...fed, balance: 6, pet: { ...fed.pet, decorationId: 'RIBBON' } };
    const visibility = vi.spyOn(document, 'visibilityState', 'get').mockReturnValue('visible');
    vi.mocked(apiClient.get).mockImplementation(async (url) => response(url === '/api/pet' ? before : { balance: 40 }));
    let finishPurchase: (value: ReturnType<typeof response>) => void = () => {};
    let nextCollection = { state: collected, reward: { hours: 3, pointsGranted: 6, xpGained: 15 } };
    vi.mocked(apiClient.post).mockImplementation(async (url, body) => {
      if (url === '/api/pet/collect') return response(nextCollection);
      if ((body as { itemId: PetItemId }).itemId === 'MEAL') return new Promise((resolve) => { finishPurchase = resolve; });
      return response({ state: decorated, purchase: { itemId: 'RIBBON', pointsSpent: 30, xpGained: 0 } });
    });
    async function resume() {
      await act(async () => {
        visibility.mockReturnValue('hidden');
        document.dispatchEvent(new Event('visibilitychange'));
        visibility.mockReturnValue('visible');
        document.dispatchEvent(new Event('visibilitychange'));
      });
    }

    signIn();
    show('/pet');
    await screen.findByText('3시간, +6P, +15 XP');
    expect(screen.getByText('오늘 방치 포인트 (KST) 6 / 12P')).toBeTruthy();
    expect(screen.getByText('85 / 100 XP')).toBeTruthy();
    expect(menuBalance().getByText('36P')).toBeTruthy();

    nextCollection = { state: collected, reward: zeroReward };
    await resume();
    expect(screen.getByText('3시간, +6P, +15 XP')).toBeTruthy();

    const meal = screen.getByRole<HTMLButtonElement>('button', { name: '한 끼 구매' });
    fireEvent.click(meal);
    expect(meal.disabled).toBe(true);
    expect(screen.getByRole<HTMLButtonElement>('button', { name: '간식 구매' }).disabled).toBe(true);
    await act(async () => {});
    expect(apiClient.post).toHaveBeenCalledWith('/api/pet/feed', {
      itemId: 'MEAL', requestId: expect.stringMatching(/^[a-f\d]{8}-[a-f\d]{4}-4[a-f\d]{3}-[89ab][a-f\d]{3}-[a-f\d]{12}$/i),
    });
    await act(async () => finishPurchase(response({ state: fed, purchase: { itemId: 'MEAL', pointsSpent: 25, xpGained: 70 } })));
    expect(screen.getByText('Lv. 2')).toBeTruthy();
    const progress = screen.getByRole('progressbar', { name: '경험치' });
    expect(progress.getAttribute('value')).toBe('55');
    expect(progress.getAttribute('max')).toBe('200');
    expect(screen.getByText('55 / 200 XP')).toBeTruthy();
    expect(screen.getByText('잔액 11P')).toBeTruthy();
    expect(menuBalance().getByText('11P')).toBeTruthy();
    expect(meal.disabled).toBe(true);
    expect(screen.getAllByText('잔액 부족')).toHaveLength(2);
    fireEvent.click(meal);
    expect(vi.mocked(apiClient.post).mock.calls.filter(([url]) => url === '/api/pet/feed')).toHaveLength(1);

    nextCollection = { state: { ...fed, balance: 36 }, reward: { hours: 1, pointsGranted: 0, xpGained: 5 } };
    await resume();
    expect(screen.getByText('1시간, +0P, +5 XP')).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: '리본 구매' }));
    await screen.findByText('장착 완료');
    expect(document.querySelector('[data-decoration="RIBBON"]')).toBeTruthy();
    expect(screen.getByRole<HTMLButtonElement>('button', { name: '리본 구매' }).disabled).toBe(true);
    expect(menuBalance().getByText('6P')).toBeTruthy();
  });

  it('discards collection responses and queued checks from a signed-out session', async () => {
    const visibility = vi.spyOn(document, 'visibilityState', 'get').mockReturnValue('visible');
    let finishCollection: (value: ReturnType<typeof response>) => void = () => {};
    vi.mocked(apiClient.post).mockImplementationOnce(async () => (
      new Promise((resolve) => { finishCollection = resolve; })
    ));
    signIn();
    show('/pet');
    await screen.findByRole('button', { name: '토끼 무료 입양' });
    expect(apiClient.post).toHaveBeenCalledExactlyOnceWith('/api/pet/collect', {});

    await act(async () => {
      visibility.mockReturnValue('hidden');
      document.dispatchEvent(new Event('visibilitychange'));
      visibility.mockReturnValue('visible');
      document.dispatchEvent(new Event('visibilitychange'));
    });
    await act(async () => useAuthStore.getState().clearAuth());
    await act(async () => signIn());
    await act(async () => finishCollection(response({
      state: { ...adopted, balance: 46 },
      reward: { hours: 3, pointsGranted: 6, xpGained: 15 },
    })));

    expect(apiClient.post).toHaveBeenCalledTimes(2);
    expect(menuBalance().getByText('40P')).toBeTruthy();
    fireEvent.click(screen.getByRole('button', { name: 'Tester님' }));
    fireEvent.click(screen.getByRole('link', { name: '내 펫' }));
    expect(await screen.findByRole('button', { name: '토끼 무료 입양' })).toBeTruthy();
  });

  it('clears the initial load error when collection returns the pet state', async () => {
    vi.mocked(apiClient.get).mockImplementation(async (url) => {
      if (url === '/api/pet') throw new Error('Connection lost');
      return response({ balance: 40 });
    });

    signIn();
    await act(async () => { show('/pet'); });
    expect(screen.getByRole('button', { name: '토끼 무료 입양' })).toBeTruthy();
    expect(screen.queryByRole('alert')).toBeNull();
  });

  it('shows load and mutation errors and lets the user retry', async () => {
    let failLoad = true;
    let failAdoption = true;
    const purchase = vi.fn().mockRejectedValueOnce(new Error('Connection lost'))
      .mockResolvedValueOnce(response({ state: { ...adopted, balance: 30 }, purchase: {} }));
    vi.mocked(apiClient.get).mockImplementation(async (url) => {
      if (url === '/api/pet' && failLoad) throw new Error('Connection lost');
      return response(url === '/api/pet' ? initialState : { balance: 40 });
    });
    vi.mocked(apiClient.post).mockImplementation(async (url, body) => {
      if (url === '/api/pet/collect') throw new Error('Connection lost');
      if (url === '/api/pet/adopt') {
        if (failAdoption) throw new Error('Connection lost');
        return response(adopted);
      }
      return purchase(body);
    });

    signIn();
    show('/pet');
    expect((await screen.findByRole('alert')).textContent).toBe('펫 정보를 불러오지 못했습니다.');
    failLoad = false;
    fireEvent.click(screen.getByRole('button', { name: '다시 불러오기' }));
    fireEvent.click(await screen.findByRole('button', { name: '토끼 무료 입양' }));
    expect((await screen.findByRole('alert')).textContent).toBe('입양하지 못했습니다. 다시 시도해 주세요.');
    failAdoption = false;
    fireEvent.click(screen.getByRole('button', { name: '토끼 무료 입양' }));

    fireEvent.click(await screen.findByRole('button', { name: '간식 구매' }));
    expect((await screen.findByRole('alert')).textContent).toBe('구매를 확인하지 못했습니다. 다시 시도해 주세요.');
    fireEvent.click(screen.getByRole('button', { name: '간식 구매' }));
    await screen.findByText('잔액 30P');
    expect(screen.queryByRole('alert')).toBeNull();
    expect(purchase.mock.calls[0][0]).toEqual(purchase.mock.calls[1][0]);
  });
});
