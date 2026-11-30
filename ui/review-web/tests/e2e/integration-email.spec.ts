import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { expect, test, type Browser, type Page } from "@playwright/test";

/**
 * Integrasi browser ↔ engine sungguhan dengan masuk/daftar EMAIL (D-009) + konsol Admin & DPO (D-010). Tanpa SSO.
 * Mengubah data: pakai engine yang baru di-seed. Email dev ditulis ke DATA_DIR/outbox (MM_MAIL=file).
 *   mm-engine seed-demo --review-sample
 *   mm-engine grant-role --person u-rina --role admin
 *   mm-engine grant-role --person u-sari --role dpo
 *   uvicorn mindminutes_engine.api:create_app --factory --port 8077
 *   MM_E2E_EMAIL=1 MM_E2E_OUTBOX=$MM_DATA_DIR/outbox VITE_ENGINE_URL=http://localhost:8077 npx playwright test integration-email --trace off
 */
const OUTBOX = process.env.MM_E2E_OUTBOX ?? "";
test.skip(!process.env.MM_E2E_EMAIL || !OUTBOX || !process.env.VITE_ENGINE_URL, "butuh engine sungguhan (MM_E2E_EMAIL=1, MM_E2E_OUTBOX, VITE_ENGINE_URL)");

/** Kode 6 digit terbaru untuk alamat ini dari outbox engine (seperti membuka email). */
function latestCode(to: string): string | null {
  let files: string[] = [];
  try { files = readdirSync(OUTBOX).filter((f) => f.endsWith(".eml")).sort().reverse(); } catch { return null; }
  for (const f of files) {
    const raw = readFileSync(join(OUTBOX, f), "utf8");
    if (raw.split(/\r?\n/).includes(`To: ${to}`)) return /^Subject: .*?(\d{6})\r?$/m.exec(raw)?.[1] ?? null;
  }
  return null;
}
const mailCount = () => { try { return readdirSync(OUTBOX).filter((f) => f.endsWith(".eml")).length; } catch { return 0; } };

async function codeFor(to: string, before: number) {
  let code: string | null = null;
  await expect.poll(() => (code = mailCount() > before ? latestCode(to) : null), { timeout: 10_000 }).not.toBeNull();
  return code!;
}

