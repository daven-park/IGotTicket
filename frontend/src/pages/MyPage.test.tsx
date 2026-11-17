import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest';
import MyPage from './MyPage';
import { useAuthStore } from '../store/authStore';
import type { User } from '../types/user';

const update = vi.hoisted(() => vi.fn());
vi.mock('../api/user', () => ({ updateMe: update }));
const member: User = { id: 1, email: 'fixture@example.test', name: 'Fixture', role: 'USER', createdAt: '2026-11-17T00:00:00Z' };
const generated = (length: number) => crypto.randomUUID().repeat(4).slice(0, length);

beforeEach(() => {
  update.mockReset().mockResolvedValue({ ...member, name: 'Updated' });
  localStorage.clear();
  useAuthStore.getState().setAuth(crypto.randomUUID(), crypto.randomUUID(), member);
});
afterEach(cleanup);

function submit(password = '', confirm = password, name = 'Updated') {
  const view = render(<MyPage />);
  fireEvent.change(screen.getByRole('textbox'), { target: { value: name } });
  if (password) {
    fireEvent.change(view.container.querySelector('input[type="password"]')!, { target: { value: password } });
    fireEvent.change(screen.getByPlaceholderText('비밀번호 재입력'), { target: { value: confirm } });
  }
  fireEvent.submit(view.container.querySelector('form')!);
  return view;
}

describe('R1-USER-01 optional profile password', () => {
  test.each([7, 101])('rejects password length %s without changing auth', (length) => {
    const previous = useAuthStore.getState();
    submit(generated(length));
    expect(update).not.toHaveBeenCalled();
    expect(useAuthStore.getState()).toBe(previous);
    expect(screen.getByText(/8.*100/)).toBeTruthy();
  });
  test.each([8, 100])('accepts matching password length %s', async (length) => {
    const password = generated(length);
    submit(password);
    await waitFor(() => expect(update).toHaveBeenCalledWith({ name: 'Updated', password }));
    expect(screen.getByPlaceholderText(/8.*100/)).toBeTruthy();
  });
  test('omits an unchanged password and trims the submitted name', async () => {
    submit('', '', ' Updated ');
    await waitFor(() => expect(update).toHaveBeenCalledWith({ name: 'Updated' }));
  });
  test('preserves name and confirmation validation', () => {
    const first = submit(generated(8), generated(8));
    expect(update).not.toHaveBeenCalled();
    first.unmount();
    submit('', '', 'a');
    expect(update).not.toHaveBeenCalled();
  });
  test.each(['accessToken', 'refreshToken'] as const)('rejects a missing %s', (field) => {
    useAuthStore.setState({ [field]: null });
    submit();
    expect(update).not.toHaveBeenCalled();
  });
});

describe('R1-USER-02 profile response lifecycle', () => {
  test('uses the saved profile and clears password fields after success', async () => {
    const previous = useAuthStore.getState();
    const view = submit(generated(8));
    await waitFor(() => expect(useAuthStore.getState().user?.name).toBe('Updated'));
    expect(useAuthStore.getState()).toMatchObject({ accessToken: previous.accessToken, refreshToken: previous.refreshToken, isAdmin: false });
    expect((view.container.querySelector('input[type="password"]') as HTMLInputElement).value).toBe('');
    expect(screen.queryByPlaceholderText('비밀번호 재입력')).toBeNull();
  });
  test('preserves the saved identity after a failed request', async () => {
    update.mockRejectedValue(new Error('fixture rejection'));
    const previous = useAuthStore.getState();
    const view = submit();
    await waitFor(() => expect((screen.getByRole('button') as HTMLButtonElement).disabled).toBe(false));
    expect(update).toHaveBeenCalledTimes(1);
    expect(useAuthStore.getState()).toBe(previous);
    expect(view.container.querySelector('.bg-red-50')).not.toBeNull();
  });
  test('disables the save action while a request is pending', async () => {
    let resolve: (value: User) => void = () => {};
    update.mockReturnValue(new Promise((done) => { resolve = done; }));
    submit();
    expect((screen.getByRole('button') as HTMLButtonElement).disabled).toBe(true);
    await act(async () => { resolve({ ...member, name: 'Updated' }); });
    expect((screen.getByRole('button') as HTMLButtonElement).disabled).toBe(false);
  });
  test('renders no form without a saved user', () => {
    useAuthStore.getState().clearAuth();
    expect(render(<MyPage />).container.firstChild).toBeNull();
  });
  test('renders an admin profile with an absent creation date', () => {
    useAuthStore.setState({ user: { ...member, role: 'ADMIN', createdAt: '' }, isAdmin: true });
    render(<MyPage />);
    expect(screen.getByText('관리자')).toBeTruthy();
  });
});
