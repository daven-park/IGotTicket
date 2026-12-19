// 예매 read API만 mock하며 게임의 좌석 판정은 실시간 Seat.status와 독립이다.
// 요구사항: docs/CONTENT_SPEC.md PRAC-*, 화면 계약: docs/services/practice.md
import { expect, test, type Page } from '@playwright/test';
import type { Concert, Seat } from '../src/types/concert';

const SEED = 20261117;

function concert(id: number, overrides: Partial<Concert> = {}): Concert {
  return {
    id, title: `연습 공연 ${id}`, artist: '연습 아티스트', venue: 'KSPO DOME',
    concertDate: '2026-12-01T19:00:00', totalSeats: 3000, availableSeats: 0, price: 1000,
    status: 'AVAILABLE', ...overrides,
  };
}

const SAMPLE_SEATS: Seat[] = [
  { id: 51, concertId: 1, section: 'VIP석', row: 'A', number: 7, grade: 'VIP', price: 1000, status: 'SOLD' },
  { id: 52, concertId: 1, section: 'VIP석', row: 'A', number: 9, grade: 'VIP', price: 1000, status: 'SOLD' },
  { id: 53, concertId: 1, section: '발코니', row: 'B', number: 20, grade: 'S', price: 1000, status: 'RESERVED' },
];

const SOURCE_SEATS: Seat[] = [
  ...SAMPLE_SEATS,
  ...Array.from({ length: 2997 }, (_, i) => ({
    ...SAMPLE_SEATS[0], id: 100 + i, row: String(Math.floor(i / 25) + 1), number: i % 25 + 1,
  })),
];

async function mockConcerts(page: Page, concerts: Concert[], seats: Seat[] = SOURCE_SEATS): Promise<void> {
  await page.route(/\/api\/concerts\?/, (route) => route.fulfill({ json: {
    success: true, data: { content: concerts, totalElements: concerts.length, totalPages: 1, page: 0, size: 100 },
  } }));
  await page.route(/\/api\/concerts\/\d+\/seats$/, (route) => route.fulfill({ json: { success: true, data: seats } }));
}

test.beforeEach(async ({ page }) => {
  await mockConcerts(page, []);
  await page.route('**/api/practice/**', async (route) => {
    const url = new URL(route.request().url());
    const data = url.pathname.endsWith('/ranking') ? {
      mode: url.searchParams.get('mode'), siteId: url.searchParams.get('siteId'),
      venueId: url.searchParams.get('venueId'), period: 'ALL', generatedAt: '2026-11-24T00:00:00Z', items: [],
    } : url.pathname.endsWith('/records/me') ? {} : { id: 1, bestUpdated: true };
    await route.fulfill({ json: { success: true, data } });
  });
});

async function startGame(page: Page, venueName = 'KSPO DOME') {
  await page.goto(`/practice?seed=${SEED}`);
  await page.getByRole('button', { name: venueName, exact: true }).click();
  await page.getByRole('button', { name: '익명으로 시작', exact: true }).click();
}

async function passCaptcha(page: Page) {
  const code = await page.getByTestId('practice-captcha').getAttribute('data-code');
  expect(code).toMatch(/^[A-Z]{6}$/);
  // PRAC-02: 소문자로 입력해도 통과해야 한다
  await page.getByLabel('보안문자 입력').fill(code!.toLowerCase());
  await page.getByRole('button', { name: '입력 완료' }).click();
}

function openSeats(page: Page) {
  return page.getByRole('button', { name: /^예매 가능 좌석 / });
}

async function passPuzzle(page: Page) {
  const target = await page.getByTestId('practice-puzzle-gap').getAttribute('data-position');
  expect(target).not.toBeNull();
  await page.getByLabel('퍼즐 조각 위치').fill(target!);
  await page.getByRole('button', { name: '다음', exact: true }).click();
}

async function clearRound(page: Page, round: number) {
  await passCaptcha(page);
  await passPuzzle(page);
  await openSeats(page).first().click();
  await page.getByRole('button', { name: '예매하기' }).click();
  await expect(page.getByText(`라운드 ${round} 성공`)).toBeVisible();
}

test('PRAC-01 흐름 5개와 공연장 3곳 중에서 골라 1라운드를 시작한다', async ({ page }) => {
  await page.goto(`/practice?seed=${SEED}`);
  for (const name of ['기본 연습', 'NOL티켓', '인터파크 티켓', '멜론티켓', 'YES24 티켓']) {
    await expect(page.getByRole('button', { name, exact: true })).toBeVisible();
  }
  // 기본 흐름은 CAPTCHA → POSTER_PUZZLE → SEAT_SELECT다.
  await expect(page.getByRole('button', { name: '기본 연습', exact: true })).toHaveAttribute('aria-pressed', 'true');
  await expect(page.getByRole('button', { name: '연습 모드', exact: true })).toHaveAttribute('aria-pressed', 'true');
  await expect(page.getByRole('button', { name: '챌린지 모드', exact: true })).toBeVisible();
  await expect(page.getByRole('button', { name: '랭킹 등록하기', exact: true })).toBeVisible();
  for (const name of ['KSPO DOME', '고척스카이돔', '올림픽홀']) {
    await expect(page.getByRole('button', { name, exact: true })).toBeVisible();
  }
  await page.getByRole('button', { name: '올림픽홀', exact: true }).click();
  await expect(page.getByRole('button', { name: '올림픽홀', exact: true })).toHaveAttribute('aria-pressed', 'true');
  await page.getByRole('button', { name: '익명으로 시작', exact: true }).click();

  await expect(page.getByTestId('practice-round')).toContainText('라운드 1');
  await expect(page.getByTestId('practice-captcha')).toBeVisible();
  // 보안문자를 통과하기 전에는 좌석 맵이 없다
  await expect(openSeats(page)).toHaveCount(0);
});

