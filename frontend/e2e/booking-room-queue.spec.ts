import { expect, test, type Page, type Route } from '@playwright/test';

const API_BASE_URL = 'http://localhost:8080';
const concert = {
  id: 1,
  title: 'E2E Queue Concert',
  artist: 'E2E Artist',
  venue: 'E2E Venue',
  concertDate: '2026-12-31T19:00:00',
  totalSeats: 1,
  availableSeats: 1,
  price: 100_000,
  status: 'AVAILABLE',
};
const queueUuid = '00000000-0000-0000-0000-000000000001';

function success(data: unknown) {
  return JSON.stringify({ success: true, data });
}

async function fulfillJson(route: Route, body: string, status = 200) {
  await route.fulfill({
    status,
    contentType: 'application/json',
    body,
  });
}

async function setAuthenticatedUser(page: Page) {
  await page.addInitScript(() => {
    localStorage.setItem(
      'ticketvault-auth',
      JSON.stringify({
        state: {
          accessToken: 'e2e-access-token',
          refreshToken: 'e2e-refresh-token',
          user: {
            id: 1,
            email: 'e2e@example.com',
            name: 'E2E User',
            role: 'USER',
          },
          isAdmin: false,
        },
        version: 0,
      })
    );
  });
}

async function stubConcertAndSeats(page: Page) {
  await page.route(`${API_BASE_URL}/api/concerts/1`, (route) =>
    fulfillJson(route, success(concert))
  );
  await page.route(`${API_BASE_URL}/api/concerts/1/seats`, (route) =>
    fulfillJson(route, success([
      {
        id: 101,
        concertId: 1,
        section: 'A',
        row: '1',
        number: 1,
        grade: 'VIP',
        price: 100_000,
        status: 'AVAILABLE',
      },
    ]))
  );
}

test('입장 여유가 있으면 대기열을 거치지 않고 좌석 선택 화면으로 이동한다', async ({ page }) => {
  let queueEnterRequests = 0;

  await setAuthenticatedUser(page);
  await stubConcertAndSeats(page);
  await page.route(`${API_BASE_URL}/api/concerts/1/availability`, (route) =>
    fulfillJson(route, success({ queueRequired: false }))
  );
  await page.route(`${API_BASE_URL}/api/queue/enter`, async (route) => {
    queueEnterRequests += 1;
    await fulfillJson(route, success({}));
  });

  await page.goto('/booking-room/1');

  await expect(page.getByText('구역 선택')).toBeVisible();
  expect(queueEnterRequests).toBe(0);
});

test('429 응답이면 대기열 입장 후 READY 토큰으로 예매 요청을 보낸다', async ({ page }) => {
  let releaseReadyEvent: (() => void) | undefined;
  let statusStreamRequested = false;
  let bookingRequestReceived = false;

  await setAuthenticatedUser(page);
  await stubConcertAndSeats(page);
  await page.route(`${API_BASE_URL}/api/concerts/1/availability`, (route) =>
    fulfillJson(route, JSON.stringify({ success: false }), 429)
  );
  await page.route(`${API_BASE_URL}/api/queue/enter`, (route) =>
    fulfillJson(route, success({
      uuid: queueUuid,
      position: 1,
      totalWaiting: 1,
      estimatedWaitSeconds: 10,
    }), 201)
  );
  await page.route(`${API_BASE_URL}/api/queue/status/${queueUuid}?token=e2e-access-token`, async (route) => {
    statusStreamRequested = true;
    await new Promise<void>((resolve) => {
      releaseReadyEvent = resolve;
    });
    await route.fulfill({
      status: 200,
      contentType: 'text/event-stream',
      body: `data: ${JSON.stringify({
        uuid: queueUuid,
        position: 0,
        totalWaiting: 0,
        estimatedWaitSeconds: 0,
        status: 'READY',
      })}\n\n`,
    });
  });
  await page.route(`${API_BASE_URL}/api/queue/token/${queueUuid}`, (route) =>
    fulfillJson(route, success({
      token: 'e2e-queue-token',
      concertId: 1,
      expiresAt: '2026-12-31T19:05:00Z',
    }))
  );
  await page.route(`${API_BASE_URL}/api/bookings`, async (route) => {
    expect(route.request().headers()['x-queue-token']).toBe('e2e-queue-token');
    bookingRequestReceived = true;
    await fulfillJson(route, success({ id: 501 }));
  });

  await page.goto('/booking-room/1');

  await expect(page.getByText('현재 대기 순번')).toBeVisible();
  await expect.poll(() => statusStreamRequested).toBe(true);

  releaseReadyEvent?.();

  await expect(page.getByText('구역 선택')).toBeVisible();
  await page.getByRole('button', { name: 'A구역 VIP' }).click();
  await page.getByTitle('1행 1번 — 100,000원').click();
  await page.getByRole('button', { name: '선택 완료' }).click();
  await page.getByRole('button', { name: '결제하기' }).click();

  await expect(page.getByRole('heading', { name: '예매 완료!' })).toBeVisible();
  expect(bookingRequestReceived).toBe(true);
});
