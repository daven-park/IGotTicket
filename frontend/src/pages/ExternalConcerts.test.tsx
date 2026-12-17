import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import ExternalConcerts from './ExternalConcerts';
import { getExternalConcerts } from '../api/externalConcert';
import type { ExternalConcert } from '../types/externalConcert';
import type { PageResponse } from '../types/common';

vi.mock('../api/externalConcert', () => ({ getExternalConcerts: vi.fn() }));

function concert(overrides: Partial<ExternalConcert> = {}): ExternalConcert {
  return {
    id: 1, source: 'YES24', externalId: '61224', title: '공연 A', venue: '테스트 홀',
    startDate: '2026-12-25', endDate: '2026-12-26',
    posterUrl: 'https://img.example.test/a.jpg', detailUrl: 'https://ticket.yes24.com/Perf/61224',
    lastSeenAt: '2026-11-24T12:00:30', ...overrides,
  };
}

function page(content: ExternalConcert[], overrides: Partial<PageResponse<ExternalConcert>> = {}) {
  return { content, totalElements: content.length, totalPages: content.length ? 1 : 0, page: 0, size: 20, ...overrides };
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason: unknown) => void;
  const promise = new Promise<T>((res, rej) => { resolve = res; reject = rej; });
  return { promise, resolve, reject };
}

function show() {
  return render(<MemoryRouter><ExternalConcerts /></MemoryRouter>);
}

function items() {
  return within(screen.getByRole('list', { name: '외부 공연 목록' })).getAllByRole('listitem');
}

beforeEach(() => vi.mocked(getExternalConcerts).mockResolvedValue(page([concert()])));
afterEach(() => { cleanup(); vi.resetAllMocks(); });

it('UIR-MK-16 renders catalog cards and retries the same source and page', async () => {
  const pending = deferred<PageResponse<ExternalConcert>>();
  const api = vi.mocked(getExternalConcerts);
  api.mockReturnValueOnce(pending.promise)
    .mockResolvedValueOnce(page([concert({ title: '출처 첫 공연' })], { totalPages: 2 }))
    .mockRejectedValueOnce(new Error('offline'))
    .mockResolvedValueOnce(page([concert({ title: '복구된 공연' })], { page: 1, totalPages: 2 }))
    .mockResolvedValueOnce(page([]))
    .mockResolvedValueOnce(page([]));

  show();
  expect(screen.getByRole('heading', { level: 1, name: '콘서트 모아보기' })).toBeTruthy();
  expect(screen.getByText('공연 시작일 순, 한 페이지 20건')).toBeTruthy();
  expect(screen.getByText('수집 중: 멜론티켓, YES24')).toBeTruthy();
  expect(screen.getByText('준비 중: NOL티켓, 인터파크')).toBeTruthy();
  expect(screen.getByRole('status').textContent).toContain('불러오는 중');
  expect(api).toHaveBeenCalledWith({ source: undefined, page: 0, size: 20 });

  await act(async () => {
    pending.resolve(page([
      concert(),
      concert({ id: 2, title: '공연 B', venue: null, posterUrl: null }),
      concert({ id: 3, title: '공연 C', posterUrl: 'https://', detailUrl: 'https://' }),
    ]));
  });
  const [first, second, third] = items().map((item) => within(item));
  expect(first.getByText('YES24')).toBeTruthy();
  expect(first.getByRole('img', { name: '공연 A' })).toBeTruthy();
  expect(first.getByText('테스트 홀')).toBeTruthy();
  expect(first.getByText('2026.12.25 ~ 2026.12.26')).toBeTruthy();
  expect(first.getByRole('link', { name: '예매처에서 보기' }).getAttribute('target')).toBe('_blank');
  expect(second.getByText('포스터 없음')).toBeTruthy();
  expect(second.getByText('장소 미정')).toBeTruthy();
  expect(third.getByText('포스터 없음')).toBeTruthy();
  expect(third.getByText('예매처 링크 없음')).toBeTruthy();

  const click = async (name: string) => {
    const button = screen.getByRole('button', { name });
    await act(async () => { fireEvent.click(button); });
  };
  await click('YES24');
  expect(screen.getByText('출처 첫 공연')).toBeTruthy();
  await click('다음');
  expect(screen.getByRole('alert').textContent).toBe('공연을 불러오지 못했습니다');
  await click('다시 시도');
  expect(screen.getByText('복구된 공연')).toBeTruthy();
  expect(api).toHaveBeenNthCalledWith(3, { source: 'YES24', page: 1, size: 20 });
  expect(api).toHaveBeenNthCalledWith(4, { source: 'YES24', page: 1, size: 20 });
  expect(screen.getByRole<HTMLButtonElement>('button', { name: '다음' }).disabled).toBe(true);

  await click('NOL티켓');
  const noCollector = '이 예매처는 아직 수집기가 없습니다. 다른 출처를 선택하세요.';
  expect(screen.getByText(noCollector)).toBeTruthy();
  expect(screen.getByText('수집된 공연이 없습니다')).toBeTruthy();
  await click('멜론티켓');
  expect(screen.getByText('수집된 공연이 없습니다')).toBeTruthy();
  expect(screen.queryByText(noCollector)).toBeNull();
});

