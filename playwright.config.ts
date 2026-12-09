import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir: './tests',
  testMatch: '*.spec.ts',
  workers: 2,
  use: {
    baseURL: 'http://127.0.0.1:4173/brand-radar/',
    launchOptions: process.env.BROWSER_EXECUTABLE ? { executablePath: process.env.BROWSER_EXECUTABLE } : {},
  },
  webServer: {
    command: 'python3 tests/serve_build.py',
    url: 'http://127.0.0.1:4173/brand-radar/',
    reuseExistingServer: false,
  },
})
