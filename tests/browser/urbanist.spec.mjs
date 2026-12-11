import {test,expect} from '@playwright/test';

test('urbanist proposal binds its successful case to a playable 2D/3D replay and retains mixed repeats',async({page})=>{
 const errors=[];page.on('pageerror',error=>errors.push(error.message));
 await page.goto('/701-proposal/technical.html?lang=en&dimension=2d#replay');
 expect(new URL(page.url()).hash).toBe('#replay');
 await expect(page.locator('h2').first()).toHaveText('127 of 127 arrivals within the timetable window.');
 await expect(page.locator('#robustness')).toContainText('1 of 4 runs passes');
 await expect(page.locator('#replayStatus')).toHaveText('Replay verified against the report’s execution.');
 const clip=page.frameLocator('#replayFrame');
 await expect(clip.locator('#details')).toContainText('701');
 const first=await clip.locator('#clock').textContent();
 await clip.locator('#play').click();
 await expect.poll(()=>clip.locator('#clock').textContent()).not.toBe(first);
 await clip.locator('#play').click();
 await clip.locator('#scrub').fill('300');
 await expect(clip.locator('#clock')).toHaveText('06:55:00');
 await page.getByRole('button',{name:'3D',exact:true}).click();
 await expect(page.locator('#replayStatus')).toHaveText('Replay verified against the report’s execution.');
 await expect(clip.locator('#clock')).toHaveText('06:55:00');
 await expect(clip.locator('#b3')).toHaveAttribute('aria-pressed','true');
 await page.locator('#direction').selectOption('0');
 await page.locator('#language').selectOption('pt');
 await expect(page.locator('#replayStatus')).toContainText('Replay verificado');
 await page.locator('#share').click();
 const url=page.url();await page.reload();
 await expect(page.locator('#replayStatus')).toContainText('Replay verificado');
 expect(page.url()).toBe(url);
 await expect(clip.locator('#clock')).toHaveText('06:55:00');
 await expect(page.locator('#direction')).toHaveValue('0');
 await page.locator('#starting').click();
 await expect(page.locator('#replayStatus')).toContainText('Replay verificado');
 const identity=await page.evaluate(()=>({expected:window.urbanistReport.report.baseline.source.execution_sha256,actual:document.getElementById('replayFrame').contentWindow.nativeCaseView.manifest.parent_execution_sha256}));
 expect(identity.actual).toBe(identity.expected);
 expect(errors).toEqual([]);
});

test('urbanist proposal surfaces replay verification failures and rejects a false parent',async({page})=>{
 await page.route('**/replays/candidate/view-manifest.json',async route=>{
  const response=await route.fetch(),manifest=await response.json();manifest.parent_execution_sha256='0'.repeat(64);
  await route.fulfill({response,json:manifest});
 });
 await page.goto('/701-proposal/technical.html?lang=en');
 await expect(page.locator('#replayStatus')).toContainText('Unable to verify replay: Recording identity mismatch');
 await expect(page.locator('#replayFrame')).toBeVisible();
 expect(await page.frameLocator('#replayFrame').locator('#loading').getAttribute('role')).toBe('alert');
});

test('urbanist proposal stays usable on a phone and exposes source-bound strict and repeat results',async({page})=>{
 await page.setViewportSize({width:390,height:844});
 await page.goto('/701-proposal/technical.html?lang=pt&dimension=2d');
 await expect(page.locator('#robustness')).toContainText('1 de 4');
 await expect(page.locator('#replayStatus')).toContainText('Replay verificado');
 expect(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth)).toBe(true);
 await page.locator('#evidence summary').click();
 await expect(page.locator('#evidence')).toContainText('18 verificações com atraso');
 await expect(page.locator('#evidence tbody tr')).toHaveCount(4);
 await page.screenshot({path:'.cache/701-proposal/urbanist-mobile.png',fullPage:true});
});