it('does not show a page-derived last-seen label for loaded concerts', async () => {
  show();
  await screen.findByText('공연 A');

  expect(screen.queryByText('마지막 확인 (현재 페이지)')).toBeNull();
});

const lastSeenBySource = {
  MELON_TICKET: '2026-12-15T09:00:00',
  YES24: '2026-12-16T18:30:15',
  NOL_TICKET: null,
  INTERPARK: null,
};

it('UIR-MK-28 shows the last seen time per source when present and hides it when empty', async () => {
  const api = vi.mocked(getExternalConcerts);
  api.mockResolvedValueOnce({ ...page([concert()]), lastSeenBySource })
    .mockResolvedValueOnce({ ...page([concert({ title: 'YES24 결과' })]), lastSeenBySource })
    .mockResolvedValueOnce({ ...page([]), lastSeenBySource })
    .mockResolvedValueOnce({ ...page([concert({ title: '이전 응답 형식' })]), lastSeenBySource: null })
    .mockResolvedValueOnce(page([concert({ title: '필드 없는 응답' })]));

  show();
  const timestamps = async () => within(await screen.findByRole('list', { name: '마지막 확인' }))
    .getAllByRole('listitem').map((item) => item.textContent);
  expect(await timestamps()).toEqual(['멜론티켓 2026-12-15 09:00', 'YES24 2026-12-16 18:30']);

  fireEvent.click(screen.getByRole('button', { name: 'YES24' }));
  await screen.findByText('YES24 결과');
  expect(await timestamps()).toEqual(['YES24 2026-12-16 18:30']);

  fireEvent.click(screen.getByRole('button', { name: 'NOL티켓' }));
  await screen.findByText('수집된 공연이 없습니다');
  expect(screen.queryByText('마지막 확인')).toBeNull();

  fireEvent.click(screen.getByRole('button', { name: '전체' }));
  await screen.findByText('이전 응답 형식');
  expect(screen.queryByText('마지막 확인')).toBeNull();

  fireEvent.click(screen.getByRole('button', { name: 'YES24' }));
  await screen.findByText('필드 없는 응답');
  expect(screen.queryByText('마지막 확인')).toBeNull();
});

it('UIR-MK-28 keeps the last seen time on an empty filtered page', async () => {
  const api = vi.mocked(getExternalConcerts);
  api.mockResolvedValueOnce({ ...page([concert()]), lastSeenBySource })
    .mockResolvedValueOnce({ ...page([concert({ title: 'YES24 첫 페이지' })], { totalPages: 2 }), lastSeenBySource })
    .mockResolvedValueOnce({ ...page([], { page: 1 }), lastSeenBySource });

  show();
  await screen.findByText('공연 A');
  fireEvent.click(screen.getByRole('button', { name: 'YES24' }));
  await screen.findByText('YES24 첫 페이지');
  fireEvent.click(screen.getByRole('button', { name: '다음' }));

  await screen.findByText('수집된 공연이 없습니다');
  expect(api).toHaveBeenLastCalledWith({ source: 'YES24', page: 1, size: 20 });
  const list = screen.getByRole('list', { name: '마지막 확인' });
  expect(within(list).getAllByRole('listitem').map((item) => item.textContent))
    .toEqual(['YES24 2026-12-16 18:30']);
});

