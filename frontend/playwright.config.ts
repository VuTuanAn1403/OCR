import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "../tests/e2e",
  timeout: 90000,
  workers: 1,
  outputDir: "../.tmp/playwright",
  use: {
    actionTimeout: 15000,
    baseURL: "http://127.0.0.1:8071",
    channel: process.env.CHROME_CHANNEL || "chrome",
    viewport: { width: 1440, height: 945 },
  },
  webServer: {
    command:
      "..\\backend\\.venv\\Scripts\\python.exe -B -X utf8 ..\\backend\\scripts\\ui_test_server.py",
    url: "http://127.0.0.1:8071/api/v1/dashboard",
    reuseExistingServer: false,
    timeout: 60000,
  },
});
