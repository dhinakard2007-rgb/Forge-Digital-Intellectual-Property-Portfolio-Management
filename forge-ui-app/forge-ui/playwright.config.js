import { defineConfig } from '@playwright/test';

// E2E UI tests against the real running app (frontend + backend both
// need to be up). Run: npm run test:e2e
// See e2e/README.md for one-time setup (seeding a demo account).
export default defineConfig({
  testDir: './e2e',
  timeout: 30_000,
  retries: 0,
  use: {
    baseURL: process.env.E2E_BASE_URL || 'http://localhost:5173',
    headless: true,
    screenshot: 'only-on-failure',
  },
  webServer: {
    command: 'npm run dev',
    url: 'http://localhost:5173',
    reuseExistingServer: true,
    timeout: 30_000,
  },
});