describe('AGG-15 외부 공연 카드', () => {
  it.each([null, '', 'javascript:alert(1)', 'data:image/png;base64,AA==', 'file:///poster.png', '//img.example.test/a.jpg', '/poster.jpg'])(
    '허용하지 않는 포스터 %s는 대체 표시한다', async (posterUrl) => {
      vi.mocked(getExternalConcerts).mockResolvedValue(page([concert({ posterUrl })]));
      show();
      await screen.findByText('공연 A');

      expect(within(items()[0]).queryByRole('img')).toBeNull();
      expect(within(items()[0]).getByText('포스터 없음')).toBeTruthy();
    });

  it.each(['http://img.example.test/a.jpg', 'https://img.example.test/a.jpg'])(
    'http(s) 포스터 %s를 표시한다', async (posterUrl) => {
      vi.mocked(getExternalConcerts).mockResolvedValue(page([concert({ posterUrl })]));
      show();
      await screen.findByText('공연 A');

      expect(screen.getByRole('img', { name: '공연 A' }).getAttribute('src')).toBe(posterUrl);
      expect(screen.queryByText('포스터 없음')).toBeNull();
    });

  it('이미지 로딩 실패는 포스터 없음으로 대체한다', async () => {
    show();
    await screen.findByText('공연 A');
    fireEvent.error(screen.getByRole('img', { name: '공연 A' }));

    expect(screen.queryByRole('img')).toBeNull();
    expect(screen.getByText('포스터 없음')).toBeTruthy();
    expect(screen.getByRole('link', { name: '예매처에서 보기' })).toBeTruthy();
  });

  it('출처·제목·장소·기간·포스터와 새 창 예매처 링크를 보인다', async () => {
    show();

    await screen.findByText('공연 A');
    const [card] = items();
    expect(within(card).getByText('YES24')).toBeTruthy();
    expect(within(card).getByText('테스트 홀')).toBeTruthy();
    expect(within(card).getByText('2026.12.25 ~ 2026.12.26')).toBeTruthy();
    expect(within(card).getByRole('img', { name: '공연 A' }).getAttribute('src')).toBe('https://img.example.test/a.jpg');
    const link = within(card).getByRole('link', { name: '예매처에서 보기' });
    expect(link.getAttribute('href')).toBe('https://ticket.yes24.com/Perf/61224');
    expect(link.getAttribute('target')).toBe('_blank');
    expect(link.getAttribute('rel')).toBe('noopener noreferrer');
    expect(screen.getByText('여러 예매처에 등록된 공연을 출처별로 모아 보여 줍니다. 예매는 각 예매처 페이지에서 합니다.')).toBeTruthy();
  });

  it('단일 날짜·장소 없음·포스터 없음을 표시하고 출처 이름을 바꿔 보인다', async () => {
    vi.mocked(getExternalConcerts).mockResolvedValue(page([
      concert({ id: 1, source: 'MELON_TICKET', title: '멜론 공연', venue: null, posterUrl: null,
        startDate: '2027-01-03', endDate: '2027-01-03', detailUrl: 'http://ticket.melon.com/x' }),
      concert({ id: 2, source: 'NOL_TICKET', title: 'NOL 공연' }),
      concert({ id: 3, source: 'INTERPARK', title: '인터파크 공연' }),
    ]));
    show();

    await screen.findByText('멜론 공연');
    const [melon, nol, interpark] = items();
    expect(within(melon).getByText('멜론티켓')).toBeTruthy();
    expect(within(melon).getByText('장소 미정')).toBeTruthy();
    expect(within(melon).getByText('2027.01.03')).toBeTruthy();
    expect(within(melon).getByText('포스터 없음')).toBeTruthy();
    expect(within(melon).queryByRole('img')).toBeNull();
    expect(within(melon).getByRole('link', { name: '예매처에서 보기' }).getAttribute('href')).toBe('http://ticket.melon.com/x');
    expect(within(nol).getByText('NOL티켓')).toBeTruthy();
    expect(within(interpark).getByText('인터파크')).toBeTruthy();
  });

  it.each(['javascript:alert(1)', 'data:text/html,x', '//ticket.yes24.com/Perf/1', ''])(
    'http(s)가 아닌 주소 %s에는 링크를 만들지 않는다', async (detailUrl) => {
      vi.mocked(getExternalConcerts).mockResolvedValue(page([concert({ detailUrl })]));
      show();

      await screen.findByText('공연 A');
      expect(within(items()[0]).queryByRole('link')).toBeNull();
      expect(within(items()[0]).getByText('예매처 링크 없음')).toBeTruthy();
    });
});

