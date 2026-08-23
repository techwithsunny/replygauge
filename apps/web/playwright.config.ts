import { defineConfig, devices } from "@playwright/test";
import { createHash } from "node:crypto";
import path from "node:path";
import { fileURLToPath } from "node:url";

const repositoryRoot = fileURLToPath(new URL("../..", import.meta.url));
const apiPort = process.env.RESOLVELAB_E2E_API_PORT ?? "8100";
const emailSinkPort = process.env.RESOLVELAB_E2E_EMAIL_SINK_PORT ?? "8200";
const webPort = process.env.RESOLVELAB_E2E_WEB_PORT ?? "3100";
const baseURL = process.env.RESOLVELAB_E2E_BASE_URL ?? `http://127.0.0.1:${webPort}`;
const authSecret =
  process.env.BETTER_AUTH_SECRET ??
  createHash("sha256").update("ReplyGauge public local E2E fixture key").digest("base64url");
const databasePort = process.env.RESOLVELAB_POSTGRES_PORT ?? "5432";
const objectStorePort = process.env.RESOLVELAB_S3_PORT ?? "9000";
const databaseUrl =
  process.env.RESOLVELAB_DATABASE_URL ??
  `postgresql://resolvelab:resolvelab-local-only@127.0.0.1:${databasePort}/resolvelab_e2e`;
process.env.RESOLVELAB_E2E_DATABASE_URL ??= databaseUrl;
const pythonPath = [
  path.join(repositoryRoot, "services/api/src"),
  path.join(repositoryRoot, "services/worker/src"),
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
      command: `node apps/web/e2e/email-sink.mjs`,
      cwd: repositoryRoot,
      env: {
        ...process.env,
        RESOLVELAB_E2E_EMAIL_SINK_PORT: emailSinkPort,
      },
      reuseExistingServer: !process.env.CI,
      timeout: 30_000,
      url: `http://127.0.0.1:${emailSinkPort}/health`,
    },
    {
      command: `.venv/bin/uvicorn resolvelab_api.main:app --host 127.0.0.1 --port ${apiPort}`,
      cwd: repositoryRoot,
      env: {
        ...process.env,
        LOKY_MAX_CPU_COUNT: "8",
        PYTHONPATH: pythonPath,
        RESOLVELAB_AUTH_AUDIENCE: "resolvelab-api",
        RESOLVELAB_AUTH_ISSUER: baseURL,
        RESOLVELAB_AUTH_JWKS_URL: `${baseURL}/api/auth/jwks`,
        RESOLVELAB_DATABASE_URL: databaseUrl,
        RESOLVELAB_ENVIRONMENT: "test",
        RESOLVELAB_TRUST_PROXY_HEADERS: "true",
        RESOLVELAB_S3_ACCESS_KEY: "resolvelab-local",
        RESOLVELAB_S3_BUCKET: "resolvelab-local",
        RESOLVELAB_S3_HOST: "127.0.0.1",
        RESOLVELAB_S3_PORT: objectStorePort,
        RESOLVELAB_S3_PUBLIC_ENDPOINT: `127.0.0.1:${objectStorePort}`,
        RESOLVELAB_S3_SECRET_KEY: "resolvelab-local-only",
        RESOLVELAB_S3_SECURE: "false",
        RESOLVELAB_SAMPLE_RATE_LIMIT_REQUESTS: "100",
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
        BETTER_AUTH_SECRET: authSecret,
        BETTER_AUTH_URL: baseURL,
        GOOGLE_CLIENT_ID: "synthetic-google-client.apps.example.test",
        GOOGLE_CLIENT_SECRET: "synthetic-google-client-secret",
        NEXT_TELEMETRY_DISABLED: "1",
        RESOLVELAB_API_BASE_URL: `http://127.0.0.1:${apiPort}`,
        RESOLVELAB_AUTH_DATABASE_URL: databaseUrl,
        RESOLVELAB_AUTH_JWT_AUDIENCE: "resolvelab-api",
        RESOLVELAB_BROWSER_UPLOAD_ORIGIN: `http://127.0.0.1:${objectStorePort}`,
        RESOLVELAB_ENVIRONMENT: "test",
        RESOLVELAB_VERIFICATION_EMAIL_BEARER_TOKEN: "synthetic-e2e-email-token",
        RESOLVELAB_VERIFICATION_EMAIL_ENDPOINT: `http://127.0.0.1:${emailSinkPort}/emails`,
        RESOLVELAB_VERIFICATION_EMAIL_FROM: "ReplyGauge <verify@auth.replygauge.test>",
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
