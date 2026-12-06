import { defineConfig } from '@playwright/test'
const baseURL = process.env.E2E_BASE_URL ?? 'http://localhost:5190'
export default defineConfig({
  testDir: './e2e', workers: 1, fullyParallel: false, timeout: 90_000,
  expect: { timeout: 15_000 }, reporter: 'list',
  use: { baseURL, trace: 'off', screenshot: 'off', video: 'off', ...(process.env.BROWSER_CHANNEL ? { channel: process.env.BROWSER_CHANNEL } : {}) },
  projects: [
    { name: 'escritorio', use: { browserName: 'chromium', viewport: { width: 1440, height: 1000 } } },
    { name: 'movil', use: { browserName: 'chromium', viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true } },
  ],
})