test('PRAC-02 보안문자 오답이면 새 문자로 바뀌고 입력이 비워진다', async ({ page }) => {
  await startGame(page);
  const captcha = page.getByTestId('practice-captcha');
  const first = await captcha.getAttribute('data-code');

  await page.getByLabel('보안문자 입력').fill(first === 'AAAAAA' ? 'BBBBBB' : 'AAAAAA');
  await page.getByRole('button', { name: '입력 완료' }).click();

  await expect(page.getByText('보안문자가 일치하지 않습니다')).toBeVisible();
  await expect(page.getByLabel('보안문자 입력')).toHaveValue('');
  await expect(captcha).not.toHaveAttribute('data-code', first!);
  await expect(openSeats(page)).toHaveCount(0);

  await passCaptcha(page);
  await expect(page.getByLabel('퍼즐 조각 위치')).toBeVisible();
  await expect(openSeats(page)).toHaveCount(0);
  await passPuzzle(page);
  await expect(openSeats(page).first()).toBeVisible();
});

test('PRAC-04 / PRAC-10 예매 가능 좌석 1~4석만 버튼으로 노출된다', async ({ page }) => {
  await startGame(page);
  await passCaptcha(page);
  await passPuzzle(page);

  const count = await openSeats(page).count();
  expect(count).toBeGreaterThanOrEqual(1);
  expect(count).toBeLessThanOrEqual(4);
  await expect(page.getByTestId('practice-round')).toContainText('3,000석');
});

test('PRAC-05 좌석 없이 예매하기를 누르면 안내만 하고 라운드가 계속된다', async ({ page }) => {
  await startGame(page);
  await passCaptcha(page);
  await passPuzzle(page);

  await page.getByRole('button', { name: '예매하기' }).click();
  await expect(page.getByText('좌석을 선택해 주세요')).toBeVisible();
  await expect(page.getByText('게임 종료')).toHaveCount(0);

  await openSeats(page).first().click();
  await page.getByRole('button', { name: '예매하기' }).click();
  await expect(page.getByText('라운드 1 성공')).toBeVisible();
});

test('PRAC-06 다음 라운드는 좌석이 늘고 보안문자를 다시 요구한다', async ({ page }) => {
  await startGame(page);
  await clearRound(page, 1);
  await page.getByRole('button', { name: '다음 라운드' }).click();

  const round = page.getByTestId('practice-round');
  await expect(round).toContainText('라운드 2');
  await expect(round).toContainText('4,000석');
  await expect(page.getByTestId('practice-captcha')).toBeVisible();
  await expect(openSeats(page)).toHaveCount(0);
});

test('PRAC-07 제한 시간이 지나면 입력 없이 게임이 끝난다', async ({ page }) => {
  await page.clock.install();
  await startGame(page);

  // 1라운드 제한 20초. 보안문자 단계에서 시간이 지나도 끝나야 한다
  await page.clock.fastForward(20_001);
  await expect(page.getByText('게임 종료')).toBeVisible();
  await expect(page.getByLabel('보안문자 입력')).toHaveCount(0);
});

test('PRAC-08 클리어한 라운드를 공연장별 최고 기록으로 저장한다', async ({ page }) => {
  await page.clock.install();
  await startGame(page);
  await clearRound(page, 1);
  await page.getByRole('button', { name: '다음 라운드' }).click();
  await page.clock.fastForward(18_001);

  await expect(page.getByText('게임 종료')).toBeVisible();
  await expect(page.getByText('최고 기록')).toBeVisible();
  const best = await page.evaluate(() =>
    JSON.parse(localStorage.getItem('ticketvault-practice-best') ?? 'null')
  );
  expect(best['basic:kspo-dome'].round).toBe(1);
  expect(best['basic:kspo-dome'].totalMs).toBeGreaterThanOrEqual(0);
});

test('PRAC-08 저장소 쓰기가 실패해도 게임은 동작한다', async ({ page }) => {
  // 연습 기록 키만 막는다. 다른 키(테마 등)는 이 테스트의 대상이 아니다
  await page.addInitScript(() => {
    const original = Storage.prototype.setItem;
    Storage.prototype.setItem = function (key: string, value: string) {
      if (key === 'ticketvault-practice-best') throw new DOMException('blocked', 'SecurityError');
      return original.call(this, key, value);
    };
  });
  await startGame(page);
  await clearRound(page, 1);
});

test('PRAC-02 seed가 없는 일반 플레이는 data-code를 노출하지 않는다', async ({ page }) => {
  await page.goto('/practice');
  await page.getByRole('button', { name: '익명으로 시작', exact: true }).click();
  await expect(page.getByTestId('practice-captcha')).toBeVisible();
  await expect(page.getByTestId('practice-captcha')).not.toHaveAttribute('data-code');
});

test('PRAC-18 퍼즐 오답은 좌석으로 넘어가지 않고 맞추면 통과한다', async ({ page }) => {
  await startGame(page);
  await passCaptcha(page);
  await page.getByRole('button', { name: '다음', exact: true }).click();
  await expect(page.getByText('퍼즐 조각을 빈 칸에 맞춰 주세요')).toBeVisible();
  await expect(openSeats(page)).toHaveCount(0);
  await passPuzzle(page);
  await expect(openSeats(page).first()).toBeVisible();
});