describe('AGG-16 출처 탭', () => {
  it.each([
    ['멜론티켓', 'MELON_TICKET'], ['YES24', 'YES24'],
    ['NOL티켓', 'NOL_TICKET'], ['인터파크', 'INTERPARK'],
  ])('%s 선택과 전체 복귀는 첫 페이지를 요청한다', async (label, source) => {
    vi.mocked(getExternalConcerts).mockImplementation(async ({ source: selected, page: requested }) =>
      page([concert({ title: `${selected ?? '전체'} 페이지 ${requested + 1}` })], { page: requested, totalPages: 3 }));
    show();
    await screen.findByText('전체 페이지 1');
    fireEvent.click(screen.getByRole('button', { name: '다음' }));
    await screen.findByText('전체 페이지 2');

    fireEvent.click(screen.getByRole('button', { name: label }));
    await screen.findByText(`${source} 페이지 1`);
    expect(getExternalConcerts).toHaveBeenLastCalledWith({ source, page: 0, size: 20 });
    expect(screen.getByRole('button', { name: label }).getAttribute('aria-pressed')).toBe('true');
    fireEvent.click(screen.getByRole('button', { name: '다음' }));
    await screen.findByText(`${source} 페이지 2`);

    fireEvent.click(screen.getByRole('button', { name: '전체' }));
    await screen.findByText('전체 페이지 1');
    expect(getExternalConcerts).toHaveBeenLastCalledWith({ source: undefined, page: 0, size: 20 });
    expect(screen.getByRole('button', { name: '전체' }).getAttribute('aria-pressed')).toBe('true');
    expect(screen.getByRole('button', { name: label }).getAttribute('aria-pressed')).toBe('false');
  });

  it('이전 요청이 늦게 실패해도 최신 결과를 유지한다', async () => {
    const first = deferred<PageResponse<ExternalConcert>>();
    vi.mocked(getExternalConcerts)
      .mockReturnValueOnce(first.promise)
      .mockResolvedValueOnce(page([concert({ title: '최신 결과' })], { totalPages: 3 }));
    show();
    fireEvent.click(screen.getByRole('button', { name: 'YES24' }));
    await screen.findByText('최신 결과');

    await act(async () => {
      first.reject(new Error('late offline'));
      await first.promise.catch(() => undefined);
    });
    expect(screen.getByText('최신 결과')).toBeTruthy();
    expect(screen.getByText('1 / 3')).toBeTruthy();
    expect(screen.queryByText('공연을 불러오지 못했습니다')).toBeNull();
    expect(screen.queryByRole('button', { name: '다시 시도' })).toBeNull();
  });

  it('처음에는 전체를 조회하고, 탭을 고르면 그 출처로 첫 페이지부터 다시 조회한다', async () => {
    vi.mocked(getExternalConcerts).mockResolvedValue(page([concert()], { totalPages: 3 }));
    show();
    await screen.findByText('공연 A');
    expect(getExternalConcerts).toHaveBeenLastCalledWith({ source: undefined, page: 0, size: 20 });
    expect(screen.getByRole('button', { name: '전체' }).getAttribute('aria-pressed')).toBe('true');

    fireEvent.click(screen.getByRole('button', { name: '다음' }));
    await waitFor(() => expect(getExternalConcerts).toHaveBeenLastCalledWith({ source: undefined, page: 1, size: 20 }));

    fireEvent.click(screen.getByRole('button', { name: '멜론티켓' }));
    await waitFor(() => expect(getExternalConcerts).toHaveBeenLastCalledWith({ source: 'MELON_TICKET', page: 0, size: 20 }));
    expect(screen.getByRole('button', { name: '멜론티켓' }).getAttribute('aria-pressed')).toBe('true');
    expect(screen.getByRole('button', { name: '전체' }).getAttribute('aria-pressed')).toBe('false');
    for (const name of ['YES24', 'NOL티켓', '인터파크']) {
      expect(screen.getByRole('button', { name })).toBeTruthy();
    }
  });

  it('먼저 보낸 요청이 늦게 도착해도 마지막으로 고른 출처의 결과만 보인다', async () => {
    const first = deferred<PageResponse<ExternalConcert>>();
    vi.mocked(getExternalConcerts)
      .mockReturnValueOnce(first.promise)
      .mockResolvedValueOnce(page([concert({ id: 9, title: 'YES24 결과' })], { totalPages: 3 }));
    show();

    fireEvent.click(screen.getByRole('button', { name: 'YES24' }));
    await screen.findByText('YES24 결과');
    await act(async () => {
      first.resolve(page([concert({ id: 8, title: '늦게 온 전체 결과' })], { totalPages: 7 }));
      await first.promise;
    });

    expect(screen.queryByText('늦게 온 전체 결과')).toBeNull();
    expect(screen.getByText('YES24 결과')).toBeTruthy();
    expect(screen.getByText('1 / 3')).toBeTruthy();
    expect(screen.queryByText('공연을 불러오지 못했습니다')).toBeNull();
  });
});

