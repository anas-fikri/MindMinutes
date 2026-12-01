import { readFileSync } from "node:fs";
import { expect, test } from "@playwright/test";
import { bothThemes } from "./helpers";

test.skip(!!process.env.VITE_ENGINE_URL, "skenario ini memakai mock engine (VITE_ENGINE_URL kosong)");

async function toWizard(page: import("@playwright/test").Page) {
  await page.goto("/#/privasi");
  // Mode demo: Rina sudah punya sidik suara → hapus dulu supaya alur pendaftaran pertama bisa diuji
  await page.getByRole("button", { name: "Hapus permanen" }).click();
  await page.getByRole("dialog").getByLabel("Ketik HAPUS untuk melanjutkan", { exact: true }).fill("HAPUS");
  await page.getByRole("dialog").getByRole("button", { name: "Hapus permanen" }).click();
  await expect(page.getByTestId("vp-status")).toHaveText(/^Tidak aktif/);
  await page.getByRole("link", { name: "Rekam sidik suara" }).click();
  await expect(page).toHaveURL(/#\/privasi\/sidik-suara$/);
}

test("wizard sidik suara: penjelasan → persetujuan setara → cek mikrofon → baca 20+ dtk → aktif", async ({ page }) => {
  test.setTimeout(120_000);
  await toWizard(page);
  await expect(page.getByText("Langkah 1 dari 5")).toBeVisible();
  await expect(page.getByRole("heading", { level: 1, name: "Kenali suara saya (opsional)" })).toBeFocused();
  await expect(page.getByText("Rekamannya tidak disimpan")).toBeVisible();
  await bothThemes(page, "wizard penjelasan");
  await page.getByRole("button", { name: "Lanjut" }).click();

  await expect(page.getByRole("heading", { level: 1, name: "Persetujuan sidik suara" })).toBeFocused();
  await expect(page.getByText("Pemberitahuan versi v1.2")).toBeVisible();
  const agree = page.getByRole("button", { name: "Setuju & lanjut" });
  const decline = page.locator(".voice-choices").getByRole("button", { name: "Tidak sekarang" });
  await expect(agree).toHaveClass(/mm-btn--secondary/);
  await expect(decline).toHaveClass(/mm-btn--secondary/); // bobot visual setara
  await bothThemes(page, "wizard persetujuan");
  await agree.click();

  await expect(page.getByRole("heading", { level: 1, name: "Cek mikrofon" })).toBeVisible();
  const meter = page.getByRole("meter", { name: "Level mikrofon" });
  await expect.poll(async () => Number(await meter.getAttribute("aria-valuenow")), { timeout: 10_000 }).toBeGreaterThan(-60);
  await page.getByRole("button", { name: "Ukur keheningan (3 detik)" }).click();
  await expect(page.getByRole("status").filter({ hasText: /Diam sebentar/ })).toBeVisible();
  await expect(page.getByRole("button", { name: "Lanjut" })).toBeVisible({ timeout: 10_000 });
  await bothThemes(page, "wizard cek mikrofon");
  await page.getByRole("button", { name: "Lanjut" }).click();

  await expect(page.getByRole("heading", { level: 1, name: "Baca teks berikut" })).toBeVisible();
  await expect(page.locator("blockquote.reading")).toContainText("manifest");
  await page.getByRole("button", { name: "Mulai membaca" }).click();
  const finish = page.getByRole("button", { name: "Selesai" });
  await expect(finish).toBeDisabled();
  await expect(page.getByText("Tombol Selesai aktif setelah 20 detik.")).toBeVisible();
  await bothThemes(page, "wizard merekam");
  await expect(finish).toBeEnabled({ timeout: 30_000 });
  await finish.click();

  await expect(page.getByRole("heading", { level: 1, name: /Sidik suara aktif/ })).toBeVisible({ timeout: 15_000 });
  await expect(page.getByText("Rekaman tadi sudah dibuang.")).toBeVisible();
  await bothThemes(page, "wizard selesai");
  const dl = page.waitForEvent("download");
  await page.getByRole("button", { name: "Unduh tanda terima persetujuan" }).click();
  const receipt = JSON.parse(readFileSync(await (await dl).path(), "utf8"));
  expect(receipt.purpose).toBe("voiceprint");
  await page.getByRole("button", { name: "Kembali ke Privasi Saya" }).click();
  await expect(page.getByTestId("vp-status")).toHaveText(/^Aktif sejak /);
  await expect(page.locator('.consent-list li[data-purpose="voiceprint"] .mm-status')).toHaveText("Setuju");
});

test("wizard: 'Tidak sekarang' di setiap langkah, 'Ulangi' membuang rekaman", async ({ page }) => {
  test.setTimeout(60_000);
  await toWizard(page);
  await page.getByRole("button", { name: "Tidak sekarang" }).click();
  await expect(page).toHaveURL(/#\/privasi$/);
  await expect(page.getByTestId("vp-status")).toHaveText(/^Tidak aktif/); // tidak ada yang berubah

  await page.getByRole("link", { name: "Rekam sidik suara" }).click();
  await page.getByRole("button", { name: "Lanjut" }).click();
  await page.getByRole("button", { name: "Setuju & lanjut" }).click();
  await page.getByRole("button", { name: "Ukur keheningan (3 detik)" }).click();
  await page.getByRole("button", { name: "Lanjut" }).click({ timeout: 10_000 });
  await page.getByRole("button", { name: "Mulai membaca" }).click();
  await expect(page.getByTestId("voice-timer")).toHaveText(/^[1-9]\d? dari 30 detik$/, { timeout: 5000 });
  await page.getByRole("button", { name: "Ulangi" }).click();
  await expect(page.getByRole("button", { name: "Mulai membaca" })).toBeVisible();
  await expect(page.getByTestId("voice-timer")).toHaveText("0 dari 30 detik");
  await page.getByRole("button", { name: "Tidak sekarang" }).click();
  await expect(page).toHaveURL(/#\/privasi$/);
  await expect(page.getByTestId("vp-status")).toHaveText(/^Tidak aktif/); // rekaman yang diulang tidak terkirim
});
