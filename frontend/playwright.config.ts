import { defineConfig, devices } from '@playwright/test';

/**
 * End-to-end tests. They need the backend running (default http://127.0.0.1:8000)
 * and a throwaway database, so the real journal data is not touched.
 * Set E2E_BASE_URL to test an already running frontend or preview server.
 */
const baseURL = process.env.E2E_BASE_URL || 'http://127.0.0.1:5173';
// Optional: use an installed browser instead of the Playwright download,
// e.g. E2E_CHANNEL=chrome or E2E_CHANNEL=msedge.
const channel = process.env.E2E_CHANNEL;

export default defineConfig({
  testDir: './e2e',
  timeout: 60_000,
  expect: { timeout: 10_000 },
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [['list']],
  use: {
    baseURL,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'], ...(channel ? { channel } : {}) } }],
  webServer: process.env.E2E_BASE_URL
    ? undefined
    : {
        command: 'npm run dev -- --port 5173 --strictPort',
        url: 'http://127.0.0.1:5173',
        reuseExistingServer: true,
        timeout: 60_000,
      },
});
