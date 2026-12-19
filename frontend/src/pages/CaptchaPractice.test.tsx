import { cleanup, fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, expect, it, vi } from 'vitest';
import * as engine from '../features/practice/engine';
import { AppRoutes } from '../AppRoutes';

afterEach(cleanup);
const button = (name: string) => screen.getByRole('button', { name });
const radio = (name: string) => screen.getByRole('radio', { name }) as HTMLInputElement;
const input = () => screen.getByRole('textbox', { name: '보안문자 입력' }) as HTMLInputElement;
const code = () => screen.getByLabelText('표시된 보안문자').textContent!;
function setup() {
  render(<MemoryRouter initialEntries={['/practice/captcha']}><AppRoutes /></MemoryRouter>);
}
function submit(value: string) {
  fireEvent.change(input(), { target: { value } });
  fireEvent.click(button('입력 완료'));
}

it('GC-02 setup and exit', () => {
  setup();
  expect(radio('보통').checked).toBe(true);
  expect(screen.getByText(/Enter/)).toBeTruthy();
  for (const level of ['쉬움', '보통', '어려움']) {
    fireEvent.click(radio(level));
    fireEvent.click(button('연습 시작'));
    expect(document.activeElement).toBe(input());
    expect(code()).toMatch(/^[A-Z]{6}$/);
    expect(screen.queryByRole('navigation')).toBeNull();
    expect(screen.queryByText(/정확도/)).toBeNull();
    if (level === '쉬움') fireEvent.click(button('나가기'));
    else fireEvent.keyDown(input(), { key: 'Escape' });
    expect(radio(level).checked).toBe(true);
  }
});

it('GC-02 retry and scoring', () => {
  setup();
  let now = 100;
  vi.spyOn(performance, 'now').mockImplementation(() => now);
  fireEvent.click(button('연습 시작'));
  const first = code();
  for (const value of ['', 'abc', '한글입력테스트']) {
    submit(value);
    fireEvent.submit(input().form!);
    expect(code()).toBe(first);
    expect(screen.queryByRole('alert')).toBeNull();
  }
  fireEvent.change(input(), { target: { value: first } });
  expect(fireEvent.keyDown(input(), { key: 'Enter', isComposing: true })).toBe(false);
  now += 1000;
  vi.spyOn(engine, 'generateCaptcha').mockReturnValueOnce(first);
  submit(first === 'AAAAAA' ? 'BBBBBB' : 'AAAAAA');
  expect(screen.getByRole('alert').textContent).toContain('새 문자');
  expect(code()).not.toBe(first);
  expect(input().value).toBe('');
  expect(document.activeElement).toBe(input());
  for (let i = 1; i <= 5; i++) {
    expect(screen.getByText(i + ' / 5')).toBeTruthy();
    now += 2000;
    submit(code().toLowerCase());
    expect(screen.queryByRole('alert')).toBeNull();
  }
  expect(screen.getByText('11.00초')).toBeTruthy();
  expect(screen.getByText('2.20초')).toBeTruthy();
  expect(screen.getByText('3.00초')).toBeTruthy();
  expect(screen.getByText('오답 1회')).toBeTruthy();
  expect(screen.getByText('83.3%')).toBeTruthy();
  fireEvent.click(button('재도전'));
  for (let i = 0; i < 5; i++) {
    now += 1000;
    submit(code());
  }
  expect(screen.getByText('100.0%')).toBeTruthy();
  expect(screen.getByText('5.00초')).toBeTruthy();
  fireEvent.click(button('난이도 변경'));
  expect(radio('보통').checked).toBe(true);
});