test('PRAC-07 / PRAC-18 퍼즐에서도 제한 시간이 계속 흐른다', async ({ page }) => {
  await page.clock.install();
  await startGame(page);
  await passCaptcha(page);
  await page.clock.fastForward(20_001);
  await expect(page.getByRole('dialog', { name: '게임 종료' })).toBeVisible();
  await expect(page.getByLabel('퍼즐 조각 위치')).toHaveCount(0);
});

test('PRAC-07 좌석 선택 중에도 시간 초과하면 게임이 끝난다', async ({ page }) => {
  await page.clock.install();
  await startGame(page);
  await passCaptcha(page);
  await passPuzzle(page);
  await openSeats(page).first().click();
  await page.clock.fastForward(20_001);
  await expect(page.getByRole('dialog', { name: '게임 종료' })).toBeVisible();
  await expect(page.getByRole('button', { name: '예매하기', exact: true })).toHaveCount(0);
});

test('PRAC-11 클리어에서는 시간이 멈추고 종료 모달에서 재시작하거나 공연장을 바꾼다', async ({ page }) => {
  await page.clock.install();
  await startGame(page, '올림픽홀');
  await clearRound(page, 1);
  await expect(page.getByText('소요 시간', { exact: true })).toBeVisible();
  for (const stage of ['보안문자', '포스터 퍼즐', '좌석 선택']) {
    await expect(page.getByRole('row', { name: new RegExp(stage) })).toBeVisible();
  }
  await page.clock.fastForward(30_000);
  await expect(page.getByText('라운드 1 성공')).toBeVisible();
  await page.getByRole('button', { name: '다음 라운드', exact: true }).click();
  await page.clock.fastForward(18_001);
  const dialog = page.getByRole('dialog', { name: '게임 종료' });
  await expect(dialog).toContainText('도달 라운드 1');
  await dialog.getByRole('button', { name: '다시 하기', exact: true }).click();
  await expect(page.getByTestId('practice-round')).toContainText('라운드 1');
  await expect(page.getByTestId('practice-venue')).toHaveText('올림픽홀');
  await page.clock.fastForward(20_001);
  await dialog.getByRole('button', { name: '공연장 바꾸기', exact: true }).click();
  await expect(page.getByRole('button', { name: '익명으로 시작', exact: true })).toBeVisible();
});

test('PRAC-08 손상된 저장 기록을 무시하고 새 기록을 즉시 저장한다', async ({ page }) => {
  await page.addInitScript(() => {
    localStorage.setItem('ticketvault-practice-best', '{broken');
  });
  await startGame(page);
  await clearRound(page, 1);
  const records = await page.evaluate(() => JSON.parse(localStorage.getItem('ticketvault-practice-best') ?? '{}'));
  expect(records['basic:kspo-dome'].round).toBe(1);
});

test('PRAC-18 read 포스터는 진행중인 공연에서만 매 라운드 고른다', async ({ page }) => {
  const posterUrl = 'https://posters.example.test/active.svg';
  await page.route('https://posters.example.test/**', (route) => route.fulfill({
    contentType: 'image/svg+xml', body: '<svg xmlns="http://www.w3.org/2000/svg" width="360" height="230"><rect width="360" height="230" fill="red"/></svg>',
  }));
  await mockConcerts(page, [
    concert(1, { status: 'ENDED', imageUrl: 'https://posters.example.test/ended.svg' }),
    concert(2, { status: 'SOLD_OUT', imageUrl: posterUrl, venue: '다른 공연장' }),
    concert(3, { imageUrl: '' }),
  ]);
  await startGame(page);
  await passCaptcha(page);
  await expect(page.getByRole('img', { name: '연습 공연 2 공연 포스터', exact: true })).toHaveAttribute('src', posterUrl);
  await passPuzzle(page);
  await openSeats(page).first().click();
  await page.getByRole('button', { name: '예매하기', exact: true }).click();
  await page.getByRole('button', { name: '다음 라운드', exact: true }).click();
  await passCaptcha(page);
  await expect(page.getByRole('img', { name: '연습 공연 2 공연 포스터', exact: true })).toHaveAttribute('src', posterUrl);
});

test('PRAC-03 read 실제 section/row/number/grade를 재현하고 SOLD 좌석도 게임에서 연다', async ({ page }) => {
  const requests: string[] = [];
  page.on('request', (request) => {
    if (new URL(request.url()).pathname.startsWith('/api/')) requests.push(`${request.method()} ${new URL(request.url()).pathname}`);
  });
  await mockConcerts(page, [concert(1), concert(2, { status: 'ENDED', concertDate: '2026-12-31T19:00:00' })]);
  await startGame(page);
  await passCaptcha(page);
  await passPuzzle(page);
  await expect(page.getByTestId('practice-round')).toContainText('3,000석');
  await expect(page.getByRole('heading', { name: 'VIP석', exact: true })).toBeVisible();
  await expect(page.getByRole('heading', { name: '발코니', exact: true })).toBeVisible();
  const seats = page.getByTestId('practice-source-seat');
  await expect(seats).toHaveCount(3000);
  for (const seat of SAMPLE_SEATS) {
    const element = page.locator(`[data-testid="practice-source-seat"][data-seat-id="${seat.id}"]`);
    await expect(element).toHaveAttribute('data-section', seat.section);
    await expect(element).toHaveAttribute('data-row', seat.row);
    await expect(element).toHaveAttribute('data-number', String(seat.number));
    await expect(element).toHaveAttribute('data-grade', seat.grade);
  }
  expect(await openSeats(page).count()).toBeGreaterThanOrEqual(1);
  await openSeats(page).first().click();
  await page.getByRole('button', { name: '예매하기', exact: true }).click();
  await expect(page.getByText('라운드 1 성공')).toBeVisible();
  expect(requests).toContain('GET /api/concerts/1/seats');
  expect(requests).not.toContain('GET /api/concerts/2/seats');
  expect(requests.every((request) => /^GET \/api\/(?:time|concerts(?:\/\d+\/seats)?|practice\/ranking)$/.test(request))).toBe(true);
});

