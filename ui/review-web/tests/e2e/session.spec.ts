import { expect, test } from "@playwright/test";
import { bothThemes } from "./helpers";

test.skip(!!process.env.VITE_ENGINE_URL, "skenario ini memakai mock engine (VITE_ENGINE_URL kosong)");

const MIN = 60_000;

test("sesi: catatan tersimpan otomatis, peringatan 5 menit, tetap masuk, habis → masuk lagi ke halaman yang sama", async ({ page }) => {
  await page.clock.install();
  await page.goto("/#/review/m-ops-kemarin");
  const notes = page.getByRole("textbox", { name: "Catatan tambahan" });
  await notes.fill("Vendor armada dihubungi Senin pagi.");
  await page.clock.runFor(3000); // jeda simpan otomatis, tanpa blur
  await expect(page.getByTestId("notes-saved")).toContainText("Tersimpan otomatis");
  await page.getByRole("button", { name: "Rapat saya" }).click();
  await page.getByRole("button", { name: "Buka review" }).click();
  await expect(notes).toHaveValue("Vendor armada dihubungi Senin pagi.");

  // Diam 56 menit → peringatan; "Tetap masuk" memperpanjang.
  await page.clock.fastForward(56 * MIN);
  const dlg = page.getByRole("dialog", { name: "Sesi akan berakhir" });
  await expect(dlg).toBeVisible();
  await expect(dlg.locator(".session-timer")).toHaveText(/^[0-4]:\d\d$/);
  await expect(dlg).toContainText("Anda keluar otomatis dalam sekitar");
  await bothThemes(page, "peringatan sesi");
  await dlg.getByRole("button", { name: "Tetap masuk" }).click();
  await expect(dlg).toBeHidden();

  // Diam lagi sampai habis → layar masuk dengan pesan; setelah masuk kembali ke review yang sama.
  await page.clock.fastForward(56 * MIN);
  await expect(dlg).toBeVisible();
  await page.clock.fastForward(5 * MIN);
  await expect(page.getByRole("heading", { level: 1, name: "Masuk ke MindMinutes" })).toBeVisible();
  await expect(page.getByRole("alert")).toHaveText("Sesi Anda berakhir. Masuk lagi untuk kembali ke halaman tadi.");
  await expect(page).toHaveURL(/#\/review\/m-ops-kemarin$/);
  await page.getByLabel("Email kantor", { exact: true }).fill("rina@mindminutes.example");
  await page.getByLabel("Kata sandi", { exact: true }).fill("kopi-tubruk-rapat-pagi");
  await page.getByRole("button", { name: "Masuk", exact: true }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Rapat Operasional Hub Surabaya (kemarin)" })).toBeVisible();
  await expect(notes).toHaveValue("Vendor armada dihubungi Senin pagi.");
});

test("keluar di tengah jeda simpan otomatis: ketikan tetap tersimpan", async ({ page }) => {
  await page.goto("/#/review/m-ops-kemarin");
  const notes = page.getByRole("textbox", { name: "Catatan tambahan" });
  await notes.fill("Ditulis tepat sebelum keluar.");
  await page.getByRole("button", { name: "Keluar" }).click(); // < 2,5 dtk setelah mengetik, tanpa blur ke tempat lain dulu
  await expect(page.getByRole("heading", { level: 1, name: "Masuk ke MindMinutes" })).toBeVisible();
  await page.getByLabel("Email kantor", { exact: true }).fill("rina@mindminutes.example");
  await page.getByLabel("Kata sandi", { exact: true }).fill("kopi-tubruk-rapat-pagi");
  await page.getByRole("button", { name: "Masuk", exact: true }).click();
  await expect(notes).toHaveValue("Ditulis tepat sebelum keluar.");
});
