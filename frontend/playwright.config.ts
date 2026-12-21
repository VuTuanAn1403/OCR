import { defineConfig } from "@playwright/test";
import { randomUUID } from "node:crypto";

const windows = process.platform === "win32";
const python = windows ? "Scripts/python.exe" : "bin/python";
// Playwright reloads the config in workers. Keep all screenshots under the
// runner's unique output directory, which Playwright clears on startup.
if (process.env.TEST_WORKER_INDEX === undefined)
  process.env.GD0_PLAYWRIGHT_RUN = randomUUID();
const run = process.env.GD0_PLAYWRIGHT_RUN;
if (!run || !/^[a-f0-9-]{36}$/.test(run))
  throw new Error("Invalid Playwright run ID");

export default defineConfig({
  testIgnore: process.env.DTI_PHASE2 === "1" ? [] : ["**/phase2.spec.cjs"],
  testDir: "../tests/e2e",
  timeout: 90000,
  workers: 1,
  forbidOnly: true,
  reporter: [["list"], ["../tests/e2e/required.cjs"]],
  outputDir: "../.tmp/playwright/" + run,
  use: {
    actionTimeout: 15000,
    serviceWorkers: "block",
    baseURL: "http://127.0.0.1:8071",
    channel: process.env.CHROME_CHANNEL || (windows ? "chrome" : undefined),
    viewport: { width: 1440, height: 945 },
  },
  webServer: {
    command: `"../backend/.venv/${python}" -B -X utf8 ../backend/scripts/ui_test_server.py`,
    port: 8071,
    reuseExistingServer: false,
    timeout: 60000,
  },
});