test('PRAC-03 read 진행중 매핑이 없으면 같은 공연장의 최근 종료 공연을 선택한다', async ({ page }) => {
  const seatRequests: string[] = [];
  page.on('request', (request) => {
    if (request.url().endsWith('/seats')) seatRequests.push(new URL(request.url()).pathname);
  });
  await mockConcerts(page, [
    concert(1, { status: 'ENDED', concertDate: '2026-01-01T19:00:00' }),
    concert(2, { status: 'ENDED', concertDate: '2026-10-01T19:00:00' }),
    concert(3, { venue: '다른 공연장' }),
  ]);
  await startGame(page);
  await passCaptcha(page);
  await expect(page.getByRole('img', { name: 'ARCADE LIVE 연습 포스터와 빈 칸' })).toBeVisible();
  await passPuzzle(page);
  await expect(page.getByTestId('practice-source-seat')).toHaveCount(3000);
  expect(seatRequests).toContain('/api/concerts/2/seats');
  expect(seatRequests).not.toContain('/api/concerts/1/seats');
  expect(seatRequests).not.toContain('/api/concerts/3/seats');
});

test('PRAC-03 read 콘서트 목록 다음 페이지도 매핑 대상으로 읽는다', async ({ page }) => {
  await page.route(/\/api\/concerts\?/, (route) => {
    const pageNumber = Number(new URL(route.request().url()).searchParams.get('page'));
    return route.fulfill({ json: { success: true, data: {
      content: pageNumber === 0 ? [concert(1, { venue: '다른 공연장' })] : [concert(2)],
      totalElements: 2, totalPages: 2, page: pageNumber, size: 1,
    } } });
  });
  await startGame(page);
  await passCaptcha(page);
  await passPuzzle(page);
  await expect(page.getByTestId('practice-source-seat')).toHaveCount(3000);
});

test('PRAC-03 read 좌석 API 오류는 기본 좌석 구조로 대체한다', async ({ page }) => {
  await mockConcerts(page, [concert(1)]);
  await page.route(/\/api\/concerts\/1\/seats$/, (route) => route.fulfill({ status: 503, json: { success: false } }));
  await startGame(page);
  await expect(page.getByRole('status')).toContainText('기본 좌석 구조');
  await clearRound(page, 1);
});

test('PRAC-18 read 목록 API 오류는 placeholder와 기본 좌석으로 연습을 계속한다', async ({ page }) => {
  await page.route(/\/api\/concerts\?/, (route) => route.fulfill({ status: 503, json: { success: false } }));
  await startGame(page);
  await expect(page.getByRole('status')).toContainText('기본 콘텐츠');
  await passCaptcha(page);
  await expect(page.getByRole('img', { name: 'ARCADE LIVE 연습 포스터와 빈 칸' })).toBeVisible();
  await passPuzzle(page);
  await expect(page.getByTestId('practice-round')).toContainText('3,000석');
});

async function startSiteGame(page: Page, siteName: string): Promise<void> {
  await page.goto(`/practice?seed=${SEED}`);
  await page.getByRole('button', { name: siteName, exact: true }).click();
  await expect(page.getByRole('button', { name: siteName, exact: true })).toHaveAttribute('aria-pressed', 'true');
  await page.getByRole('button', { name: '익명으로 시작', exact: true }).click();
}

async function passDate(page: Page): Promise<void> {
  const target = await page.getByTestId('practice-date-target').textContent();
  expect(target).toMatch(/^\d+회차$/);
  await page.getByRole('button', { name: target!, exact: true }).click();
  await page.getByRole('button', { name: '다음', exact: true }).click();
}

async function passSection(page: Page): Promise<string> {
  const available = page.getByRole('button', { name: /잔여 [1-4]석/ }).first();
  const name = await available.textContent();
  await available.click();
  await expect(available).toHaveAttribute('aria-pressed', 'true');
  await page.getByRole('button', { name: '다음', exact: true }).click();
  return name!.replace(/ 잔여 \d+석$/, '');
}

