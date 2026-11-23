// 티켓팅 연습 게임 화면 E2E. backend 호출이 없어 API 모킹이 필요 없다.
// 요구사항: docs/CONTENT_SPEC.md PRAC-*, 화면 계약: docs/services/practice.md
import { expect, test, type Page } from '@playwright/test';

const SEED = 20261117;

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
  await page.getByRole('button', { name: '맞추기', exact: true }).click();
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
  await expect(page.getByTestId('practice-round')).toContainText('1,000석');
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
  await expect(round).toContainText('2,000석');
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
  await page.getByRole('button', { name: '맞추기', exact: true }).click();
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
