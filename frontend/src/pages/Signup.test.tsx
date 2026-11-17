import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, beforeEach, describe, expect, test, vi } from 'vitest';
import Signup from './Signup';

const hook = vi.hoisted(() => ({ signup: vi.fn(), loading: false, error: null as string | null }));
vi.mock('../hooks/useAuth', () => ({ useAuth: () => hook }));
const generated = (length: number) => crypto.randomUUID().repeat(4).slice(0, length);

beforeEach(() => { hook.signup.mockReset().mockResolvedValue(undefined); hook.loading = false; hook.error = null; });
afterEach(cleanup);

function form(password: string, options: { name?: string; email?: string; confirm?: string } = {}) {
  const view = render(<MemoryRouter><Signup /></MemoryRouter>);
  fireEvent.change(screen.getByPlaceholderText('홍길동'), { target: { value: options.name ?? 'Fixture' } });
  fireEvent.change(screen.getByPlaceholderText('user@example.com'), { target: { value: options.email ?? 'fixture@example.test' } });
  fireEvent.change(view.container.querySelector('input[type="password"]')!, { target: { value: password } });
  fireEvent.change(screen.getByPlaceholderText('비밀번호 재입력'), { target: { value: options.confirm ?? password } });
  fireEvent.submit(view.container.querySelector('form')!);
  return view;
}

describe('R1-AUTH-04 signup validation', () => {
  test.each([7, 101])('rejects password length %s before calling signup', (length) => {
    form(generated(length));
    expect(hook.signup).not.toHaveBeenCalled();
    expect(screen.getByText(/8.*100/)).toBeTruthy();
  });
  test.each([8, 100])('submits matching password length %s and trimmed name', async (length) => {
    const password = generated(length);
    form(password, { name: ' Fixture ' });
    await waitFor(() => expect(hook.signup).toHaveBeenCalledWith({ name: 'Fixture', email: 'fixture@example.test', password }));
    expect(screen.getByPlaceholderText(/8.*100/)).toBeTruthy();
  });
  test.each([{ name: 'a' }, { email: 'invalid' }, { confirm: generated(8) }])('preserves other input validation', (options) => {
    form(generated(8), options);
    expect(hook.signup).not.toHaveBeenCalled();
  });
  test('shows API feedback and disables a pending signup', () => {
    hook.loading = true;
    hook.error = 'server rejection';
    render(<MemoryRouter><Signup /></MemoryRouter>);
    expect(screen.getByText('server rejection')).toBeTruthy();
    expect((screen.getByRole('button') as HTMLButtonElement).disabled).toBe(true);
  });
});