for (const site of [
  { id: 'nol', name: 'NOL티켓', hasSection: true },
  { id: 'interpark', name: '인터파크 티켓', hasSection: true },
  { id: 'melon', name: '멜론티켓', hasSection: false },
  { id: 'yes24', name: 'YES24 티켓', hasSection: true },
]) {
  test(`PRAC-12 ${site.id} 흐름 전 단계를 통과하고 해당 흐름 키에 기록한다`, async ({ page }) => {
    await mockConcerts(page, [concert(1)]);
    await startSiteGame(page, site.name);
    await expect(page.getByRole('heading', { name: '회차 선택', exact: true })).toBeVisible();
    await passDate(page);
    await passCaptcha(page);
    await passPuzzle(page);
    if (site.hasSection) {
      const section = await passSection(page);
      await expect(page.getByRole('heading', { name: section, exact: true })).toBeVisible();
      const sections = await page.getByTestId('practice-source-seat').evaluateAll((elements) => elements.map((element) => element.getAttribute('data-section')));
      expect(new Set(sections)).toEqual(new Set([section]));
    } else {
      await expect(page.getByRole('heading', { name: '구역 선택', exact: true })).toHaveCount(0);
      await expect(page.getByTestId('practice-source-seat')).toHaveCount(3000);
    }
    await openSeats(page).first().click();
    await page.getByRole('button', { name: '예매하기', exact: true }).click();
    await expect(page.getByText('라운드 1 성공')).toBeVisible();
    const records = await page.evaluate(() => JSON.parse(localStorage.getItem('ticketvault-practice-best') ?? '{}'));
    expect(records[`${site.id}:kspo-dome`].round).toBe(1);
    expect(records['basic:kspo-dome']).toBeUndefined();
    await page.getByRole('button', { name: '다음 라운드', exact: true }).click();
    await expect(page.getByRole('heading', { name: '회차 선택', exact: true })).toBeVisible();
    await expect(page.getByTestId('practice-round')).toContainText('라운드 2');
  });
}

test('PRAC-13 잘못된 회차는 안내하고 머물며 같은 seed는 같은 안내 회차다', async ({ page }) => {
  await startSiteGame(page, 'NOL티켓');
  const target = await page.getByTestId('practice-date-target').textContent();
  const wrong = target === '1회차' ? '2회차' : '1회차';
  await page.getByRole('button', { name: wrong, exact: true }).click();
  await page.getByRole('button', { name: '다음', exact: true }).click();
  await expect(page.getByText('회차를 다시 확인해 주세요')).toBeVisible();
  await expect(page.getByTestId('practice-captcha')).toHaveCount(0);
  await page.reload();
  await page.getByRole('button', { name: 'NOL티켓', exact: true }).click();
  await page.getByRole('button', { name: '익명으로 시작', exact: true }).click();
  await expect(page.getByTestId('practice-date-target')).toHaveText(target!);
  await passDate(page);
  await expect(page.getByTestId('practice-captcha')).toBeVisible();
});

test('PRAC-14 잔여 0인 실제 구역은 비활성이고 선택한 구역의 좌석만 표시한다', async ({ page }) => {
  const seats = Array.from({ length: 3000 }, (_, index): Seat => ({
    ...SOURCE_SEATS[0], id: index + 1, section: `구역${Math.floor(index / 500) + 1}`, row: String(Math.floor((index % 500) / 25) + 1), number: index % 25 + 1,
  }));
  await mockConcerts(page, [concert(1)], seats);
  await startSiteGame(page, 'YES24 티켓');
  await passDate(page);
  await passCaptcha(page);
  await passPuzzle(page);
  const empty = page.getByRole('button', { name: /잔여 0석/ });
  expect(await empty.count()).toBeGreaterThanOrEqual(2);
  for (const button of await empty.all()) await expect(button).toBeDisabled();
  await page.getByRole('button', { name: '다음', exact: true }).click();
  await expect(page.getByText('구역을 선택해 주세요')).toBeVisible();
  const section = await passSection(page);
  const selected = page.getByTestId('practice-source-seat');
  await expect(selected).toHaveCount(500);
  expect(await selected.evaluateAll((nodes) => [...new Set(nodes.map((node) => node.getAttribute('data-section')))])).toEqual([section]);
  await openSeats(page).first().click();
  await page.getByRole('button', { name: '예매하기', exact: true }).click();
  await expect(page.getByText('라운드 1 성공')).toBeVisible();
});

test('PRAC-14 기본 구역 대체에서도 고른 구역만 렌더한다', async ({ page }) => {
  await startSiteGame(page, '인터파크 티켓');
  await passDate(page);
  await passCaptcha(page);
  await passPuzzle(page);
  const section = await passSection(page);
  await expect(page.getByRole('heading', { name: section, exact: true })).toBeVisible();
  await expect(page.locator('.practice-seat-map section')).toHaveCount(1);
  await openSeats(page).first().click();
  await page.getByRole('button', { name: '예매하기', exact: true }).click();
  await expect(page.getByText('라운드 1 성공')).toBeVisible();
});

for (const stage of ['회차', '구역']) {
  test(`PRAC-13 / PRAC-14 ${stage} 선택 중에도 시간 제한이 유지된다`, async ({ page }) => {
    await page.clock.install();
    await startSiteGame(page, 'NOL티켓');
    if (stage === '구역') {
      await passDate(page);
      await passCaptcha(page);
      await passPuzzle(page);
    }
    await page.clock.fastForward(20_001);
    await expect(page.getByRole('dialog', { name: '게임 종료' })).toBeVisible();
  });
}

test('PRAC-17 챌린지는 공연장 선택을 숨기고 전환 순서를 안내한다', async ({ page }) => {
  await page.goto(`/practice?seed=${SEED}`);
  await page.getByRole('button', { name: '챌린지 모드', exact: true }).click();
  await expect(page.getByRole('button', { name: '챌린지 모드', exact: true })).toHaveAttribute('aria-pressed', 'true');
  await expect(page.getByRole('button', { name: 'KSPO DOME', exact: true })).toHaveCount(0);
  await expect(page.getByTestId('practice-challenge-order')).toHaveText('올림픽홀 → KSPO DOME → 고척스카이돔');
  await page.getByRole('button', { name: '연습 모드', exact: true }).click();
  await expect(page.getByRole('button', { name: 'KSPO DOME', exact: true })).toBeVisible();
});

