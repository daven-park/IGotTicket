import { beforeEach, describe, expect, test } from 'vitest';
import { renderHook, act } from '@testing-library/react';
import { useTheme } from './useTheme';

beforeEach(() => {
  localStorage.clear();
  document.documentElement.classList.remove('dark');
});

describe('FE-THEME-01 getInitialTheme', () => {
  test('defaults to light when no saved preference', () => {
    const { result } = renderHook(() => useTheme());
    expect(result.current.theme).toBe('light');
    expect(result.current.isDark).toBe(false);
  });

  test('restores saved dark preference', () => {
    localStorage.setItem('theme', 'dark');
    const { result } = renderHook(() => useTheme());
    expect(result.current.theme).toBe('dark');
    expect(result.current.isDark).toBe(true);
  });

  test('restores saved light preference', () => {
    localStorage.setItem('theme', 'light');
    const { result } = renderHook(() => useTheme());
    expect(result.current.theme).toBe('light');
    expect(result.current.isDark).toBe(false);
  });

  test('ignores invalid saved value and defaults to light', () => {
    localStorage.setItem('theme', 'system');
    const { result } = renderHook(() => useTheme());
    expect(result.current.theme).toBe('light');
  });
});

describe('FE-THEME-02 toggle', () => {
  test('toggles from light to dark', () => {
    const { result } = renderHook(() => useTheme());
    act(() => { result.current.toggle(); });
    expect(result.current.theme).toBe('dark');
    expect(result.current.isDark).toBe(true);
  });

  test('toggles from dark to light', () => {
    localStorage.setItem('theme', 'dark');
    const { result } = renderHook(() => useTheme());
    act(() => { result.current.toggle(); });
    expect(result.current.theme).toBe('light');
    expect(result.current.isDark).toBe(false);
  });

  test('applies dark class to document root when dark', () => {
    const { result } = renderHook(() => useTheme());
    act(() => { result.current.toggle(); });
    expect(document.documentElement.classList.contains('dark')).toBe(true);
  });

  test('removes dark class from document root when light', () => {
    localStorage.setItem('theme', 'dark');
    const { result } = renderHook(() => useTheme());
    act(() => { result.current.toggle(); });
    expect(document.documentElement.classList.contains('dark')).toBe(false);
  });

  test('persists theme preference to localStorage', () => {
    const { result } = renderHook(() => useTheme());
    act(() => { result.current.toggle(); });
    expect(localStorage.getItem('theme')).toBe('dark');
    act(() => { result.current.toggle(); });
    expect(localStorage.getItem('theme')).toBe('light');
  });
});
