import { expect, test, type Page } from '@playwright/test';

const catalogRoute = '**/api/external-concerts**';

async function setAuthenticatedUser(page: Page) {
  await page.addInitScript(() => {
    localStorage.setItem(
      'ticketvault-auth',
      JSON.stringify({
        state: {
          accessToken: 'e2e-access-token',
          refreshToken: 'e2e-refresh-token',
          user: { id: 1, email: 'e2e@example.com', name: 'E2E User', role: 'USER' },
          isAdmin: false,
        },
        version: 0,
      })
    );
  });
}

test.describe('UIR-HOME-02 guest access', () => {
  test('UIR-HOME-02 guest: /concerts 진입은 로그인으로 보낸다', async ({ page }) => {
    await page.goto('http://127.0.0.1:5173/concerts');
    await expect(page).toHaveURL('http://127.0.0.1:5173/login');
  });
});

test.describe('UIR-HOME-03 catalog flag off', () => {
  test('UIR-HOME-03 flag off: 로그인 사용자의 /concerts는 준비 중이며 API를 호출하지 않는다', async ({ page }) => {
    await setAuthenticatedUser(page);
    let requests = 0;
    await page.route(catalogRoute, async (route) => {
      requests += 1;
      await route.fulfill({ json: {
        success: true,
        data: { content: [], totalElements: 0, totalPages: 0, page: 0, size: 20 },
      } });
    });

    await page.goto('http://127.0.0.1:5173/concerts');
    await expect(page).toHaveURL('http://127.0.0.1:5173/concerts');
    await expect(page.getByRole('heading', { name: '콘서트 모아보기', exact: true })).toBeVisible();
    await expect(page.getByRole('heading', { name: '준비 중입니다', exact: true })).toBeVisible();
    // Let navigation and React effects settle before checking absence of requests.
    await page.waitForLoadState('networkidle');
    await expect(page.getByRole('list', { name: '외부 공연 목록' })).toHaveCount(0);
    expect(requests).toBe(0);
  });
});

test.describe('UIR-HOME-04 legacy catalog route', () => {
  test('UIR-HOME-04 flag on: 로그인 사용자의 /external-concerts 진입은 /concerts 목록과 캐러셀을 조회한다', async ({ page }) => {
    await setAuthenticatedUser(page);
    const queries: URLSearchParams[] = [];
    await page.route(catalogRoute, async (route) => {
      const query = new URL(route.request().url()).searchParams;
      queries.push(query);
      const content = query.has('startFrom') || query.has('startTo') ? [] : [{
        id: 1, source: 'YES24', externalId: 'e2e-1', title: 'E2E 외부 공연', venue: 'E2E 공연장',
        startDate: '2026-12-25', endDate: '2026-12-26', posterUrl: null,
        detailUrl: 'https://example.test/concert/1', lastSeenAt: '2026-11-25T12:00:00',
      }];
      await route.fulfill({ json: {
        success: true,
        data: {
          content, totalElements: content.length, totalPages: content.length,
          page: 0, size: Number(query.get('size')),
        },
      } });
    });

    await page.goto('http://127.0.0.1:5174/external-concerts');
    await expect(page).toHaveURL('http://127.0.0.1:5174/concerts');
    await expect(page.getByRole('heading', { name: '콘서트 모아보기', exact: true })).toBeVisible();
    const list = page.getByRole('list', { name: '외부 공연 목록' });
    await expect(list.getByText('E2E 외부 공연')).toBeVisible();
    await expect(list.getByText('E2E 공연장')).toBeVisible();
    await expect(list.getByRole('link', { name: '예매처에서 보기' })).toHaveAttribute('href', 'https://example.test/concert/1');

    expect(queries.some((query) =>
      query.get('page') === '0' && query.get('size') === '20' &&
      !query.has('source') && !query.has('startFrom') && !query.has('startTo')
    )).toBe(true);
    await expect.poll(() => queries.some((query) =>
      query.get('page') === '0' && query.get('size') === '10' &&
      Boolean(query.get('startFrom')) && Boolean(query.get('startTo'))
    )).toBe(true);
  });
});
