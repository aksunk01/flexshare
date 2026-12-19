import { test, expect } from "@playwright/test";

const TEST_PASSWORD = "FlexShareTest123!";

test("log in as a seeded account, see balance, create a request, see it in browse", async ({ page }) => {
  await page.goto("/login");
  await page.getByLabel("Email").fill("jordan@example.test");
  await page.getByLabel("Password").fill(TEST_PASSWORD);
  await page.getByRole("button", { name: "Log in" }).click();

  await expect(page).toHaveURL(/dashboard/);
  await expect(page.getByRole("main").getByText("$264.75")).toBeVisible();

  await page.goto("/requests/new");
  const title = `E2E smoke test request ${Date.now()}`;
  await page.getByLabel("Title").fill(title);
  await page.getByLabel("Max price ($)").fill("5.00");
  await page.getByRole("button", { name: "Create request" }).click();

  await page.goto("/requests");
  await expect(page.getByText(title)).toBeVisible();
});
