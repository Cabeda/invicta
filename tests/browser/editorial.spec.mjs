import {test, expect} from '@playwright/test';

test('public 701 report tells the baseline, waiting space and evidence story', async ({page}) => {
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.goto('/701-proposal/?lang=en');
  await expect(page.getByRole('heading', {level: 1})).toHaveText('The 701 timetable should work at every stop');
  await expect(page.locator('.lede')).toContainText('within a minute');
  await expect(page.locator('[data-stop-text]')).toContainText('33 of 63');
  await page.getByRole('button', {name: 'All-stop rule + Feira', exact: true}).click();
  await expect(page.locator('[data-stop-text]')).toContainText('28 of 63');
  await page.getByRole('link', {name: 'See the waiting stop on the map'}).click();
  await expect(page.getByRole('button', {name: 'In-lane waits'})).toHaveAttribute('aria-pressed', 'true');
  await expect(page.getByRole('button', {name: 'Zoom to Areosa'})).toHaveAttribute('aria-pressed', 'true');
  await expect(page.locator('[data-stop-text]')).toContainText('117 waits');
  await page.getByRole('combobox', {name: 'Inspect a stop'}).selectOption('ARSM2');
  await expect(page.locator('[data-stop-text]')).toContainText('89 waits');

  const source = await page.request.get('/701-proposal/timetable-checks.csv');
  expect(source.ok()).toBe(true);
  const rows = (await source.text()).trim().split('\n');
  expect(rows).toHaveLength(1429);
  expect(rows.filter(row => row.startsWith('baseline,') && row.endsWith(',1'))).toHaveLength(103);
  const audit = await page.request.get('/701-proposal/stop-audit.csv');
  expect(audit.ok()).toBe(true);
  expect((await audit.text()).trim().split('\n')).toHaveLength(18073);
  await expect(page.getByRole('heading', {name: 'On time is yes or no'})).toBeVisible();
  await expect(page.getByRole('heading', {name: 'Two buses arrived 20 seconds apart'})).toBeVisible();
  await expect(page.locator('#options')).toContainText('31 of 53');
  await page.getByText('Compare the waiting-space tests', {exact: true}).click();
  await expect(page.getByRole('row', {name: /^Areosa \(Feira\)/})).toContainText('88');
  await page.getByText('Traffic counts and source material', {exact: true}).click();
  const counts = await page.request.get('/701-proposal/traffic/traffic-counts.csv');
  await page.getByLabel('Provide new traffic counts (CSV)').setInputFiles({
    name: 'traffic-counts.csv', mimeType: 'text/csv', buffer: await counts.body(),
  });
  await expect(page.getByRole('button', {name: 'Download validated CSV'})).toBeEnabled();
  expect(errors).toEqual([]);
});

test('Portuguese mobile layout shows the story and keeps the earlier simulator in evidence', async ({page}) => {
  await page.setViewportSize({width: 390, height: 844});
  await page.goto('/701-proposal/?lang=pt');
  await expect(page.getByRole('heading', {level: 1})).toHaveText('A linha 701 deve cumprir o horário em cada paragem');
  await expect(page.getByRole('img', {name: /Mapa da linha 701/})).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await expect(page.locator('iframe')).toHaveCount(0);
  await page.getByText('Explorar o replay do estudo anterior', {exact: true}).click();
  await expect(page.getByRole('link', {name: 'Abrir o replay em vista aérea'}))
    .toHaveAttribute('href', 'technical.html?lang=pt&dimension=2d#replay');
  await page.goto('/701-proposal/?lang=pt&dimension=2d#replay');
  await expect(page).toHaveURL(/technical\.html.*#replay$/);
  await expect(page.locator('#replayStatus')).toContainText('Replay verificado');
});
