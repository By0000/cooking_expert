// Read-only checks against the existing backend via the independent Vite proxy.
import { chromium } from '@playwright/test';
import { mkdir, writeFile } from 'node:fs/promises';
const base = process.env.CKBMS_FRONTEND_URL || 'http://127.0.0.1:5174';
const browser = await chromium.launch({ channel: 'chrome', headless: true });
try {
  const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } });
  const errors = [], writes = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.route('**/api/**', async route => {
    if (route.request().method() !== 'GET') { writes.push(route.request().url()); await route.abort(); } else await route.continue();
  });
  await page.goto(base + '/#dashboard');
  await page.locator('.metric-card strong').first().waitFor();
  await page.waitForFunction(() => [...document.querySelectorAll('.metric-card strong')].every(el => /\d/.test(el.textContent)));
  await page.locator('.ant-spin-spinning').waitFor({ state: 'hidden' });
  await mkdir('docs/screenshots', { recursive: true });
  await page.screenshot({ path: 'docs/screenshots/10-live-dashboard-5174.png', fullPage: true });
  const counts = await page.locator('.metric-card strong').allTextContents();
  await page.goto(base + '/#process');
  await page.locator('.table-link').first().click();
  await page.locator('.graph-node').first().waitFor();
  await page.screenshot({ path: 'docs/screenshots/11-live-standard-graph.png', fullPage: true });
  const nodes = await page.locator('.graph-node').count();
  const report = { at: new Date().toISOString(), base, readOnly: true, writes, pageErrors: errors, counts, standardNodes: nodes };
  await writeFile('docs/live-ui-verification.json', JSON.stringify(report, null, 2) + '\n');
  console.log(JSON.stringify(report, null, 2));
  if (errors.length || writes.length) process.exitCode = 1;
} finally { await browser.close(); }
