import {defineConfig, devices} from '@playwright/test';

export default defineConfig({
  testDir: './tests',
  fullyParallel: false,
  workers: 1,
  retries: 0,
  timeout: 60000,
  expect: {timeout: 10000},
  reporter: [['list'], ['html', {open: 'never'}]],
  use: {
    baseURL: 'http://127.0.0.1:4173',
    reducedMotion: 'reduce',
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
    // Full Chromium's new headless mode preserves notification permissions.
    // Headless Shell can report requestPermission=granted but permission=denied.
    launchOptions: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE ? {executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE} : {channel: 'chromium'},
  },
  projects: [
    {name: 'android', use: {...devices['Pixel 7']}},
    {name: 'desktop', use: {...devices['Desktop Chrome']}},
  ],
  webServer: [
    {command: process.env.E2E_API_COMMAND || 'python server.py', url: 'http://127.0.0.1:8173/health', env: {RITMO_E2E: '1'}, reuseExistingServer: false, timeout: 60000},
    {command: 'node server-web.mjs', url: 'http://127.0.0.1:4173', reuseExistingServer: false, timeout: 60000},
  ],
});
