import { expect, test, type Locator } from '@playwright/test';

for (const mobile of [false, true]) {
  test.describe(mobile ? 'touch' : 'keyboard', () => {
    test.use({ hasTouch: mobile, viewport: mobile ? { width: 360, height: 740 } : { width: 1366, height: 768 } });

    test(mobile ? 'GC-02 mobile' : 'GC-02 desktop', async ({ page }) => {
      const writes: string[] = [];
      await page.route(url => url.pathname.startsWith('/api/'), route => {
        if (route.request().method() !== 'GET') writes.push(route.request().method());
        return route.fulfill({ json: { success: true, data: { items: [], serverEpochMs: 1800000000000 } } });
      });
      const activate = (item: Locator) => mobile ? item.tap() : item.press('Enter');
      const button = (name: string) => page.getByRole('button', { name });
      const fits = async () => expect(await page.evaluate(() =>
        document.documentElement.scrollWidth <= innerWidth)).toBe(true);
      await page.goto('/', { waitUntil: 'domcontentloaded' });
      const entry = page.getByRole('link', { name: /보안문자 연습/ });
      await expect(entry).toBeVisible();
      await activate(entry);
      await fits();
      const hard = page.getByRole('radio', { name: '어려움' });
      if (mobile) await hard.tap();
      else await page.getByRole('radio', { name: '보통' }).press('ArrowRight');
      await expect(hard).toBeChecked();
      await activate(button('연습 시작'));
      const input = page.getByRole('textbox', { name: '보안문자 입력' });
      await expect(input).toBeFocused();
      await fits();
      for (let i = 0; i <= 5; i++) {
        const code = await page.getByLabel('표시된 보안문자').innerText();
        const answer = code.replace(/\s/g, '').toLowerCase();
        await input.fill(i ? answer : answer === 'aaaaaa' ? 'bbbbbb' : 'aaaaaa');
        if (mobile) await button('입력 완료').tap();
        else await page.keyboard.press('Enter');
        if (!i) await expect(page.getByRole('alert')).toBeVisible();
        if (i < 5) await expect(input).toBeFocused();
      }
      await expect(page.getByText('83.3%')).toBeVisible();
      await fits();
      await expect(button('재도전')).toBeFocused();
      if (mobile) await button('재도전').tap();
      else await page.keyboard.press('Enter');
      await expect(input).toBeFocused();
      await expect(page.getByText('1 / 5')).toBeVisible();
      await expect(page.getByText(/어려움/)).toBeVisible();
      expect(writes).toEqual([]);
    });
  });
}
