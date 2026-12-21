import { test, expect } from "@playwright/test";

const TEST_PASSWORD = "FlexShareTest123!";

test("log in as a seeded account, see balance, build a cart order, publish a request, see it in browse", async ({ page }) => {
  await page.goto("/login");
  await page.getByLabel("Email").fill("jordan@example.test");
  await page.getByLabel("Password").fill(TEST_PASSWORD);
  await page.getByRole("button", { name: "Log in" }).click();

  await expect(page).toHaveURL(/dashboard/);
  await expect(page.getByRole("main").getByText("$264.75")).toBeVisible();

  await page.goto("/requests/new");
  await page.getByRole("heading", { name: "Global Eats" }).click();

  await expect(page).toHaveURL(/requests\/new\/.+/);
  // "BYO Burrito Bowl" requires a Proteins choice, so adding it opens the customize dialog.
  await page.getByRole("button", { name: "Add BYO Burrito Bowl" }).click();
  await page.getByText("No meat", { exact: true }).click();
  await page.getByRole("button", { name: /Add to cart/ }).click();

  await page.getByRole("button", { name: "Review order" }).click();
  await expect(page).toHaveURL(/checkout/);

  await page.getByLabel(/Amount you'll pay the seller/).fill("8.00");
  await page.getByRole("button", { name: "Publish request" }).click();

  await expect(page).toHaveURL(/requests\/[0-9a-f-]+$/);
  await expect(page.getByRole("heading", { name: "BYO Burrito Bowl from Global Eats" })).toBeVisible();

  await page.goto("/requests");
  await expect(page.getByText(/BYO Burrito Bowl/).first()).toBeVisible();
});
