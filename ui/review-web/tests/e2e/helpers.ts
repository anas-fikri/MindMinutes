import { expect, type Page } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

export async function axe(page: Page, label: string) {
  // Tunggu transisi CSS (mis. tombol disabled → aktif) selesai: axe tidak boleh mengukur warna perantara.
  await page.evaluate(() => Promise.all(document.getAnimations().map((a) => a.finished.catch(() => undefined))));
  type AxePage = ConstructorParameters<typeof AxeBuilder>[0]["page"];
  const res = await new AxeBuilder({ page: page as unknown as AxePage }).withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"]).analyze();
  const serious = res.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
  expect(serious.map((v) => `${label}: ${v.id} (${v.nodes.length}) ${v.help} → ${v.nodes.map((n) => n.target.join(" ")).slice(0, 3).join(" | ")}`)).toEqual([]);
}
export async function setTheme(page: Page, colorScheme: "light" | "dark") {
  await page.emulateMedia({ colorScheme });
  await page.evaluate(() => Promise.all(document.getAnimations().map((a) => a.finished.catch(() => undefined))));
}
export async function bothThemes(page: Page, label: string) {
  await axe(page, `${label} (terang)`);
  await setTheme(page, "dark");
  await axe(page, `${label} (gelap)`);
  await setTheme(page, "light");
}
