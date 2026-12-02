import { expect, test, type Page } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

test.skip(!!process.env.VITE_ENGINE_URL, "skenario ini memakai mock engine (VITE_ENGINE_URL kosong)");

async function expectNoA11yViolations(page: Page, label: string) {
  // @axe-core/playwright membawa tipe playwright-core versi lain: cast di batas ini saja.
  type AxePage = ConstructorParameters<typeof AxeBuilder>[0]["page"];
  // Tunggu transisi CSS (mis. sesudah ganti tema) selesai: axe tidak boleh mengukur warna perantara.
  // Denyut titik rekam berulang tanpa akhir, jadi hanya animasi yang punya ujung yang ditunggu.
  await page.evaluate(() => Promise.all(document.getAnimations()
    .filter((a) => a.effect?.getTiming().iterations !== Infinity)
    .map((a) => a.finished.catch(() => undefined))));
  const res = await new AxeBuilder({ page: page as unknown as AxePage }).withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"]).analyze();
  const serious = res.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
  expect(serious.map((v) => `${label}: ${v.id} (${v.nodes.length}) ${v.help}`)).toEqual([]);
}

test("rekam dengan tamu, tanda, peserta terlambat, lalu unggah (D-003, D-005, D-006)", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByText("Mode demo, engine tiruan")).toBeVisible();
  await page.getByRole("button", { name: "Buka check-in" }).first().click();

  // Check-in: tamu belum setuju → rekam terkunci
  await expect(page.getByTestId("consent-summary")).toHaveText(/5 dari 6 setuju, 1 belum/);
  const start = page.getByRole("button", { name: "Mulai rekam" });
  await expect(start).toBeDisabled();
  await expectNoA11yViolations(page, "check-in (terang)");
  await page.emulateMedia({ colorScheme: "dark" });
  await expectNoA11yViolations(page, "check-in (gelap)");
  await page.emulateMedia({ colorScheme: "light" });

  // Tamu setuju lewat QR (simulasi mode demo)
  await page.getByRole("button", { name: /QR persetujuan tamu/ }).click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await expect(page.getByRole("img", { name: /QR: https:\/\/mm\.local\/s\// })).toBeVisible();
  await page.getByRole("button", { name: /Simulasi: tamu memindai/ }).click();
  await expect(page.getByTestId("consent-summary")).toHaveText(/6 dari 6 setuju/);
  await expect(start).toBeEnabled();

  // Rekam
  await start.click();
  await expect(page.getByRole("status").filter({ hasText: "Merekam" }).first()).toBeVisible();
  await expect(page.getByTestId("timer")).not.toHaveText("00:00:00", { timeout: 5000 });

  // Tanda via pintasan & tombol
  await page.keyboard.press("k");
  await expect(page.getByText(/Keputusan ditandai/)).toBeVisible();
  await page.getByRole("button", { name: "Tandai Tugas" }).click();
  await expect(page.getByText(/2 tanda/)).toBeVisible();
  await expectNoA11yViolations(page, "perekam");

  // Peserta terlambat → jeda otomatis sampai setuju
  await page.getByRole("button", { name: "Peserta datang" }).click();
  await page.getByLabel("Nama tamu").fill("Tamu 2");
  await page.getByRole("button", { name: "Tambah", exact: true }).click();
  await expect(page.getByText("Dijeda: ada peserta baru")).toBeVisible();
  await expect(page.getByRole("button", { name: "Lanjutkan" })).toBeDisabled();
  await page.locator(".mm-banner").getByRole("button", { name: "Tamu 2" }).click();
  await page.getByRole("button", { name: /Simulasi: tamu memindai/ }).click();
  await expect(page.getByText("Semua peserta setuju. Rekaman bisa dilanjutkan.")).toBeVisible();
  await page.getByRole("button", { name: "Lanjutkan" }).click();
  await expect(page.getByRole("status").filter({ hasText: /^Merekam$/ }).first()).toBeVisible();

  // Tunggu ≥1 potongan 5 detik, lalu selesai
  await page.waitForTimeout(6000);
  await page.getByRole("button", { name: "Selesai" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Selesai" }).click();
  await expect(page.getByRole("heading", { name: "Rapat selesai" })).toBeVisible();
  await expect(page.getByText(/2 tanda/)).toBeVisible();
  await expect(page.getByTestId("upload-status")).toHaveText(/Semua rekaman sudah diunggah/, { timeout: 15000 });
});

test("ada yang tidak setuju → Catatan Manual tanpa rekaman", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Buka check-in" }).nth(1).click();
  await expect(page.getByTestId("consent-summary")).toHaveText(/2 dari 3 setuju, 1 belum/);
  await expect(page.getByRole("button", { name: "Mulai rekam" })).toBeDisabled();
  await expect(page.getByText("Belum setuju")).toBeVisible(); // penolak tidak diungkap
  await page.getByRole("button", { name: "Mulai Catatan Manual" }).click();

  await expect(page.getByText("Catatan manual, tanpa rekaman").first()).toBeVisible();
  await page.getByLabel("Catatan untuk tanda (opsional)").fill("SLA Jabodetabek naik ke 97%");
  await page.getByRole("button", { name: "Tandai Keputusan" }).click();
  await page.getByLabel("Catatan", { exact: true }).fill("Review SLA mingguan: on-time 95,2%.");
  await expectNoA11yViolations(page, "catatan manual");
  await page.getByRole("button", { name: "Simpan & selesai" }).click();
  await expect(page.getByText("Catatan manual, 1 tanda")).toBeVisible();
});