test('PRAC-17 챌린지 라운드 전환·용량·제한시간·기록 키를 유지하고 같은 모드로 재시작한다', async ({ page }) => {
  test.setTimeout(60_000);
  await page.clock.install();
  await page.goto(`/practice?seed=${SEED}`);
  await page.getByRole('button', { name: '챌린지 모드', exact: true }).click();
  await page.getByRole('button', { name: '익명으로 시작', exact: true }).click();
  const table = [
    ['올림픽홀', '3,000석'], ['올림픽홀', '3,000석'], ['KSPO DOME', '15,000석'],
    ['KSPO DOME', '15,000석'], ['고척스카이돔', '17,000석'], ['고척스카이돔', '17,000석'],
  ];
  for (const [index, [venue, seats]] of table.entries()) {
    await expect(page.getByTestId('practice-venue')).toHaveText(venue);
    await expect(page.getByTestId('practice-round')).toContainText(seats);
    await passCaptcha(page);
    await passPuzzle(page);
    expect(await page.locator('.practice-seat').count()).toBeLessThanOrEqual(6010);
    await openSeats(page).first().click();
    await page.getByRole('button', { name: '예매하기', exact: true }).click();
    await expect(page.getByText(`라운드 ${index + 1} 성공`)).toBeVisible();
    await page.getByRole('button', { name: '다음 라운드', exact: true }).click();
  }
  await expect(page.getByTestId('practice-venue')).toHaveText('고척스카이돔');
  await expect(page.getByTestId('practice-round')).toContainText('라운드 7');
  const records = await page.evaluate(() => JSON.parse(localStorage.getItem('ticketvault-practice-best') ?? '{}'));
  expect(records['challenge:basic'].round).toBe(6);
  expect(Object.keys(records)).toEqual(['challenge:basic']);
  await page.clock.fastForward(8_001);
  const dialog = page.getByRole('dialog', { name: '게임 종료' });
  await expect(dialog).toBeVisible();
  await dialog.getByRole('button', { name: '다시 하기', exact: true }).click();
  await expect(page.getByTestId('practice-round')).toContainText('라운드 1');
  await expect(page.getByTestId('practice-venue')).toHaveText('올림픽홀');
});

test('PRAC-17 챌린지 NOL 흐름은 전환한 공연장의 실제 좌석 구조를 사용한다', async ({ page }) => {
  const seatsByConcert: Record<number, Seat[]> = {
    1: SOURCE_SEATS.map((seat) => ({ ...seat, section: '올림픽 실제 구역' })),
    2: SOURCE_SEATS.map((seat) => ({ ...seat, section: 'KSPO 실제 구역' })),
    3: SOURCE_SEATS.map((seat) => ({ ...seat, section: '고척 실제 구역' })),
  };
  await mockConcerts(page, [concert(1, { venue: '올림픽홀' }), concert(2), concert(3, { venue: '고척스카이돔' })]);
  await page.route(/\/api\/concerts\/\d+\/seats$/, (route) => {
    const id = Number(new URL(route.request().url()).pathname.split('/')[3]);
    return route.fulfill({ json: { success: true, data: seatsByConcert[id] } });
  });
  await page.goto(`/practice?seed=${SEED}`);
  await page.getByRole('button', { name: '챌린지 모드', exact: true }).click();
  await page.getByRole('button', { name: 'NOL티켓', exact: true }).click();
  await page.getByRole('button', { name: '익명으로 시작', exact: true }).click();
  for (let round = 1; round <= 3; round++) {
    await passDate(page);
    await passCaptcha(page);
    await passPuzzle(page);
    const section = await passSection(page);
    expect(section).toBe(round <= 2 ? '올림픽 실제 구역' : 'KSPO 실제 구역');
    await expect(page.getByTestId('practice-source-seat')).toHaveCount(3000);
    await openSeats(page).first().click();
    await page.getByRole('button', { name: '예매하기', exact: true }).click();
    await expect(page.getByText(`라운드 ${round} 성공`)).toBeVisible();
    if (round < 3) await page.getByRole('button', { name: '다음 라운드', exact: true }).click();
  }
  const records = await page.evaluate(() => JSON.parse(localStorage.getItem('ticketvault-practice-best') ?? '{}'));
  expect(records['challenge:nol'].round).toBe(3);
});

async function practiceLoginFixture(page: Page): Promise<void> {
  await page.route('**/api/auth/login', (route) => route.fulfill({ json: { success: true, data: {
    accessToken: 'practice-test-access', refreshToken: 'practice-test-refresh',
    user: { id: 42, email: 'practice@example.test', name: '연습 플레이어', role: 'USER', createdAt: '2026-01-01T00:00:00' },
  } } }));
}

async function authenticatedPractice(page: Page): Promise<void> {
  await page.addInitScript(() => {
    localStorage.setItem('ticketvault-auth', JSON.stringify({ state: {
      accessToken: 'practice-test-access', refreshToken: 'practice-test-refresh', isAdmin: false,
      user: { id: 42, email: 'practice@example.test', name: '연습 플레이어', role: 'USER', createdAt: '2026-01-01T00:00:00' },
    }, version: 0 }));
    localStorage.setItem('ticketvault-practice-best', JSON.stringify({
      'basic:kspo-dome': { round: 3, totalMs: 12345 }, 'challenge:basic': { round: 2, totalMs: 10001 },
    }));
  });
}

