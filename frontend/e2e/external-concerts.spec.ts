import { expect, test } from '@playwright/test';

test('AGG-19 flag off: 직접 진입은 준비 중이며 API를 호출하지 않는다', async ({ page }) => {
  let requests = 0;
  await page.route('**/api/external-concerts**', async (route) => {
    requests += 1;
    await route.fulfill({ json: {
      success: true,
      data: { content: [], totalElements: 0, totalPages: 0, page: 0, size: 20 },
    } });
  });

  await page.goto('http://127.0.0.1:5173/external-concerts');
  await expect(page.getByRole('heading', { name: '다른 예매처 공연 준비 중' })).toBeVisible();
  // Let navigation and React effects settle before checking absence of requests.
  await page.waitForLoadState('networkidle');
  await expect(page.getByRole('list', { name: '외부 공연 목록' })).toHaveCount(0);
  await expect(page.getByRole('link', { name: '다른 예매처', exact: true })).toHaveCount(0);
  expect(requests).toBe(0);
});

test('AGG-19 flag on: 직접 진입은 외부 공연 목록을 조회한다', async ({ page }) => {
  const queries: URLSearchParams[] = [];
  await page.route('**/api/external-concerts**', async (route) => {
    queries.push(new URL(route.request().url()).searchParams);
    await route.fulfill({ json: {
      success: true,
      data: {
        content: [{
          id: 1, source: 'YES24', externalId: 'e2e-1', title: 'E2E 외부 공연', venue: 'E2E 공연장',
          startDate: '2026-12-25', endDate: '2026-12-26', posterUrl: null,
          detailUrl: 'https://example.test/concert/1', lastSeenAt: '2026-11-25T12:00:00',
        }],
        totalElements: 1, totalPages: 1, page: 0, size: 20,
      },
    } });
  });

  await page.goto('http://127.0.0.1:5174/external-concerts');
  await expect(page.getByRole('heading', { name: '다른 예매처 공연', exact: true })).toBeVisible();
  const list = page.getByRole('list', { name: '외부 공연 목록' });
  await expect(list.getByText('E2E 외부 공연')).toBeVisible();
  await expect(list.getByText('E2E 공연장')).toBeVisible();
  await expect(list.getByRole('link', { name: '예매처에서 보기' })).toHaveAttribute('href', 'https://example.test/concert/1');
  await expect(page.getByRole('heading', { name: '다른 예매처 공연 준비 중' })).toHaveCount(0);
  expect(queries.length).toBeGreaterThan(0);
  for (const query of queries) {
    expect(query.has('source')).toBe(false);
    expect(query.get('page')).toBe('0');
    expect(query.get('size')).toBe('20');
  }
});