describe('AGG-17 페이지 이동', () => {
  it('다음 페이지 로딩과 실패에도 마지막 전체 페이지 수를 유지한다', async () => {
    const pending = deferred<PageResponse<ExternalConcert>>();
    vi.mocked(getExternalConcerts)
      .mockResolvedValueOnce(page([concert()], { totalPages: 3 }))
      .mockReturnValueOnce(pending.promise);
    show();
    await screen.findByText('공연 A');

    fireEvent.click(screen.getByRole('button', { name: '다음' }));
    expect(screen.getByText('불러오는 중')).toBeTruthy();
    expect(screen.getByText('2 / 3')).toBeTruthy();
    expect((screen.getByRole('button', { name: '이전' }) as HTMLButtonElement).disabled).toBe(true);
    expect((screen.getByRole('button', { name: '다음' }) as HTMLButtonElement).disabled).toBe(true);

    await act(async () => {
      pending.reject(new Error('offline'));
      await pending.promise.catch(() => undefined);
    });
    expect(screen.getByText('공연을 불러오지 못했습니다')).toBeTruthy();
    expect(screen.getByText('2 / 3')).toBeTruthy();
    expect((screen.getByRole('button', { name: '이전' }) as HTMLButtonElement).disabled).toBe(false);
    expect((screen.getByRole('button', { name: '다음' }) as HTMLButtonElement).disabled).toBe(false);
  });

  it('출처 변경 시 이전 출처의 전체 페이지 수를 초기화한다', async () => {
    const pending = deferred<PageResponse<ExternalConcert>>();
    vi.mocked(getExternalConcerts)
      .mockResolvedValueOnce(page([concert()], { totalPages: 3 }))
      .mockReturnValueOnce(pending.promise);
    show();
    await screen.findByText('공연 A');

    fireEvent.click(screen.getByRole('button', { name: 'YES24' }));
    expect(screen.getByText('1 / 1')).toBeTruthy();
    await act(async () => {
      pending.resolve(page([]));
      await pending.promise;
    });
    expect(screen.getByText('수집된 공연이 없습니다')).toBeTruthy();
    expect(screen.getByText('1 / 1')).toBeTruthy();
  });

  it('첫 페이지와 마지막 페이지에서 이동 버튼을 막고 현재/전체 페이지를 보인다', async () => {
    vi.mocked(getExternalConcerts).mockImplementation(async ({ page: requested }) =>
      page([concert({ id: requested + 1, title: `페이지 ${requested + 1}` })], { page: requested, totalPages: 3 }));
    show();

    await screen.findByText('페이지 1');
    const previous = screen.getByRole('button', { name: '이전' }) as HTMLButtonElement;
    const next = screen.getByRole('button', { name: '다음' }) as HTMLButtonElement;
    expect(screen.getByText('1 / 3')).toBeTruthy();
    expect(previous.disabled).toBe(true);
    expect(next.disabled).toBe(false);

    fireEvent.click(next);
    await screen.findByText('페이지 2');
    expect(screen.getByText('2 / 3')).toBeTruthy();
    expect(previous.disabled).toBe(false);

    fireEvent.click(next);
    await screen.findByText('페이지 3');
    expect(next.disabled).toBe(true);

    fireEvent.click(previous);
    await screen.findByText('페이지 2');
    expect(getExternalConcerts).toHaveBeenLastCalledWith({ source: undefined, page: 1, size: 20 });
  });
});

