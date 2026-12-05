import { expect, test } from "@playwright/test";

test("a handler opens a claim from the queue", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("row")).toHaveCount(26);
  await page.getByRole("link", { name: "CLM-1002" }).click();
  await expect(page.getByText("Northwind Airlines").first()).toBeVisible();
  await page.getByRole("link", { name: "Instructions" }).click();
  await expect(page.getByText("Order of work")).toBeVisible();
});
