import { act, cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { MemoryRouter } from 'react-router-dom';
import Concerts from './Concerts';
import { getExternalConcerts } from '../api/externalConcert';
import { features } from '../config/features';
import type { PageResponse } from '../types/common';
import type { ExternalConcert } from '../types/externalConcert';

vi.mock('../api/externalConcert', () => ({ getExternalConcerts: vi.fn() }));
vi.mock('../config/features', () => ({ features: { externalConcerts: true } }));

const listConcert: ExternalConcert = {
  id: 1,
  externalId: 'list',
  source: 'YES24',
  title: '전체 목록 공연',
  venue: '테스트 홀',
  startDate: '2027-01-10',
  endDate: '2027-01-10',
  posterUrl: null,
  detailUrl: 'https://example.test/list',
  lastSeenAt: '2026-12-30T12:00:00',
};

const upcoming: ExternalConcert[] = [
  {
    ...listConcert,
    id: 30,
    externalId: 'first',
    title: '첫 공연',
    startDate: '2026-12-31',
    endDate: '2026-12-31',
    posterUrl: 'https://example.test/poster.jpg',
    detailUrl: 'https://example.test/first',
  },
  {
    ...listConcert,
    id: 20,
    externalId: 'second',
    source: 'MELON_TICKET',
    title: '두 번째 공연',
    startDate: '2027-01-01',
    endDate: '2027-01-01',
    venue: null,
  },
  {
    ...listConcert,
    id: 10,
    externalId: 'third',
    title: '세 번째 공연',
    startDate: '2027-01-05',
    endDate: '2027-01-05',
  },
];

function page(content: ExternalConcert[], size: number): PageResponse<ExternalConcert> {
  return { content, page: 0, size, totalElements: content.length, totalPages: content.length ? 1 : 0 };
}

const api = vi.mocked(getExternalConcerts);
const carouselName = '추천 콘서트';

async function show() {
  const view = render(<MemoryRouter><Concerts /></MemoryRouter>);
  await act(async () => {});
  return view;
}

function carousel() {
  return within(screen.getByRole('region', { name: carouselName }));
}

beforeEach(() => {
  features.externalConcerts = true;
  vi.useFakeTimers();
  // It is already December 31 in Seoul even though UTC is still December 30.
  vi.setSystemTime(new Date('2026-12-30T15:10:00Z'));
  api.mockImplementation(async ({ size }) => page(size === 10 ? upcoming : [listConcert], size));
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.resetAllMocks();
});

it('UIR-MK-14 shows the concert coming-soon panel without catalog requests', async () => {
  features.externalConcerts = false;
  await show();

  expect(screen.getByRole('heading', { level: 1, name: '콘서트 모아보기' })).toBeTruthy();
  expect(screen.getByText('LIVE CONCERTS')).toBeTruthy();
  expect(screen.getByText('여러 예매처에 등록된 공연을 출처별로 모아 보여 줍니다. 예매는 각 예매처 페이지에서 합니다.')).toBeTruthy();
  const panel = within(screen.getByRole('region', { name: '준비 중입니다' }));
  expect(panel.getByRole('heading', { level: 2, name: '준비 중입니다' })).toBeTruthy();
  expect(panel.getByText('외부 예매처 공연 수집 기능이 이 환경에서 꺼져 있습니다. 수집이 켜지면 출처별 공연 목록이 이 자리에 표시됩니다.')).toBeTruthy();
  expect(panel.getByRole('link', { name: '티켓팅 연습하러 가기' }).getAttribute('href')).toBe('/');
  expect(screen.queryByRole('region', { name: carouselName })).toBeNull();
  expect(screen.queryByRole('list', { name: '외부 공연 목록' })).toBeNull();
  expect(api).not.toHaveBeenCalled();
});

describe('UIR-HOME-03', () => {
  it('shows external concerts when the flag is on', async () => {
    await show();

    const list = screen.getByRole('list', { name: '외부 공연 목록' });
    expect(within(list).getByText('전체 목록 공연')).toBeTruthy();
    expect(screen.getByRole('button', { name: '멜론티켓' })).toBeTruthy();
    expect(screen.getByText('1 / 1')).toBeTruthy();
    expect(api).toHaveBeenCalledWith({ source: undefined, page: 0, size: 20 });
    expect(screen.getByRole('region', { name: carouselName }).compareDocumentPosition(list)
      & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it('shows the coming-soon notice without calling the API when the flag is off', async () => {
    features.externalConcerts = false;
    await show();

    expect(screen.getByRole('heading', { name: '콘서트 모아보기' })).toBeTruthy();
    expect(screen.getByText(/외부 예매처 공연 수집 기능이 이 환경에서 꺼져 있습니다/)).toBeTruthy();
    expect(api).not.toHaveBeenCalled();
  });
});

describe('UIR-HOME-06', () => {
  it('requests concerts starting within five days for the carousel', async () => {
    await show();

    expect(api).toHaveBeenCalledWith({
      page: 0, size: 10, startFrom: '2026-12-31', startTo: '2027-01-05',
    });
    const banner = carousel();
    const poster = banner.getByRole('img', { name: '첫 공연' });
    expect(poster.getAttribute('src')).toBe(upcoming[0].posterUrl);
    expect(banner.getByRole('heading', { name: '첫 공연' })).toBeTruthy();
    expect(banner.getByText('테스트 홀')).toBeTruthy();
    expect(banner.getByText('2026.12.31').getAttribute('datetime')).toBe('2026-12-31');
    expect(banner.getByText('YES24에서 예매')).toBeTruthy();
    const link = banner.getByRole('link', { name: '예매처에서 보기' });
    expect(link.getAttribute('href')).toBe(upcoming[0].detailUrl);
    expect(link.getAttribute('target')).toBe('_blank');
    expect(link.getAttribute('rel')?.split(' ')).toContain('noopener');

    fireEvent.error(poster);
    expect(banner.getByText('포스터 없음')).toBeTruthy();
  });

  it('advances every five seconds and supports pause, previous, next and dots', async () => {
    const view = await show();
    const banner = carousel();
    const button = (name: string) => banner.getByRole('button', { name });
    const expectActive = (position: number, title: string) => {
      expect(banner.getByRole('heading', { name: title })).toBeTruthy();
      const dots = banner.getAllByRole('button', { name: /번째 추천$/ });
      expect(dots).toHaveLength(3);
      expect(dots.filter((dot) => dot.getAttribute('aria-current') === 'true')).toEqual([
        button(`${position}번째 추천`),
      ]);
    };

    act(() => vi.advanceTimersByTime(4999));
    expectActive(1, '첫 공연');
    act(() => vi.advanceTimersByTime(1));
    expectActive(2, '두 번째 공연');
    expect(banner.getByText('장소 미정')).toBeTruthy();
    expect(banner.getByText('포스터 없음')).toBeTruthy();
    expect(banner.getByText('멜론티켓에서 예매')).toBeTruthy();

    fireEvent.click(button('자동 넘김 일시정지'));
    act(() => vi.advanceTimersByTime(10000));
    expectActive(2, '두 번째 공연');

    fireEvent.click(button('이전 추천'));
    expectActive(1, '첫 공연');
    fireEvent.click(button('이전 추천'));
    expectActive(3, '세 번째 공연');
    fireEvent.click(button('다음 추천'));
    expectActive(1, '첫 공연');
    fireEvent.click(button('2번째 추천'));
    expectActive(2, '두 번째 공연');

    fireEvent.click(button('자동 넘김 재생'));
    act(() => vi.advanceTimersByTime(5000));
    expectActive(3, '세 번째 공연');
    act(() => vi.advanceTimersByTime(5000));
    expectActive(1, '첫 공연');

    view.unmount();
    expect(vi.getTimerCount()).toBe(0);
  });

  it('hides the carousel when no concert starts within five days', async () => {
    api.mockImplementation(async ({ size }) => page(size === 10 ? [] : [listConcert], size));
    await show();

    expect(screen.queryByRole('region', { name: carouselName })).toBeNull();
    expect(screen.getByText('전체 목록 공연')).toBeTruthy();
  });

  it('hides the carousel when its request fails', async () => {
    api.mockImplementation(async ({ size }) => {
      if (size === 10) throw new Error('offline');
      return page([listConcert], size);
    });
    await show();

    expect(screen.queryByRole('region', { name: carouselName })).toBeNull();
    expect(screen.getByText('전체 목록 공연')).toBeTruthy();
  });

  it('shows a single concert with a fallback poster and no unsupported external link', async () => {
    const single = { ...upcoming[0], posterUrl: '/poster.jpg', detailUrl: '/detail' };
    api.mockImplementation(async ({ size }) => page(size === 10 ? [single] : [listConcert], size));
    await show();

    const banner = carousel();
    expect(banner.getByText('포스터 없음')).toBeTruthy();
    expect(banner.queryByRole('link')).toBeNull();
    expect(banner.getByRole('button', { name: '1번째 추천' }).getAttribute('aria-current')).toBe('true');
    expect(vi.getTimerCount()).toBe(0);
  });

  it('discards a carousel response that arrives after unmounting', async () => {
    let finish!: (result: PageResponse<ExternalConcert>) => void;
    const pending = new Promise<PageResponse<ExternalConcert>>((resolve) => { finish = resolve; });
    api.mockImplementation(({ size }) => size === 10 ? pending : Promise.resolve(page([listConcert], size)));
    const view = await show();
    view.unmount();

    await act(async () => finish(page(upcoming, 10)));
    expect(vi.getTimerCount()).toBe(0);
  });
});