async function completePracticeLogin(page: Page): Promise<void> {
  await expect(page).toHaveURL(/\/login$/);
  await page.getByLabel('이메일').fill('practice@example.test');
  await page.getByLabel('비밀번호').fill(crypto.randomUUID());
  await page.getByRole('button', { name: '로그인', exact: true }).click();
  await expect(page).toHaveURL(/\/practice/);
}

test('B-5 PRAC-15 공개 랭킹 표를 그리고 챌린지는 공연장 없이 조회한다', async ({ page }) => {
  const queries: URL[] = [];
  await page.route('**/api/practice/ranking?**', (route) => {
    const url = new URL(route.request().url());
    queries.push(url);
    return route.fulfill({ json: { success: true, data: {
      mode: url.searchParams.get('mode'), siteId: url.searchParams.get('siteId'), venueId: url.searchParams.get('venueId'),
      period: 'ALL', generatedAt: '2026-11-24T00:00:00Z',
      items: [{ rank: 1, nickname: '포도알 고수', reachedRound: 9, totalMs: 12000 }],
    } } });
  });
  await page.goto(`/practice?seed=${SEED}`);
  const ranking = page.getByRole('table', { name: '랭킹', exact: true });
  await expect(ranking.getByText('포도알 고수', { exact: true })).toBeVisible();
  expect(queries.at(-1)?.searchParams.get('venueId')).toBe('kspo-dome');
  await page.getByRole('button', { name: '챌린지 모드', exact: true }).click();
  await expect.poll(() => queries.at(-1)?.searchParams.get('mode')).toBe('challenge');
  expect(queries.at(-1)?.searchParams.has('venueId')).toBe(false);
});

test('B-5 PRAC-16 로그인 사용자는 서버 내 기록을 키별로 조회한다', async ({ page }) => {
  await authenticatedPractice(page);
  let authorization: string | undefined;
  await page.route('**/api/practice/records/me', (route) => {
    authorization = route.request().headers()['authorization'];
    return route.fulfill({ json: { success: true, data: {
      'practice:basic:kspo-dome': { round: 7, totalMs: 30000 }, 'challenge:nol:all': { round: 11, totalMs: 60000 },
    } } });
  });
  await page.goto(`/practice?seed=${SEED}`);
  const records = page.getByRole('table', { name: '내 기록', exact: true });
  await expect(records.getByText('7라운드', { exact: true })).toBeVisible();
  await expect(records.getByText('11라운드', { exact: true })).toBeVisible();
  expect(authorization).toBe('Bearer practice-test-access');
});

test('B-5 PRAC-08 로그인 등록은 로컬 최고 기록만 인증 POST하고 중복 클릭을 막는다', async ({ page }) => {
  await page.clock.install();
  await authenticatedPractice(page);
  const posts: unknown[] = [];
  let authorization: string | undefined;
  await page.route('**/api/practice/results', (route) => {
    posts.push(route.request().postDataJSON());
    authorization = route.request().headers()['authorization'];
    return route.fulfill({ status: 201, json: { success: true, data: { id: 51, bestUpdated: true } } });
  });
  await startGame(page);
  await page.clock.fastForward(20_001);
  const dialog = page.getByRole('dialog', { name: '게임 종료' });
  await expect(dialog.getByText('이 기록을 랭킹에 등록할까요?')).toBeVisible();
  expect(posts).toHaveLength(0);
  await dialog.getByRole('button', { name: '랭킹 등록', exact: true }).click();
  await expect(dialog.getByText('랭킹 등록 완료', { exact: true })).toBeVisible();
  await expect(dialog.getByRole('button', { name: '등록 완료', exact: true })).toBeDisabled();
  expect(posts).toEqual([{ mode: 'practice', siteId: 'basic', venueId: 'kspo-dome', reachedRound: 3, totalMs: 12345 }]);
  expect(authorization).toBe('Bearer practice-test-access');
});

test('B-5 PRAC-08 업로드 실패를 안내하고 로컬 기록과 재시작을 유지한다', async ({ page }) => {
  await page.clock.install();
  await authenticatedPractice(page);
  await page.route('**/api/practice/results', (route) => route.fulfill({ status: 503, json: { success: false } }));
  await startGame(page);
  await page.clock.fastForward(20_001);
  const dialog = page.getByRole('dialog', { name: '게임 종료' });
  await dialog.getByRole('button', { name: '랭킹 등록', exact: true }).click();
  await expect(dialog.getByText('랭킹 등록에 실패했습니다. 다시 시도해 주세요.')).toBeVisible();
  expect(await page.evaluate(() => JSON.parse(localStorage.getItem('ticketvault-practice-best') ?? '{}')['basic:kspo-dome'].round)).toBe(3);
  await dialog.getByRole('button', { name: '다시 하기', exact: true }).click();
  await expect(page.getByTestId('practice-captcha')).toBeVisible();
});

test('B-5 PRAC-08 익명 등록은 로그인 후 복귀해 한 번만 업로드한다', async ({ page }) => {
  await page.clock.install();
  await practiceLoginFixture(page);
  const posts: unknown[] = [];
  await page.route('**/api/practice/results', (route) => {
    posts.push(route.request().postDataJSON());
    return route.fulfill({ status: 201, json: { success: true, data: { id: 52, bestUpdated: true } } });
  });
  await startGame(page);
  await clearRound(page, 1);
  await page.getByRole('button', { name: '다음 라운드', exact: true }).click();
  await page.clock.fastForward(18_001);
  await page.getByRole('dialog', { name: '게임 종료' }).getByRole('button', { name: '랭킹 등록하기', exact: true }).click();
  expect(posts).toHaveLength(0);
  await completePracticeLogin(page);
  await expect(page.getByText('랭킹 등록 완료', { exact: true })).toBeVisible();
  expect(posts).toHaveLength(1);
  expect(posts[0]).toMatchObject({ mode: 'practice', siteId: 'basic', venueId: 'kspo-dome', reachedRound: 1 });
  await page.reload();
  await expect(page.getByRole('button', { name: '익명으로 시작', exact: true })).toBeVisible();
  expect(posts).toHaveLength(1);
});