async function register(browser: Browser, email: string, name: string, password: string): Promise<Page> {
  const page = await (await browser.newContext({ acceptDownloads: true })).newPage();
  await page.goto("/");
  await page.getByRole("tab", { name: "Daftar" }).click();
  await page.getByLabel("Email kantor", { exact: true }).fill(email);
  const before = mailCount();
  await page.getByRole("button", { name: "Kirim kode" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Masukkan kode dari email" })).toBeVisible();
  await page.getByLabel("Kode dari email", { exact: true }).fill(await codeFor(email, before));
  await page.getByLabel("Nama lengkap", { exact: true }).fill(name);
  await page.getByLabel("Kata sandi", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Buat akun" }).click();
  await expect(page.getByRole("heading", { name: "Rapat saya" })).toBeVisible();
  return page;
}

test("email: daftar (domain + kode) → Admin → DSR → DPO → jawaban → reset sandi → pendaftaran ditutup", async ({ browser }) => {
  // --- Rina (ada di direktori, peran admin) daftar → terikat ke data direktori ---
  const rina = await register(browser, "rina@mindminutes.example", "Diabaikan", "kopi-tubruk-rapat-pagi");
  await expect(rina.getByText("Rina Wulandari").first()).toBeVisible();
  const nav = rina.getByRole("navigation", { name: "Navigasi utama" });
  await expect(nav.getByRole("link", { name: "Admin" })).toBeVisible();
  await expect(nav.getByRole("link", { name: "DPO" })).toHaveCount(0);
  const sess = (await rina.context().cookies()).find((c) => c.name === "__Host-mm_session");
  expect(sess?.httpOnly && sess?.secure && sess?.sameSite === "Strict").toBe(true);
  expect((await rina.request.get("/v1/dpo/audit")).status()).toBe(403); // pemisahan tugas: admin tidak membaca audit

  // Admin: domain + perangkat sekali tampil + cabut
  await nav.getByRole("link", { name: "Admin" }).click();
  await rina.getByRole("link", { name: "Domain & pendaftaran" }).click();
  await rina.getByLabel("Tambah domain", { exact: true }).fill("cabang.mindminutes.example");
  await rina.getByRole("button", { name: "Tambah" }).click();
  await expect(rina.getByRole("list", { name: "Domain yang diizinkan" })).toContainText("cabang.mindminutes.example");
  await rina.getByRole("link", { name: "Perangkat ruangan" }).click();
  await rina.getByLabel("Nama perangkat", { exact: true }).fill("Tablet uji e2e");
  await rina.getByRole("button", { name: "Pasangkan perangkat" }).click();
  const token = (await rina.getByTestId("one-time-secret").locator("code").textContent())!.trim();
  expect(token).toMatch(/^mmd_/);
  await rina.getByRole("button", { name: "Sudah saya simpan" }).click();
  const tablet = { headers: { Authorization: `Bearer ${token}` } };
  expect((await rina.request.get("/v1/rooms/room-merapi-3/meetings", tablet)).status()).toBe(200);
  await rina.getByTestId("devices-table").locator("tr", { hasText: "Tablet uji e2e" }).getByRole("button", { name: "Cabut" }).click();
  await rina.getByRole("dialog").getByLabel("Ketik HAPUS untuk melanjutkan", { exact: true }).fill("HAPUS");
  await rina.getByRole("dialog").getByRole("button", { name: "Cabut" }).click();
  await expect(rina.getByTestId("devices-table").locator("tr", { hasText: "Tablet uji e2e" }).locator(".mm-status")).toHaveText("Dicabut");
  expect((await rina.request.get("/v1/rooms/room-merapi-3/meetings", tablet)).status()).toBe(401);

  // --- Budi: domain luar ditolak, lalu daftar & ajukan permintaan hapus data ---
  const probe = await (await browser.newContext()).newPage();
  await probe.goto("/");
  await probe.getByRole("tab", { name: "Daftar" }).click();
  await probe.getByLabel("Email kantor", { exact: true }).fill("budi@gmail.com");
  const n0 = mailCount();
  await probe.getByRole("button", { name: "Kirim kode" }).click();
  await expect(probe.getByRole("alert")).toContainText("Gunakan email kantor @cabang.mindminutes.example, @mindminutes.example");
  expect(mailCount()).toBe(n0); // tidak ada email ke domain luar
  const budi = await register(browser, "budi@mindminutes.example", "Budi Santoso", "teh-melati-sore-hari");
  await budi.getByRole("link", { name: "Privasi Saya" }).click();
  await budi.getByLabel("Rapat terkait (opsional)", { exact: true }).selectOption({ label: "Rapat Operasional Hub Surabaya (kemarin)" });
  await budi.getByLabel("Keterangan", { exact: true }).fill("Mohon hapus ucapan saya dari rekaman rapat kemarin.");
  await budi.getByRole("button", { name: "Kirim permintaan" }).click();
  await expect(budi.getByTestId("dsr-list").locator("li").first()).toContainText("Menunggu");

  // --- Sari (DPO) menjawab dalam tenggat ---
  const sari = await register(browser, "sari@mindminutes.example", "Sari Dewi", "nasi-uduk-pagi-hari");
  await sari.getByRole("navigation", { name: "Navigasi utama" }).getByRole("link", { name: "DPO" }).click();
  const row = sari.getByTestId("dsr-queue").locator("tbody > tr[data-id]", { hasText: "Budi Santoso" });
  await expect(row.locator(".mm-sla")).toHaveText(/Sisa 7[12] jam/);
  await row.getByRole("button", { name: "Buka" }).click();
  await sari.locator(".dsr-detail").getByLabel("Jawaban untuk pemohon", { exact: true }).fill("Ucapan Anda di menit 13 sudah dihapus dari transkrip.");
  await sari.locator(".dsr-detail").getByRole("button", { name: "Selesai", exact: true }).click();
  await expect(sari.getByTestId("dpo-stats").locator(".mm-stat").nth(2)).toContainText("0Menunggu");
  await sari.getByRole("link", { name: "Log audit" }).click();
  await sari.getByLabel("Aksi", { exact: true }).selectOption("auth.registered");
  await expect(sari.getByTestId("audit-table").locator("tbody tr")).toHaveCount(3);
  await sari.getByRole("button", { name: "Periksa integritas" }).click();
  await expect(sari.getByRole("status").filter({ hasText: /Rantai audit utuh/ })).toBeVisible();

  await budi.reload();
  const req = budi.getByTestId("dsr-list").locator("li").first();
  await expect(req).toContainText("Selesai");
  await expect(req).toContainText("Ucapan Anda di menit 13 sudah dihapus");

  // --- Lupa sandi Budi: sesi lama dicabut, sandi baru berlaku ---
  const fp = await (await browser.newContext()).newPage();
  await fp.goto("/");
  await fp.getByRole("button", { name: "Lupa kata sandi?" }).click();
  await fp.getByLabel("Email kantor", { exact: true }).fill("budi@mindminutes.example");
  const n1 = mailCount();
  await fp.getByRole("button", { name: "Kirim kode" }).click();
  await fp.getByLabel("Kode dari email", { exact: true }).fill(await codeFor("budi@mindminutes.example", n1));
  await fp.getByLabel("Kata sandi baru", { exact: true }).fill("gado-gado-siang-hari");
  await fp.getByRole("button", { name: "Simpan kata sandi baru" }).click();
  await expect(fp.getByRole("status")).toContainText("Kata sandi sudah diganti");
  expect((await budi.request.get("/v1/review/me")).status()).toBe(401);
  await fp.getByLabel("Email kantor", { exact: true }).fill("budi@mindminutes.example");
  await fp.getByLabel("Kata sandi", { exact: true }).fill("teh-melati-sore-hari");
  await fp.getByRole("button", { name: "Masuk", exact: true }).click();
  await expect(fp.getByRole("alert")).toHaveText("Email atau kata sandi salah.");
  await fp.getByLabel("Kata sandi", { exact: true }).fill("gado-gado-siang-hari");
  await fp.getByRole("button", { name: "Masuk", exact: true }).click();
  await expect(fp.getByText("Budi Santoso").first()).toBeVisible();

  // --- Admin menutup pendaftaran → tab Daftar hilang ---
  await rina.getByRole("link", { name: "Domain & pendaftaran" }).click();
  await rina.getByLabel("Ditutup", { exact: true }).check();
  await expect(rina.getByRole("status").filter({ hasText: "Tersimpan." })).toBeVisible();
  const closed = await (await browser.newContext()).newPage();
  await closed.goto("/");
  await expect(closed.getByRole("tab", { name: "Masuk" })).toBeVisible();
  await expect(closed.getByRole("tab", { name: "Daftar" })).toHaveCount(0);

  await rina.getByRole("button", { name: "Keluar" }).click();
  await expect(rina.getByRole("heading", { level: 1, name: "Masuk ke MindMinutes" })).toBeVisible();
});
