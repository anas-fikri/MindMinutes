import { expect, test, type Page } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

test.skip(!!process.env.VITE_ENGINE_URL, "skenario ini memakai mock engine (VITE_ENGINE_URL kosong)");

async function expectNoA11yViolations(page: Page, label: string) {
  type AxePage = ConstructorParameters<typeof AxeBuilder>[0]["page"];
  const res = await new AxeBuilder({ page: page as unknown as AxePage }).withTags(["wcag2a", "wcag2aa", "wcag21aa", "wcag22aa"]).analyze();
  const serious = res.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
  expect(serious.map((v) => `${label}: ${v.id} (${v.nodes.length}) ${v.help} → ${v.nodes.map((n) => n.target.join(" ")).slice(0, 3).join(" | ")}`)).toEqual([]);
}
/** Ganti tema lalu tunggu transisi CSS selesai — axe tidak boleh mengukur warna perantara. */
async function setTheme(page: Page, colorScheme: "light" | "dark") {
  await page.emulateMedia({ colorScheme });
  await page.evaluate(() => Promise.all(document.getAnimations().map((a) => a.finished.catch(() => undefined))));
}
async function bothThemes(page: Page, label: string) {
  await expectNoA11yViolations(page, `${label} (terang)`);
  await setTheme(page, "dark");
  await expectNoA11yViolations(page, `${label} (gelap)`);
  await setTheme(page, "light");
}
const blur = (page: Page) => page.evaluate(() => (document.activeElement as HTMLElement | null)?.blur());

