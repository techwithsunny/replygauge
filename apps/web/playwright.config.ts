import { defineConfig, devices } from "@playwright/test";
import path from "node:path";
import { fileURLToPath } from "node:url";

const repositoryRoot = fileURLToPath(new URL("../..", import.meta.url));
const apiPort = process.env.RESOLVELAB_E2E_API_PORT ?? "8100";
const webPort = process.env.RESOLVELAB_E2E_WEB_PORT ?? "3100";
const baseURL = process.env.RESOLVELAB_E2E_BASE_URL ?? `http://127.0.0.1:${webPort}`;
const pythonPath = [
  path.join(repositoryRoot, "services/api/src"),
  path.join(repositoryRoot, "packages/contracts/python/src"),
].join(path.delimiter);

export default defineConfig({
  testDir: "./e2e",
  outputDir: "../../artifacts/playwright/results",
  fullyParallel: false,
  forbidOnly: Boolean(process.env.CI),
  retries: process.env.CI ? 1 : 0,
  workers: 1,
  reporter: [
    ["list"],
    ["html", { open: "never", outputFolder: "../../artifacts/playwright/report" }],
  ],
  use: {
    baseURL,
    screenshot: "only-on-failure",
    trace: "retain-on-failure",
    video: "retain-on-failure",
  },
  webServer: [
    {
      command: `.venv/bin/uvicorn resolvelab_api.main:app --host 127.0.0.1 --port ${apiPort}`,
      cwd: repositoryRoot,
      env: {
        ...process.env,
        PYTHONPATH: pythonPath,
        RESOLVELAB_ENVIRONMENT: "test",
      },
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
      url: `http://127.0.0.1:${apiPort}/health/live`,
    },
    {
      command: `apps/web/node_modules/.bin/next dev apps/web --hostname 127.0.0.1 --port ${webPort}`,
      cwd: repositoryRoot,
      env: {
        ...process.env,
        NEXT_TELEMETRY_DISABLED: "1",
        RESOLVELAB_API_BASE_URL: `http://127.0.0.1:${apiPort}`,
      },
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
      url: `${baseURL}/api/health/live`,
    },
  ],
  projects: [
    {
      name: "desktop-chromium",
      use: {
        ...devices["Desktop Chrome"],
        viewport: { height: 1_000, width: 1_440 },
      },
    },
    {
      name: "mobile-chromium",
      use: {
        ...devices["Pixel 7"],
        viewport: { height: 800, width: 360 },
      },
    },
  ],
});
