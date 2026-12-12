import {test, expect} from '@playwright/test';

test('public 701 report tells the baseline, waiting space and evidence story', async ({page}) => {
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.goto('/701-proposal/?lang=en');
  await expect(page.getByRole('heading', {level: 1})).toHaveText('You arrive at 08:29. Have you missed the 08:30 bus?');
  await expect(page.locator('.lede')).toContainText('83.3%');
  await page.getByRole('link', {name: 'Rush-hour traffic'}).click();
  const traffic = page.locator('#peak-traffic');
  await expect(page).toHaveURL(/#peak-traffic$/);
  await expect(traffic.getByRole('heading', {name: 'Rua Dom Afonso Henriques at rush hour'})).toBeVisible();
  await expect(traffic).toContainText('32 late checks with buses alone to 103');
  await expect(traffic.getByRole('figure')).toContainText('520');
  await expect(traffic).toContainText('all-day bus lanes');
  await expect(traffic).toContainText('peak-only lane');
  await expect(traffic).toContainText('Reduce the incentive to drive alone');
  const cordon = await page.request.get('/701-proposal/traffic/areosa/porto-pmus-cordon-counts.csv');
  expect(cordon.ok()).toBe(true);
  expect((await cordon.text()).trim().split('\n')).toHaveLength(85);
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
  expect((await audit.text()).trim().split('\n')).toHaveLength(54217);
  await expect(page.getByRole('heading', {name: 'What should the passenger be able to count on?'})).toBeVisible();
  await expect(page.locator('.scores tr').last()).toContainText('+43 / +38');
  await page.getByText('Compare the six other waiting-space arrangements').click();
  await expect(page.getByRole('row', {name: /Ermesinde Estação, Coriscos and Pícua/})).toContainText('1,007');
  await expect(page.locator('#verdict + p')).toContainText('None of the nine runs passed every visit');
  await page.getByText('How late were the buses, and how often did two arrive together?').click();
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
  await expect(page.locator('#street-comparison')).toContainText('11 of 11');
  await expect(page.locator('#repeat-tests')).toContainText('-5 / +7');
  const corridor = page.locator('#corridor');
  const route = id => corridor.locator('[data-rows] tr').filter({has: page.getByRole('rowheader', {name: new RegExp('^'+id)})});
  await expect(route('702')).toContainText('-11');
  await expect(route('703')).toContainText('-3');
  await corridor.getByLabel('Simulation run').selectOption('43');
  await expect(route('703')).toContainText('+11');
  await corridor.getByRole('button', {name: 'All day'}).click();
  await expect(route('703')).toContainText('-6');
  expect(errors).toEqual([]);
});

test('Portuguese mobile layout shows the story and keeps the earlier simulator in evidence', async ({page}) => {
  await page.setViewportSize({width: 390, height: 844});
  await page.goto('/701-proposal/?lang=pt');
  await expect(page.getByRole('heading', {level: 1})).toHaveText('Chegou à paragem às 08h29. Já perdeu o 701 das 08h30?');
  await expect(page.getByRole('img', {name: /Mapa da linha 701/})).toBeVisible();
  await expect(page.getByRole('heading', {name: 'Rua Dom Afonso Henriques nas horas de ponta'})).toBeVisible();
  await expect(page.locator('#peak-traffic')).toContainText('Reduzir o incentivo a ir sozinho de carro');
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  await expect(page.locator('iframe')).toHaveCount(0);
  await page.getByText('Explorar o replay do estudo anterior', {exact: true}).click();
  await expect(page.getByRole('link', {name: 'Abrir o replay em vista aérea'}))
    .toHaveAttribute('href', 'technical.html?lang=pt&dimension=2d#replay');
  await page.goto('/701-proposal/?lang=pt&dimension=2d#replay');
  await expect(page).toHaveURL(/technical\.html.*#replay$/);
  await expect(page.locator('#replayStatus')).toContainText('Replay verificado');
});

test('the civic question and report link can be copied from the 701 report', async ({ page, context }) => {
  await context.grantPermissions(['clipboard-write', 'clipboard-read']);
  await page.goto('/701-proposal/?lang=pt#public-trial');
  await page.getByRole('button', { name: 'Copiar pergunta', exact: true }).click();
  expect(await page.evaluate(() => navigator.clipboard.readText())).toContain('via BUS todo o dia');
  await page.getByRole('button', { name: 'Copiar ligação para o relatório', exact: true }).click();
  expect(await page.evaluate(() => navigator.clipboard.readText())).toContain('701-proposal/');
});