test("review → terbit → notulen (D-006: manusia memutuskan, PIC wajib, cek di server)", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByText("Mode demo, data contoh")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Rapat saya" })).toBeVisible();
  await expect(page.getByText(/\d+ hal perlu dicek/)).toBeVisible();
  await bothThemes(page, "daftar rapat");
  await page.getByRole("button", { name: "Buka review" }).click();

  // Kondisi awal: antrean berisi, terbit terkunci
  const progress = page.getByTestId("queue-progress");
  await expect(progress).toHaveText(/^0 dari \d+ selesai$/);
  const total = Number((await progress.textContent())!.match(/dari (\d+)/)![1]);
  expect(total).toBe(9);
  const publishBtn = page.getByRole("button", { name: "Terbitkan notulen" });
  await expect(publishBtn).toBeDisabled();
  await expect(page.locator(".mm-checklist li[data-ok=false]")).toHaveCount(2);
  // Koreksi glosarium terlihat + bisa ditelusuri ke teks asli
  await expect(page.locator("#seg-s1 .mm-word--fixed")).toHaveAttribute("title", "Dikoreksi glosarium dari “lain hol”");
  // Saran nama bergaya saran, bukan fakta
  await expect(page.getByRole("button", { name: /^Saran: Andi Pratama, saran dari sebutan nama/ })).toBeVisible();
  await bothThemes(page, "layar review");

  // Keyboard: J/K memindah fokus antrean
  await blur(page);
  await page.keyboard.press("j");
  await expect(page.locator(".mm-queue li[aria-current=true]")).toContainText("Budi Santoso");
  await page.keyboard.press("k");
  await expect(page.locator(".mm-queue li[aria-current=true]")).toContainText("Andi Pratama");

  // Enter = aksi utama: konfirmasi tugas Andi (PIC sudah ada)
  await page.keyboard.press("Enter");
  await expect(page.locator("#cand-c1 .mm-status")).toHaveText("Dikonfirmasi");
  await expect(progress).toHaveText(`1 dari ${total} selesai`);

  // Tugas Budi: kosongkan PIC → konfirmasi ditolak di UI → pilih lagi → konfirmasi
  const c3 = page.locator("#cand-c3");
  await c3.getByRole("combobox").selectOption("");
  await c3.getByRole("button", { name: "Konfirmasi" }).click();
  await expect(c3.getByRole("alert")).toHaveText("Pilih PIC dulu sebelum mengonfirmasi tugas.");
  await c3.getByRole("combobox").selectOption("p-budi");
  await c3.getByRole("button", { name: "Konfirmasi" }).click();
  await expect(c3.locator(".mm-status")).toHaveText("Dikonfirmasi");

  // Keputusan: konfirmasi yang ditandai & "final"; abaikan "Setuju." dari pembicara tak dikenal
  await page.locator("#cand-c2").getByRole("button", { name: "Konfirmasi" }).click();
  await page.locator("#cand-c4").getByRole("button", { name: "Abaikan" }).click();
  await expect(page.getByText("Diabaikan (1)")).toBeVisible();
  await page.locator("#cand-c5").getByRole("button", { name: "Konfirmasi" }).click();
  await expect(publishBtn).toBeEnabled();

  // Pembicara tak dikenal: beri nama sekali → berlaku untuk seluruh cluster, tidak membuat sidik suara
  await page.getByRole("button", { name: /^Pembicara 1, belum dikenali/ }).click();
  const dlg = page.getByRole("dialog", { name: "Siapa pembicara ini?" });
  await expect(dlg).toContainText("Tidak membuat sidik suara");
  await bothThemes(page, "dialog nama");
  await dlg.getByLabel(/Tamu 1 \(vendor armada\)/).check();
  await dlg.getByRole("button", { name: "Simpan nama" }).click();
  await expect(page.locator("#seg-s5").getByRole("button", { name: /^Tamu 1 \(vendor armada\), dikonfirmasi manual/ })).toBeVisible();

  // Saran nama → konfirmasi via Enter dari antrean
  await page.locator(".queue-btn", { hasText: "Saran nama: Andi Pratama" }).click();
  await blur(page);
  await page.keyboard.press("Enter");
  await page.getByRole("dialog").getByLabel("Andi Pratama").check();
  await page.getByRole("dialog").getByRole("button", { name: "Simpan nama" }).click();
  await expect(page.locator("#seg-s2").getByRole("button", { name: /^Andi Pratama, dikonfirmasi manual/ })).toBeVisible();

  // Edit teks transkrip → tercatat sebagai koreksi manual
  await page.getByRole("button", { name: "Edit teks 00:00:13" }).click();
  await page.getByRole("textbox", { name: "Edit teks" }).fill("Iya, POD yang pending di Rungkut juga perlu dicek hari ini.");
  await page.getByRole("button", { name: "Simpan", exact: true }).click();
  await expect(page.locator("#seg-s3")).toContainText("Diedit notulis");

  // Putar audio sumber (potongan, bukan unduh seluruh rekaman)
  await page.getByRole("button", { name: "Putar dari 00:00:17" }).click();
  await expect(page.getByLabel("Pemutar audio sumber")).toBeVisible();

  // Tambah tugas manual + catatan
  await page.getByRole("button", { name: "Tambah tugas" }).click();
  await page.getByRole("textbox", { name: "Tambah tugas" }).fill("Sari menyiapkan draf kontrak vendor armada.");
  await page.getByRole("button", { name: "Tambah", exact: true }).click();
  await expect(publishBtn).toBeDisabled(); // tugas baru belum punya PIC → gerbang terbit menutup lagi
  const fresh = page.locator("article.mm-card", { hasText: "Sari menyiapkan draf kontrak" });
  await fresh.getByRole("combobox").selectOption("p-sari");
  await fresh.locator('input[type="date"]').fill("2026-12-04");
  await fresh.getByRole("button", { name: "Konfirmasi" }).click();
  await page.getByRole("textbox", { name: "Catatan tambahan" }).fill("Vendor armada hadir sebagai tamu.");
  await page.getByRole("heading", { name: "Draf notulen" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Tersimpan" })).toBeVisible();

  // Terbitkan: konfirmasi eksplisit
  await expect(publishBtn).toBeEnabled();
  await publishBtn.click();
  const confirm = page.getByRole("dialog", { name: "Terbitkan notulen?" });
  await expect(confirm).toContainText("5 peserta hadir");
  await confirm.getByRole("button", { name: "Terbitkan", exact: true }).click();

  // Notulen terbit (snapshot)
  await expect(page).toHaveURL(/#\/minutes\/m-ops-kemarin$/);
  await expect(page.getByRole("status").filter({ hasText: "Notulen terbit (versi 1)" })).toBeVisible();
  const mom = page.locator("article.minutes");
  await expect(mom.getByRole("heading", { level: 1 })).toHaveText("Rapat Operasional Hub Surabaya (kemarin)");
  await expect(mom.locator("ol li")).toHaveCount(2);
  await expect(mom.locator("ol")).not.toContainText("Setuju.");
  await expect(mom.locator("tbody tr")).toHaveCount(3);
  await expect(mom.locator("tbody")).toContainText("Andi Pratama");
  await expect(mom.locator("tbody")).toContainText("Sari Dewi");
  await expect(mom).toContainText("Vendor armada hadir sebagai tamu.");
  await bothThemes(page, "notulen terbit");

  // Draf terkunci setelah terbit
  await page.evaluate(() => { location.hash = "#/review/m-ops-kemarin"; });
  await expect(page.getByText("Notulen sudah terbit. Draf terkunci.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Konfirmasi", exact: true })).toHaveCount(0);
  await expect(page.getByRole("combobox").first()).toBeDisabled();
  await expect(page.getByRole("button", { name: "Terbitkan notulen" })).toHaveCount(0);

  // Daftar: kedua rapat kini terbit
  await page.getByRole("button", { name: "Rapat saya" }).click();
  await expect(page.getByRole("button", { name: "Buka review" })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Lihat notulen" })).toHaveCount(2);

  // Koreksi setelah terbit: versi baru, catatan koreksi wajib, riwayat versi terlihat
  await page.evaluate(() => { location.hash = "#/minutes/m-ops-kemarin"; });
  await expect(page.getByText("Mode demo: unduh PDF/DOCX tersedia bila terhubung ke engine.")).toBeVisible();
  await page.getByRole("button", { name: "Koreksi notulen" }).click();
  const reopen = page.getByRole("dialog", { name: "Buka notulen untuk dikoreksi?" });
  await expect(reopen).toContainText("Peserta tetap melihat versi 1 sampai Anda menerbitkan versi 2");
  await reopen.getByRole("button", { name: "Buka untuk koreksi" }).click();
  await expect(page).toHaveURL(/#\/review\/m-ops-kemarin$/);
  await expect(page.getByTestId("correction-banner")).toContainText("Koreksi untuk versi 1");
  await page.getByRole("textbox", { name: "Catatan tambahan" }).fill("Vendor armada hadir sebagai tamu. Evaluasi armada Kamis.");
  await page.getByRole("button", { name: "Terbitkan notulen" }).click();
  const v2 = page.getByRole("dialog", { name: "Terbitkan versi 2?" });
  const v2btn = v2.getByRole("button", { name: "Terbitkan", exact: true });
  await expect(v2btn).toBeDisabled();
  await v2.getByLabel("Catatan koreksi", { exact: true }).fill("Jadwal evaluasi armada ditambahkan.");
  await bothThemes(page, "dialog terbit koreksi");
  await v2btn.click();
  await expect(page).toHaveURL(/#\/minutes\/m-ops-kemarin$/);
  await expect(page.getByTestId("correction-note")).toHaveText("Koreksi dari versi 1: Jadwal evaluasi armada ditambahkan.");
  await expect(mom).toContainText("Evaluasi armada Kamis.");
  await expect(page.getByTestId("versions").locator("li")).toHaveCount(2);
  await bothThemes(page, "notulen versi 2 + riwayat");
  await page.getByRole("button", { name: "Lihat versi 1" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Anda melihat versi 1; versi terbaru 2." })).toBeVisible();
  await expect(mom).not.toContainText("Evaluasi armada Kamis.");
  await expect(page.getByRole("button", { name: "Koreksi notulen" })).toHaveCount(0); // hanya dari versi terbaru
});

test("notulen lama (catatan manual) bisa dibuka; layar sempit tidak menggulir horizontal", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await page.getByRole("button", { name: "Lihat notulen" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Review SLA Pengiriman (minggu lalu)");
  await expect(page.locator("tbody")).toContainText("Sari Dewi");
  await page.goto("/#/review/m-ops-kemarin");
  await expect(page.getByTestId("queue-progress")).toBeVisible();
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(overflow).toBeLessThanOrEqual(0);
  await expectNoA11yViolations(page, "review (ponsel)");
});
