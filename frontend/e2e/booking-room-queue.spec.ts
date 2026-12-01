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
  await page.context().route(`${API_BASE_URL}/api/concerts/1`, (route) =>
    fulfillJson(route, success(concert))
  );
  await page.context().route(`${API_BASE_URL}/api/concerts/1/seats`, (route) =>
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

test('UX-05 팝업 없는 날짜 선택', async ({ page }) => {
  let queueEnterRequests = 0;
  let popupCount = 0;
  page.on('popup', () => { popupCount += 1; });

  await setAuthenticatedUser(page);
  await stubConcertAndSeats(page);
  await page.context().route(`${API_BASE_URL}/api/concerts/1/availability`, (route) =>
    fulfillJson(route, success({ queueRequired: false }))
  );
  await page.context().route(`${API_BASE_URL}/api/queue/enter`, async (route) => {
    queueEnterRequests += 1;
    await fulfillJson(route, success({}));
  });

  await page.goto('/concerts/1');
  await page.getByRole('button', { name: '예매하기' }).click();

  await expect(page.getByRole('button', { name: '좌석 선택 →' })).toBeVisible();
  expect(queueEnterRequests).toBe(0);
  expect(popupCount).toBe(0);
  await expect(page).toHaveURL(/booking-room\/1/);
});

test('UX-04 로그인 과부하 429는 Retry-After 동안 재요청하지 않고 재시도를 안내한다', async ({ page }) => {
  let loginRequests = 0;

  await page.context().route(`${API_BASE_URL}/api/auth/login`, async (route) => {
    loginRequests += 1;
    await route.fulfill({
      status: 429,
      contentType: 'application/json',
      headers: { 'Retry-After': '5' },
      body: JSON.stringify({ success: false, message: '로그인 요청이 많습니다.' }),
    });
  });

  await page.goto('/login');
  await page.getByLabel('이메일').fill('overloaded@example.com');
  await page.getByLabel('비밀번호').fill('password123');
  await page.getByRole('button', { name: '로그인' }).click();

  await expect(page.getByText(/[1-5]초 후 다시 로그인할 수 있습니다\./)).toBeVisible();
  await expect(page.getByRole('button', { name: /초 후 다시 시도/ })).toBeDisabled();
  expect(loginRequests).toBe(1);
});

test('UX-08 READY 토큰으로 예매 / UX-07 추가 클릭 없는 대기열 입장', async ({ page }) => {
  let releaseReadyEvent: (() => void) | undefined;
  let statusStreamRequested = false;
  let bookingRequestReceived = false;
  let availabilityRequests = 0;
  let enterRequests = 0;
  let popupCount = 0;
  let releaseEntry!: () => void;
  const entryReleased = new Promise<void>((resolve) => { releaseEntry = resolve; });
  page.on('popup', () => { popupCount += 1; });

  await setAuthenticatedUser(page);
  await stubConcertAndSeats(page);
  await page.context().route(`${API_BASE_URL}/api/concerts/1/availability`, (route) => {
    availabilityRequests += 1;
    return fulfillJson(route, JSON.stringify({ success: false }), 429);
  });
  await page.context().route(`${API_BASE_URL}/api/queue/enter`, async (route) => {
    enterRequests += 1;
    await entryReleased;
    await fulfillJson(route, success({
      uuid: queueUuid,
      position: 1,
      totalWaiting: 1,
      estimatedWaitSeconds: 10,
      status: 'WAITING',
      reused: false,
      owner: true,
      ownerClientId: JSON.parse(route.request().postData() ?? '{}').clientId,
    }), 201);
  });
  await page.context().route(`${API_BASE_URL}/api/queue/status/${queueUuid}?token=e2e-access-token`, async (route) => {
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
  await page.context().route(`${API_BASE_URL}/api/queue/token/${queueUuid}`, (route) =>
    fulfillJson(route, success({
      token: 'e2e-queue-token',
      concertId: 1,
      expiresAt: '2026-12-31T19:05:00Z',
    }))
  );
  await page.context().route(`${API_BASE_URL}/api/bookings`, async (route) => {
    expect(route.request().headers()['x-queue-token']).toBe('e2e-queue-token');
    bookingRequestReceived = true;
    await fulfillJson(route, success({ id: 501 }));
  });

  await page.goto('/concerts/1');
  await page.getByRole('button', { name: '예매하기' }).click();
  await expect(page).toHaveURL(/queue\/1/);
  await expect(page.getByText('대기열 입장 중', { exact: true })).toBeVisible();
  await expect.poll(() => enterRequests).toBe(1);
  releaseEntry();
  await expect(page.getByText('현재 대기 순번')).toBeVisible();
  await expect.poll(() => statusStreamRequested).toBe(true);

  releaseReadyEvent?.();

  await expect(page).toHaveURL(/booking-room\/1/);
  await page.getByRole('button', { name: /1회차/ }).click();
  await page.getByRole('button', { name: '좌석 선택 →' }).click();
  await page.getByRole('button', { name: /A구역 VIP/ }).click();
  await page.getByTitle('1행 1번 — 100,000원').click();
  await page.getByRole('button', { name: '선택 완료 → 주문 확인' }).click();
  await page.getByRole('checkbox').check();
  await page.getByRole('button', { name: '결제 진행 →' }).click();
  await page.getByRole('button', { name: /계좌이체/ }).click();
  await page.getByRole('checkbox').check();
  await page.getByRole('button', { name: /100,000원 결제하기/ }).click();

  await expect(page.getByRole('heading', { name: /예매.*완료/ })).toBeVisible();
  expect(bookingRequestReceived).toBe(true);
  expect(availabilityRequests).toBe(1); expect(enterRequests).toBe(1); expect(popupCount).toBe(0);
});

test('UX-08 다중 탭 소유권', async ({ context }) => {
  let ownerClientId = '';
  let enterRequests = 0;
  let tokenRequests = 0;
  let streamRequests = 0;
  let releaseReadyEvent: (() => void) | undefined;
  const readyEvent = new Promise<void>((resolve) => {
    releaseReadyEvent = resolve;
  });

  await context.addInitScript(() => {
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

  await context.route(`${API_BASE_URL}/api/concerts/1`, (route) => fulfillJson(route, success(concert)));
  await context.route(`${API_BASE_URL}/api/concerts/1/seats`, (route) => fulfillJson(route, success([])));
  await context.route(`${API_BASE_URL}/api/concerts/1/availability`, (route) =>
    fulfillJson(route, JSON.stringify({ success: false }), 429)
  );
  await context.route(`${API_BASE_URL}/api/queue/enter`, async (route) => {
    enterRequests += 1;
    const requestClientId = JSON.parse(route.request().postData() ?? '{}').clientId;
    if (enterRequests === 1) ownerClientId = requestClientId;
    await fulfillJson(route, success({
      uuid: queueUuid,
      position: 1,
      totalWaiting: 1,
      estimatedWaitSeconds: 10,
      status: 'WAITING',
      reused: enterRequests > 1,
      owner: requestClientId === ownerClientId,
      ownerClientId,
    }), enterRequests === 1 ? 201 : 200);
  });
  await context.route(`**/api/queue/status/${queueUuid}*`, async (route) => {
    streamRequests += 1;
    await readyEvent;
    await route.fulfill({
      status: 200,
      contentType: 'text/event-stream',
      body: `data: ${JSON.stringify({
        uuid: queueUuid,
        position: null,
        totalWaiting: null,
        estimatedWaitSeconds: null,
        status: 'READY',
      })}\n\n`,
    });
  });
  await context.route(`${API_BASE_URL}/api/queue/status/${queueUuid}/snapshot`, (route) => fulfillJson(route, success({
    uuid: queueUuid, status: 'WAITING', position: 1, totalWaiting: 1, estimatedWaitSeconds: 10,
  })));
  await context.route(`${API_BASE_URL}/api/queue/token/${queueUuid}`, async (route) => {
    tokenRequests += 1;
    await fulfillJson(route, success({ token: 'owner-token', concertId: 1, expiresAt: '2026-12-31T19:05:00Z' }));
  });

  const ownerPage = await context.newPage();
  await ownerPage.goto('/concerts/1');
  await ownerPage.getByRole('button', { name: '예매하기' }).click();
  await expect(ownerPage.getByText('현재 대기 순번')).toBeVisible();

  const otherPage = await context.newPage();
  await otherPage.goto('/queue/1');
  await expect(otherPage.getByText('현재 대기 순번')).toBeVisible();
  await expect.poll(() => streamRequests).toBe(2);
  releaseReadyEvent?.();

  await expect.poll(() => tokenRequests).toBe(1);
  await expect(otherPage.getByText('다른 탭에서 대기 중')).toBeVisible();

  expect(enterRequests).toBe(1);
  expect(tokenRequests).toBe(1);
});

test('UX-06 상세에서 조회 대기와 재시도', async ({ page }) => {
  let availabilityRequests = 0;
  let popupCount = 0;
  let release!: () => void;
  const delayed = new Promise<void>((resolve) => { release = resolve; });
  page.on('popup', () => { popupCount += 1; });
  await setAuthenticatedUser(page); await stubConcertAndSeats(page);
  await page.context().route(`${API_BASE_URL}/api/concerts/1/availability`, async (route) => {
    availabilityRequests += 1;
    if (availabilityRequests === 1) { await delayed; await fulfillJson(route, success({ queueRequired: false })); }
    else await fulfillJson(route, success({ queueRequired: false }));
  });
  await page.goto('/concerts/1');
  await page.getByRole('button', { name: '예매하기' }).click();
  await expect(page.getByRole('button', { name: '입장 확인 중…' })).toBeDisabled();
  await expect(page).toHaveURL(/concerts\/1/);
  await expect(page.getByRole('alert')).toBeVisible({ timeout: 7000 });
  release();
  await expect(page).toHaveURL(/concerts\/1/);
  await page.getByRole('button', { name: '예매하기' }).click();
  await expect(page).toHaveURL(/booking-room\/1/);
  expect(availabilityRequests).toBe(2); expect(popupCount).toBe(0);
});
