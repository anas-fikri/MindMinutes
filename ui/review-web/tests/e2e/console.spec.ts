import { expect, test } from "@playwright/test";
import { axe, bothThemes } from "./helpers";

test.skip(!!process.env.VITE_ENGINE_URL, "skenario ini memakai mock engine (VITE_ENGINE_URL kosong)");

test("Konsol DPO: SLA, antrean, jawaban wajib, permintaan dari Privasi Saya, log audit", async ({ page }) => {
  await page.goto("/");
  const nav = page.getByRole("navigation", { name: "Navigasi utama" });
  await expect(nav.getByRole("link", { name: "DPO" })).toBeVisible();
  // Rina mengajukan permintaan dari Privasi Saya → muncul di antrean DPO
  await nav.getByRole("link", { name: "Privasi Saya" }).click();
  await page.getByLabel("Keterangan", { exact: true }).fill("Mohon batasi pemakaian rekaman rapat SLA untuk pelatihan.");
  await page.getByLabel("Jenis permintaan", { exact: true }).selectOption("restriction");
  await page.getByRole("button", { name: "Kirim permintaan" }).click();
  await expect(page.getByTestId("dsr-list")).toContainText("Batasi pemrosesan");

  await nav.getByRole("link", { name: "DPO" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Konsol DPO" })).toBeVisible();
  const stats = page.getByTestId("dpo-stats");
  await expect(stats.locator(".mm-stat").nth(0)).toContainText("1Terlambat");
  await expect(stats.locator(".mm-stat").nth(0)).toHaveAttribute("data-tone", "danger");
  await expect(stats.locator(".mm-stat").nth(1)).toContainText("1≤24 jam");
  const rows = page.getByTestId("dsr-queue").locator("tbody > tr[data-id]");
  await expect(rows.first()).toContainText("Budi Santoso");
  await expect(rows.first().locator(".mm-sla")).toHaveText(/Terlambat [45] jam/);
  await expect(rows.nth(1).locator(".mm-sla")).toHaveText(/Sisa 1[78] jam/);
  await expect(page.getByTestId("dsr-queue")).toContainText("Rina Wulandari");
  await bothThemes(page, "antrean DSR");

  await rows.first().getByRole("button", { name: "Buka" }).click();
  const detail = page.locator(".dsr-detail");
  const done = detail.getByRole("button", { name: "Selesai", exact: true });
  await expect(done).toBeDisabled();                   // jawaban wajib
  await detail.getByLabel("Jawaban untuk pemohon", { exact: true }).fill("Ucapan menit 13 sudah dihapus dari transkrip dan audio.");
  await axe(page, "detail DSR");
  await done.click();
  await expect(page.getByRole("status").filter({ hasText: "Permintaan diperbarui." })).toBeVisible();
  await expect(page.getByTestId("dsr-queue")).not.toContainText("Budi Santoso");
  await expect(stats.locator(".mm-stat").nth(0)).toContainText("0Terlambat");
  await page.getByRole("group", { name: "Tampilkan" }).getByRole("button", { name: "Selesai" }).click();
  await expect(page.getByTestId("dsr-queue")).toContainText("Budi Santoso");

  await page.getByRole("link", { name: "Log audit" }).click();
  await expect(page).toHaveURL(/#\/dpo\/audit$/);
  const audit = page.getByTestId("audit-table").locator("tbody tr");
  await expect(audit).toHaveCount(25);
  await page.getByRole("button", { name: "Muat lebih banyak" }).click();
  await expect(audit).toHaveCount(50);
  await page.getByLabel("Aksi", { exact: true }).selectOption("dsr.updated");
  await expect(audit.first()).toContainText("dsr:dsr-a1");
  await page.getByRole("button", { name: "Periksa integritas" }).click();
  await expect(page.getByRole("status").filter({ hasText: /Rantai audit utuh/ })).toBeVisible();
  await bothThemes(page, "log audit");
});

test("Konsol Admin: peran + admin terakhir, domain, perangkat sekali tampil + cabut, glosarium, retensi", async ({ page }) => {
  await page.goto("/#/admin");
  await expect(page.getByRole("heading", { level: 1, name: "Konsol Admin" })).toBeVisible();
  const users = page.getByTestId("users-table");
  const rina = users.locator('tr[data-id="u-rina"]');
  await expect(rina.getByRole("checkbox", { name: "Admin" })).toBeChecked();
  await rina.getByRole("checkbox", { name: "Admin" }).click(); // server menolak → checkbox kembali tercentang
  await expect(page.getByRole("status").filter({ hasText: "Harus ada minimal satu admin." })).toBeVisible();
  await expect(rina.getByRole("checkbox", { name: "Admin" })).toBeChecked();
  await expect(rina.getByRole("button", { name: "Nonaktifkan" })).toHaveCount(0); // tidak bisa menonaktifkan diri sendiri
  const andi = users.locator('tr[data-id="u-andi"]');
  await andi.getByRole("button", { name: "Nonaktifkan" }).click();
  await expect(andi.locator(".mm-status")).toHaveText("Nonaktif");
  await page.getByLabel("Nama", { exact: true }).fill("Tamu Luar");
  await page.getByLabel("Email", { exact: true }).fill("tamu@gmail.com");
  await page.getByRole("button", { name: "Tambah" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Domain email belum diizinkan." })).toBeVisible();
  await bothThemes(page, "admin pengguna");

  await page.getByRole("link", { name: "Domain & pendaftaran" }).click();
  await page.getByLabel("Tambah domain", { exact: true }).fill("*.evil.example");
  await page.getByRole("button", { name: "Tambah" }).click();
  await expect(page.getByRole("alert")).toContainText("Format domain tidak valid");
  await page.getByLabel("Tambah domain", { exact: true }).fill("cabang.mindminutes.example");
  await page.getByRole("button", { name: "Tambah" }).click();
  const chips = page.getByRole("list", { name: "Domain yang diizinkan" });
  await expect(chips).toContainText("cabang.mindminutes.example");
  await page.getByRole("button", { name: "Hapus domain cabang.mindminutes.example" }).click();
  await expect(chips).not.toContainText("cabang.mindminutes.example");
  await page.getByLabel("Hanya yang sudah ada di direktori", { exact: true }).check();
  await expect(page.getByLabel("Hanya yang sudah ada di direktori", { exact: true })).toBeChecked();
  await bothThemes(page, "admin domain");

  await page.getByRole("link", { name: "Perangkat ruangan" }).click();
  await page.getByLabel("Ruangan", { exact: true }).selectOption({ label: "Ruang Bromo · Lt. 2" });
  await page.getByLabel("Nama perangkat", { exact: true }).fill("Tablet Bromo");
  await page.getByRole("button", { name: "Pasangkan perangkat" }).click();
  const secret = page.getByRole("dialog", { name: "Token perangkat Tablet Bromo" });
  await expect(secret).toContainText("hanya ditampilkan sekali");
  await expect(secret.getByTestId("one-time-secret").locator("code")).toHaveText(/^mmd_demo_[0-9a-f]{48}$/);
  await bothThemes(page, "token sekali tampil");
  await page.keyboard.press("Escape");
  await expect(secret).toBeVisible(); // tidak bisa ditutup tanpa konfirmasi
  await secret.getByRole("button", { name: "Sudah saya simpan" }).click();
  const row = page.getByTestId("devices-table").locator("tr", { hasText: "Tablet Bromo" });
  await expect(row.locator(".mm-status")).toHaveText("Aktif");
  await expect(page.getByTestId("devices-table")).not.toContainText("mmd_");
  await row.getByRole("button", { name: "Cabut" }).click();
  const dlg = page.getByRole("dialog", { name: "Cabut perangkat Tablet Bromo?" });
  await expect(dlg.getByRole("button", { name: "Cabut" })).toBeDisabled();
  await dlg.getByLabel("Ketik HAPUS untuk melanjutkan", { exact: true }).fill("HAPUS");
  await dlg.getByRole("button", { name: "Cabut" }).click();
  await expect(row.locator(".mm-status")).toHaveText("Dicabut");

  await page.getByRole("link", { name: "Glosarium" }).click();
  await page.getByLabel("Istilah", { exact: true }).fill("cross-dock");
  await page.getByLabel("Varian ucapan (pisahkan koma)", { exact: true }).fill("Kros Dok, krosdok");
  await page.getByLabel("Bahasa", { exact: true }).selectOption("en");
  await page.getByRole("button", { name: "Tambah" }).click();
  const g = page.getByTestId("glossary-table").locator("tr", { hasText: "cross-dock" });
  await expect(g).toContainText("kros dok, krosdok");
  await g.getByRole("button", { name: "Hapus istilah cross-dock" }).click();
  await expect(page.getByTestId("glossary-table")).not.toContainText("cross-dock");

  await page.getByRole("link", { name: "Retensi" }).click();
  await expect(page.locator("dl.kv")).toContainText("dihapus otomatis 30 hari setelah rapat");
  await bothThemes(page, "admin retensi");
});

test("Konsol di ponsel: tanpa gulir horizontal", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  for (const h of ["#/admin", "#/admin/domain", "#/dpo", "#/dpo/audit"]) {
    await page.goto(`/${h}`);
    await expect(page.locator("h1")).toBeVisible();
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    expect(overflow, h).toBeLessThanOrEqual(0);
  }
  await axe(page, "audit (ponsel)");
});
