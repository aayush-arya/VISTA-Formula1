import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

test("home page renders the component preview", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "VISTA" })).toBeVisible();
  await expect(page.getByText("Placeholder confidence")).toBeVisible();
});

for (const theme of ["dark", "light"]) {
  test(`no axe violations in ${theme} theme`, async ({ page }) => {
    await page.goto("/");
    await page.evaluate((t) => (document.documentElement.dataset.theme = t), theme);
    const results = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa"]).analyze();
    expect(results.violations).toEqual([]);
  });
}