describe('AGG-18 조회 상태', () => {
  it('0이 아닌 페이지의 재시도는 출처와 페이지를 유지한다', async () => {
    const retry = deferred<PageResponse<ExternalConcert>>();
    vi.mocked(getExternalConcerts)
      .mockResolvedValueOnce(page([concert()]))
      .mockResolvedValueOnce(page([concert({ title: 'YES24 첫 페이지' })], { totalPages: 3 }))
      .mockRejectedValueOnce(new Error('offline'))
      .mockReturnValueOnce(retry.promise);
    show();
    await screen.findByText('공연 A');
    fireEvent.click(screen.getByRole('button', { name: 'YES24' }));
    await screen.findByText('YES24 첫 페이지');
    fireEvent.click(screen.getByRole('button', { name: '다음' }));
    await screen.findByText('공연을 불러오지 못했습니다');

    fireEvent.click(screen.getByRole('button', { name: '다시 시도' }));
    expect(getExternalConcerts).toHaveBeenNthCalledWith(3, { source: 'YES24', page: 1, size: 20 });
    expect(getExternalConcerts).toHaveBeenNthCalledWith(4, { source: 'YES24', page: 1, size: 20 });
    expect(screen.getByText('2 / 3')).toBeTruthy();
    await act(async () => {
      retry.resolve(page([concert({ title: '복구된 두 번째 페이지' })], { page: 1, totalPages: 3 }));
      await retry.promise;
    });
    expect(screen.getByText('복구된 두 번째 페이지')).toBeTruthy();
    expect(screen.getByText('2 / 3')).toBeTruthy();
    expect(screen.queryByText('공연을 불러오지 못했습니다')).toBeNull();
  });

  it('조회 중에는 불러오는 중을 보인다', async () => {
    const pending = deferred<PageResponse<ExternalConcert>>();
    vi.mocked(getExternalConcerts).mockReturnValue(pending.promise);
    show();

    expect(screen.getByText('불러오는 중')).toBeTruthy();
    pending.resolve(page([]));
    await screen.findByText('수집된 공연이 없습니다');
    expect(screen.queryByText('불러오는 중')).toBeNull();
    expect(screen.getByText('1 / 1')).toBeTruthy();
    expect((screen.getByRole('button', { name: '다음' }) as HTMLButtonElement).disabled).toBe(true);
  });

  it('실패하면 안내와 다시 시도를 보이고, 다시 시도는 같은 조건으로 조회한다', async () => {
    vi.mocked(getExternalConcerts)
      .mockResolvedValueOnce(page([concert()]))
      .mockRejectedValueOnce(new Error('offline'))
      .mockResolvedValueOnce(page([concert({ title: '복구된 공연' })]));
    show();
    await screen.findByText('공연 A');
    fireEvent.click(screen.getByRole('button', { name: 'YES24' }));

    await screen.findByText('공연을 불러오지 못했습니다');
    expect(screen.queryByRole('list', { name: '외부 공연 목록' })).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: '다시 시도' }));

    await screen.findByText('복구된 공연');
    expect(getExternalConcerts).toHaveBeenNthCalledWith(2, { source: 'YES24', page: 0, size: 20 });
    expect(getExternalConcerts).toHaveBeenNthCalledWith(3, { source: 'YES24', page: 0, size: 20 });
    expect(screen.queryByText('공연을 불러오지 못했습니다')).toBeNull();
  });
});

it('UIR-MK-28 hides the last seen list when all sources are null', async () => {
  vi.mocked(getExternalConcerts).mockResolvedValueOnce({
    ...page([concert({ title: '확인 전 공연' })]),
    lastSeenBySource: { MELON_TICKET: null, YES24: null, INTERPARK: null, NOL_TICKET: null },
  });
  show();
  await screen.findByText('확인 전 공연');
  expect(screen.queryByRole('list', { name: '마지막 확인' })).toBeNull();
  expect(screen.queryByText('마지막 확인')).toBeNull();
});
