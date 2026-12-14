import { defineConfig } from '@playwright/test'
export default defineConfig({
  testDir: './tests',
  workers: 1,
  timeout: 150000,
  use: {
    baseURL: 'http://127.0.0.1:8765',
    channel: process.env.AXON_BROWSER || 'chrome',
    launchOptions: { args: ['--enable-unsafe-swiftshader'] },
  },
  webServer: {
    cwd: '..',
    command:
      process.platform === 'win32'
        ? '.venv\\Scripts\\python.exe -m axon.server'
        : '.venv/bin/python -m axon.server',
    url: 'http://127.0.0.1:8765/api/model',
    reuseExistingServer: true,
  },
})
