import { readFileSync } from "node:fs";
import { expect, test, type Page } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

test.skip(!!process.env.VITE_ENGINE_URL, "skenario ini memakai mock engine (VITE_ENGINE_URL kosong)");

async function axe(page: Page, label: string) {
  type AxePage = ConstructorParameters<typeof AxeBuilder>[0]["page"];
  const res = await new AxeBuilder({ page: page as unknown as AxePage }).withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"]).analyze();
  const serious = res.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
  expect(serious.map((v) => `${label}: ${v.id} (${v.nodes.length}) ${v.help} → ${v.nodes.map((n) => n.target.join(" ")).slice(0, 3).join(" | ")}`)).toEqual([]);
}
async function setTheme(page: Page, colorScheme: "light" | "dark") {
  await page.emulateMedia({ colorScheme });
  await page.evaluate(() => Promise.all(document.getAnimations().map((a) => a.finished.catch(() => undefined))));
}
async function bothThemes(page: Page, label: string) {
  await axe(page, `${label} (terang)`);
  await setTheme(page, "dark");
  await axe(page, `${label} (gelap)`);
  await setTheme(page, "light");
}

test("Privasi Saya: jeda, tarik persetujuan, bukan saya, unduh, permintaan DPO, riwayat, hapus sidik suara", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("navigation", { name: "Navigasi utama" }).getByRole("link", { name: "Privasi Saya" }).click();
  await expect(page).toHaveURL(/#\/privasi$/);
  await expect(page.getByRole("heading", { level: 1, name: "Privasi Saya" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Privasi Saya" })).toHaveAttribute("aria-current", "page");
  await expect(page.getByText("Diproses di server internal perusahaan")).toBeVisible();
  await bothThemes(page, "privasi saya");

  // 1. Sidik suara: jeda ≠ hapus
  const vp = page.getByTestId("vp-status");
  await expect(vp).toHaveText(/^Aktif sejak /);
  await page.getByRole("button", { name: "Jeda identifikasi" }).click();
  await expect(vp).toHaveText(/^Dijeda/);
  await page.getByRole("button", { name: "Lanjutkan identifikasi" }).click();
  await expect(vp).toHaveText(/^Aktif sejak /);

  // 2. Persetujuan: beri lalu tarik (semudah memberi), dengan konfirmasi yang menjelaskan akibatnya
  const ai = page.locator('.consent-list li[data-purpose="local_ai_summary"]');
  await expect(ai.locator(".mm-status")).toHaveText("Belum memutuskan");
  await ai.getByRole("button", { name: "Berikan persetujuan" }).click();
  await expect(ai.locator(".mm-status")).toHaveText("Setuju");
  const rec = page.locator('.consent-list li[data-purpose="recording"]');
  await rec.getByRole("button", { name: "Tarik persetujuan" }).click();
  const dlg = page.getByRole("dialog", { name: "Tarik persetujuan rekaman rapat?" });
  await expect(dlg).toContainText("Catatan Manual kecuali Anda setuju per rapat");
  await bothThemes(page, "dialog tarik persetujuan");
  await dlg.getByRole("button", { name: "Tarik persetujuan" }).click();
  await expect(rec.locator(".mm-status")).toHaveText("Tidak setuju / ditarik");
  await expect(rec.getByRole("button", { name: "Berikan persetujuan" })).toBeVisible();

  // Tanda terima persetujuan (Ps. 24)
  await page.getByText(/^Riwayat persetujuan/).click();
  const dlReceipt = page.waitForEvent("download");
  await page.getByRole("button", { name: /^Tanda terima/ }).first().click();
  const receipt = JSON.parse(readFileSync(await (await dlReceipt).path(), "utf8"));
  expect(receipt.format).toBe("mindminutes.consent-receipt.v1");

  // 3. Ucapan atas nama saya → "Ini bukan saya"
  const meet = page.getByTestId("my-meetings").locator(":scope > li", { hasText: "Rapat Operasional Hub Surabaya (kemarin)" }).first();
  await expect(meet).toContainText("3 ucapan atas nama Anda");
  await meet.getByRole("button", { name: "Lihat ucapan saya" }).click();
  await expect(meet.locator(".my-segs li")).toHaveCount(3);
  await meet.locator(".my-segs li").first().getByRole("button", { name: "Ini bukan saya" }).click();
  await expect(meet.locator(".my-segs li")).toHaveCount(2);
  await expect(meet).toContainText("2 ucapan atas nama Anda");
  await expect(meet).toContainText("1 dilaporkan “bukan saya”");

  // 4. Unduh data saya
  const dl = page.waitForEvent("download");
  await page.getByRole("button", { name: "Unduh JSON" }).click();
  const file = await dl;
  expect(file.suggestedFilename()).toBe("data-saya-u-rina.json");
  const data = JSON.parse(readFileSync(await file.path(), "utf8"));
  expect(data.format).toBe("mindminutes.export.v1");
  expect(data.voiceprint.note).toContain("tidak diekspor");

  // 5. Permintaan ke DPO dengan tenggat SLA
  const submit = page.getByRole("button", { name: "Kirim permintaan" });
  await page.getByLabel("Keterangan").fill("pendek");
  await expect(submit).toBeDisabled();
  await page.getByLabel("Jenis permintaan").selectOption("erasure");
  await page.getByLabel("Rapat terkait (opsional)").selectOption({ label: "Rapat Operasional Hub Surabaya (kemarin)" });
  await page.getByLabel("Keterangan").fill("Mohon hapus ucapan saya pada menit ke-13 dari rekaman.");
  await submit.click();
  const req = page.getByTestId("dsr-list").locator("li").first();
  await expect(req).toContainText("Hapus data rapat");
  await expect(req).toContainText("Menunggu");
  await expect(req).toContainText(/sisa 7[12] jam/);

  // 6. Riwayat akses (dari audit)
  await page.getByRole("button", { name: "Tampilkan riwayat" }).click();
  const log = page.getByTestId("access-log");
  await expect(log).toContainText("Mengajukan permintaan");
  await expect(log).toContainText("Mengunduh salinan data");
  await expect(log).toContainText("Menarik persetujuan");

  // Hapus permanen sidik suara
  await page.getByRole("button", { name: "Hapus permanen" }).click();
  const del = page.getByRole("dialog", { name: "Hapus sidik suara secara permanen?" });
  await bothThemes(page, "dialog hapus sidik suara");
  await expect(del.getByRole("button", { name: "Hapus permanen" })).toBeDisabled(); // DestructiveConfirm: ketik HAPUS dulu
  await del.getByLabel("Ketik HAPUS untuk melanjutkan").fill("hapus");
  await del.getByRole("button", { name: "Hapus permanen" }).click();
  await expect(vp).toHaveText(/^Tidak aktif/);
  await expect(page.locator('.consent-list li[data-purpose="voiceprint"] .mm-status')).toHaveText("Tidak setuju / ditarik");
  await bothThemes(page, "privasi saya setelah perubahan");
});

test("Privasi Saya di ponsel: tanpa gulir horizontal", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/#/privasi");
  await expect(page.getByRole("heading", { level: 1, name: "Privasi Saya" })).toBeVisible();
  await page.getByRole("button", { name: "Tampilkan riwayat" }).click();
  await page.getByText(/^Riwayat persetujuan/).click();
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(overflow).toBeLessThanOrEqual(0);
  await axe(page, "privasi (ponsel)");
});
