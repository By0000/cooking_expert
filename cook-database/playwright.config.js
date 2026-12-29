import { defineConfig } from '@playwright/test';
export default defineConfig({
  testDir: './tests/e2e', workers: 1, timeout: 60000,
  reporter: [['list'], ['json', { outputFile: 'docs/test-results-browser.json' }]],
  use: { baseURL: 'http://127.0.0.1:15174', viewport: { width: 1600, height: 1000 }, launchOptions: process.env.CKBMS_BROWSER_PATH ? { executablePath: process.env.CKBMS_BROWSER_PATH } : { channel: 'chrome' }, screenshot: 'only-on-failure' },
  webServer: [
    { command: 'python tests/isolated_backend.py', url: 'http://127.0.0.1:18003/api/health', reuseExistingServer: false, timeout: 60000 },
    { command: 'npm run dev -- --port 15174', url: 'http://127.0.0.1:15174', env: { CKBMS_BACKEND_URL: 'http://127.0.0.1:18003' }, reuseExistingServer: false, timeout: 60000 },
  ],
});
