import { expect, type Page } from "@playwright/test";
import { Client } from "pg";

const databasePort = process.env.RESOLVELAB_POSTGRES_PORT ?? "5432";
const databaseUrl =
  process.env.RESOLVELAB_E2E_DATABASE_URL ??
  `postgresql://resolvelab:resolvelab-local-only@127.0.0.1:${databasePort}/resolvelab_e2e`;

export async function createVerifiedAccount(
  page: Page,
  values: { readonly email: string; readonly name: string; readonly password: string },
): Promise<void> {
  await page.getByRole("button", { name: "Create account" }).click();
  await page.getByLabel("Name").fill(values.name);
  await page.getByLabel("Email").fill(values.email);
  await page.getByLabel("Password").fill(values.password);
  await page.getByRole("button", { name: "Create private workspace" }).click();
  await expect(page.getByText(/Check your email for a one-hour verification link/)).toBeVisible({
    timeout: 30_000,
  });

  const database = new Client({ connectionString: databaseUrl });
  await database.connect();
  try {
    const result = await database.query(
      'UPDATE auth."user" SET "emailVerified" = true, "updatedAt" = now() WHERE "email" = $1',
      [values.email],
    );
    expect(result.rowCount).toBe(1);
  } finally {
    await database.end();
  }

  await page.getByRole("button", { name: "Sign in" }).click();
  await page.getByLabel("Email").fill(values.email);
  await page.getByLabel("Password").fill(values.password);
  await page.getByRole("button", { name: "Open workspace" }).click();
}
