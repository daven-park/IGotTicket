// 실백엔드 통합 E2E: page.route mock 없이 실제 /api/concerts, /api/practice/* 를 호출한다.
// 실행 조건(PRAC-BE-03 live): 백엔드(:8080)+DB+프론트(:5173) 스택이 떠 있을 때만 돈다.
//   PRACTICE_LIVE=1 npx playwright test practice-live
// 가드가 없으면 기본 `playwright test`(백엔드 없는 CI 포함)에서 전부 skip된다.
import { expect, test, type Page, type APIRequestContext } from '@playwright/test';

const SEED = 20261117;
const BACKEND = process.env.PRACTICE_BACKEND_URL ?? 'http://localhost:8080';
const AUTH_STORAGE_KEY = 'ticketvault-auth';
const BEST_STORAGE_KEY = 'ticketvault-practice-best';

// 실백엔드 스택이 없으면 이 파일 전체를 건너뛴다.
test.skip(!process.env.PRACTICE_LIVE, 'requires a live backend+frontend stack (set PRACTICE_LIVE=1)');

interface LiveUser {
  name: string;
  accessToken: string;
  refreshToken: string;
  user: { id: number; email: string; name: string; role: string; createdAt: string };
}

// 실 백엔드에 고유 계정을 만들고 로그인해 실제 JWT를 받는다.
async function signUpAndLogin(request: APIRequestContext): Promise<LiveUser> {
  const stamp = Date.now();
  const email = `e2e-live-${stamp}@test.com`;
  const name = `LiveRunner${stamp}`;
  const password = 'LiveTest1234!';

  const signup = await request.post(`${BACKEND}/api/auth/signup`, {
    data: { email, password, name },
  });
  expect(signup.status(), 'signup should succeed against the live backend').toBe(201);

  const login = await request.post(`${BACKEND}/api/auth/login`, {
    data: { email, password },
  });
  expect(login.ok(), 'login should succeed against the live backend').toBe(true);
  const body = (await login.json()).data;
  return { name, accessToken: body.accessToken, refreshToken: body.refreshToken, user: body.user };
}

// 실제 토큰을 authStore localStorage에 심어 로그인 상태로 시작한다.
async function startAuthenticated(page: Page, live: LiveUser, best: Record<string, { round: number; totalMs: number }>) {
  const authState = {
    state: {
      accessToken: live.accessToken,
      refreshToken: live.refreshToken,
      isAdmin: false,
      user: live.user,
    },
    version: 0,
  };
  await page.addInitScript(
    ([authKey, authValue, bestKey, bestValue]) => {
      localStorage.setItem(authKey, authValue);
      localStorage.setItem(bestKey, bestValue);
    },
    [AUTH_STORAGE_KEY, JSON.stringify(authState), BEST_STORAGE_KEY, JSON.stringify(best)] as const,
  );
}

async function passCaptcha(page: Page) {
  const code = await page.getByTestId('practice-captcha').getAttribute('data-code');
  expect(code).toMatch(/^[A-Z]{6}$/);
  await page.getByLabel('보안문자 입력').fill(code!.toLowerCase());
  await page.getByRole('button', { name: '입력 완료' }).click();
}

async function passPuzzle(page: Page) {
  const target = await page.getByTestId('practice-puzzle-gap').getAttribute('data-position');
  expect(target).not.toBeNull();
  await page.getByLabel('퍼즐 조각 위치').fill(target!);
  await page.getByRole('button', { name: '다음', exact: true }).click();
}

function openSeats(page: Page) {
  return page.getByRole('button', { name: /^예매 가능 좌석 / });
}

test('PRAC-BE-03 live 익명 플레이가 실제 콘서트/좌석 read로 1라운드를 클리어한다', async ({ page }) => {
  const apiCalls: string[] = [];
  page.on('request', (request) => {
    const url = new URL(request.url());
    if (url.pathname.startsWith('/api/')) apiCalls.push(`${request.method()} ${url.pathname}`);
  });

  await page.goto(`/practice?seed=${SEED}`);
  await page.getByRole('button', { name: 'KSPO DOME', exact: true }).click();
  await page.getByRole('button', { name: '익명으로 시작', exact: true }).click();

  await passCaptcha(page);
  await passPuzzle(page);

  // 실 /api/concerts/{id}/seats 에서 읽은 실제 좌석이 좌석맵에 렌더된다.
  await expect(page.getByTestId('practice-source-seat').first()).toBeVisible();
  const count = await openSeats(page).count();
  expect(count).toBeGreaterThanOrEqual(1);
  expect(count).toBeLessThanOrEqual(4);

  await openSeats(page).first().click();
  await page.getByRole('button', { name: '예매하기', exact: true }).click();
  await expect(page.getByText('라운드 1 성공')).toBeVisible();

  // 실제 콘서트 목록을 읽었고, 익명이므로 서버 기록 POST는 없다.
  expect(apiCalls.some((call) => call === 'GET /api/concerts')).toBe(true);
  expect(apiCalls.some((call) => call.includes('/api/concerts/') && call.endsWith('/seats'))).toBe(true);
  expect(apiCalls).not.toContain('POST /api/practice/results');
});

test('PRAC-BE-03 live 로그인 등록이 실제 POST로 올라가 실제 랭킹 표에 보인다', async ({ page, request }) => {
  const live = await signUpAndLogin(request);
  const localBest = { 'basic:kspo-dome': { round: 3, totalMs: 42000 } };
  await startAuthenticated(page, live, localBest);
  await page.clock.install();

  await page.goto(`/practice?seed=${SEED}`);
  await page.getByRole('button', { name: 'KSPO DOME', exact: true }).click();
  await page.getByRole('button', { name: '익명으로 시작', exact: true }).click();

  // 1라운드 제한시간을 넘겨 게임을 끝낸다.
  await page.clock.fastForward(20_001);
  const dialog = page.getByRole('dialog', { name: '게임 종료' });
  await expect(dialog).toBeVisible();

  // 로컬 최고 기록을 실제 /api/practice/results 로 인증 POST 한다.
  await dialog.getByRole('button', { name: '랭킹 등록', exact: true }).click();
  await expect(dialog.getByText('랭킹 등록 완료', { exact: true })).toBeVisible();
  await expect(dialog.getByRole('button', { name: '등록 완료', exact: true })).toBeDisabled();

  // 시작 화면으로 돌아가 실제 /api/practice/ranking 을 읽는 랭킹 표에서 내 기록을 확인한다.
  await dialog.getByRole('button', { name: '공연장 바꾸기', exact: true }).click();
  const ranking = page.getByRole('table', { name: '랭킹', exact: true });
  await expect(ranking.getByText(live.name, { exact: true })).toBeVisible();

  // 서버가 best를 돌려주는지도 교차 확인한다.
  const records = await request.get(`${BACKEND}/api/practice/records/me`, {
    headers: { Authorization: `Bearer ${live.accessToken}` },
  });
  expect(records.ok()).toBe(true);
  const data = (await records.json()).data;
  expect(data['practice:basic:kspo-dome']).toMatchObject({ round: 3, totalMs: 42000 });
});