test('B-5 PRAC-08 익명은 등록 선택 없이 로컬 기록만 남긴다', async ({ page }) => {
  await page.clock.install();
  const privateRequests: string[] = [];
  page.on('request', (request) => {
    if (/\/api\/practice\/(results|records\/me)$/.test(new URL(request.url()).pathname)) privateRequests.push(request.url());
  });
  await startGame(page);
  await clearRound(page, 1);
  await page.getByRole('button', { name: '다음 라운드', exact: true }).click();
  await page.clock.fastForward(18_001);
  await expect(page.getByRole('dialog', { name: '게임 종료' })).toBeVisible();
  expect(privateRequests).toEqual([]);
  expect(await page.evaluate(() => JSON.parse(localStorage.getItem('ticketvault-practice-best') ?? '{}')['basic:kspo-dome'].round)).toBe(1);
});

test('B-5 PRAC-08 챌린지는 공연장 null로 최고 기록을 업로드한다', async ({ page }) => {
  await page.clock.install();
  await authenticatedPractice(page);
  let posted: unknown;
  await page.route('**/api/practice/results', (route) => {
    posted = route.request().postDataJSON();
    return route.fulfill({ status: 201, json: { success: true, data: { id: 53, bestUpdated: true } } });
  });
  await page.goto(`/practice?seed=${SEED}`);
  await page.getByRole('button', { name: '챌린지 모드', exact: true }).click();
  await page.getByRole('button', { name: '익명으로 시작', exact: true }).click();
  await page.clock.fastForward(20_001);
  const dialog = page.getByRole('dialog', { name: '게임 종료' });
  await dialog.getByRole('button', { name: '랭킹 등록', exact: true }).click();
  await expect(dialog.getByText('랭킹 등록 완료', { exact: true })).toBeVisible();
  expect(posted).toEqual({
    mode: 'challenge', siteId: 'basic', venueId: null, reachedRound: 2, totalMs: 10001,
    submissionId: expect.stringMatching(/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/),
  });
});

test('B-5 PRAC-01 READY 로그인 시작은 선택한 모드와 흐름으로 돌아온다', async ({ page }) => {
  await practiceLoginFixture(page);
  let posts = 0;
  page.on('request', (request) => { if (request.method() === 'POST' && request.url().endsWith('/api/practice/results')) posts++; });
  await page.goto(`/practice?seed=${SEED}`);
  await page.getByRole('button', { name: '챌린지 모드', exact: true }).click();
  await page.getByRole('button', { name: 'NOL티켓', exact: true }).click();
  await page.getByRole('button', { name: '랭킹 등록하기', exact: true }).click();
  await completePracticeLogin(page);
  await expect(page.getByRole('heading', { name: '회차 선택', exact: true })).toBeVisible();
  await expect(page.getByTestId('practice-venue')).toHaveText('올림픽홀');
  expect(posts).toBe(0);
});

test('PRAC-06 six-seat concert uses the full practice map', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await mockConcerts(page, [concert(1, { totalSeats: 6 })], SOURCE_SEATS.slice(0, 6));
  await startGame(page);
  for (const total of [3000, 4000, 5000, 6000, 6000]) {
    await expect(page.getByTestId('practice-round')).toContainText(total.toLocaleString('ko-KR') + '석');
    await passCaptcha(page);
    await passPuzzle(page);
    await expect(page.locator('.practice-seat')).toHaveCount(total);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
    const count = await openSeats(page).count();
    expect(count).toBeGreaterThanOrEqual(1);
    expect(count).toBeLessThanOrEqual(4);
    const timer = page.getByRole('timer', { name: '남은 시간' });
    const before = await timer.innerText();
    const seat = openSeats(page).first();
    await seat.click();
    await expect(seat).toHaveAttribute('aria-pressed', 'true');
    await expect(timer).not.toHaveText(before, { timeout: 1500 });
    await page.getByRole('button', { name: '예매하기', exact: true }).click();
    await page.getByRole('button', { name: '다음 라운드', exact: true }).click();
  }
});

test('GC-03 구역 재탐색과 선점 복구', async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 740 });
  await page.goto('/practice?seed=3');
  await page.getByRole('button', { name: 'YES24 티켓', exact: true }).click();
  await page.getByRole('checkbox', { name: /모의 선점/ }).check();
  await page.getByRole('button', { name: '익명으로 시작' }).click();
  await passDate(page);
  await passCaptcha(page);
  await passPuzzle(page);
  const first = await passSection(page);
  await page.getByRole('button', { name: '구역 다시 선택' }).click();
  expect(await passSection(page)).toBe(first);
  await openSeats(page).first().click();
  await page.getByRole('button', { name: '예매하기' }).click();
  await expect(page.getByRole('alert')).toContainText('선점');
  await expect(page.getByRole('button', { name: first + ' 잔여 0석' })).toBeDisabled();
  expect(await passSection(page)).not.toBe(first);
  await openSeats(page).first().click();
  await page.getByRole('button', { name: '예매하기' }).click();
  await expect(page.getByText('라운드 1 성공')).toBeVisible();
});
