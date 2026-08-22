import { expect, type Page } from "@playwright/test";

const emailSinkPort = process.env.RESOLVELAB_E2E_EMAIL_SINK_PORT ?? "8200";

export async function createVerifiedAccount(
  page: Page,
  values: { readonly email: string; readonly name: string; readonly password: string },
): Promise<void> {
  await page.getByRole("button", { name: "Create account" }).click();
  await page.getByLabel("Name").fill(values.name);
  await page.getByLabel("Email").fill(values.email);
  await page.getByLabel("Password").fill(values.password);
  await page.getByRole("button", { name: "Create private workspace" }).click();
  await expect(page.getByText(/Enter the six-digit code we sent/)).toBeVisible({
    timeout: 30_000,
  });

  const response = await fetch(
    `http://127.0.0.1:${emailSinkPort}/otp?email=${encodeURIComponent(values.email)}`,
  );
  expect(response.ok).toBe(true);
  const delivered = (await response.json()) as { readonly otp: string };
  expect(delivered.otp).toMatch(/^\d{6}$/u);

  const invalidOtp = String((Number(delivered.otp) + 1) % 1_000_000).padStart(6, "0");
  await page.getByLabel("Six-digit code").fill(invalidOtp);
  await page.getByRole("button", { name: "Verify email" }).click();
  await expect(page.getByText("That code was not recognized.", { exact: false })).toBeVisible();

  await page.getByLabel("Six-digit code").fill(delivered.otp);
  await page.getByRole("button", { name: "Verify email" }).click();
  await expect(page.getByText("Email verified.", { exact: false })).toBeVisible();

  await page.getByLabel("Email").fill(values.email);
  await page.getByLabel("Password").fill(values.password);
  await page.getByRole("button", { name: "Open workspace" }).click();
}
