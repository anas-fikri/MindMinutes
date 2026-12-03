import { expect, test, type Page } from "@playwright/test";

/**
 * Tahan gangguan perekam ↔ engine sungguhan (T-erkr):
 * - tablet di-reload di tengah rapat lalu Mulai lagi → rekaman dilanjutkan dari nextSeq, tidak ada potongan terbuang;
 * - sinyal selesai gagal (engine tak terjangkau) lalu aplikasi dibuka ulang → selesai terkirim sendiri.
 * Jalankan seperti integration.spec.ts, pada engine dengan data demo segar.
 */
const ENGINE = process.env.MM_ENGINE_URL;
const TOKEN = process.env.MM_DEVICE_TOKEN;
test.skip(!ENGINE || !TOKEN || !process.env.VITE_ENGINE_URL, "butuh engine sungguhan (MM_ENGINE_URL, MM_DEVICE_TOKEN, VITE_ENGINE_URL)");

async function consentAll(page: Page) {
  await page.getByRole("button", { name: "Buka check-in" }).first().click();
  if (await page.getByRole("button", { name: "Mulai rekam" }).isEnabled()) return;
  await page.getByRole("button", { name: /QR persetujuan tamu/ }).click();
  const url = (await page.getByText(/^Tautan: /).textContent())!.replace("Tautan: ", "").trim();
  const guest = await page.context().newPage();
  await guest.goto(url);
  await guest.getByRole("button", { name: "Setuju direkam" }).click();
  await expect(guest.getByText(/Persetujuan Anda tercatat/)).toBeVisible();
  await guest.close();
  await page.getByRole("button", { name: "Tutup" }).click();
  await expect(page.getByTestId("consent-summary")).toHaveText(/6 dari 6 setuju/, { timeout: 10_000 });
}

test("reload di tengah rapat + sinyal selesai gagal → tidak ada potongan hilang, selesai terkirim setelah dibuka ulang", async ({ page, context, request }) => {
  test.setTimeout(120_000);
  await context.addInitScript((t) => localStorage.setItem("mm.deviceToken", t), TOKEN!);
  const headers = { Authorization: `Bearer ${TOKEN}` };
  const status = async () => (await (await request.get(`${ENGINE}/v1/meetings/m-ops/status`, { headers })).json()) as
    { status: string; recordingStatus: string | null; chunksReceived: number; totalChunks: number | null };

  await page.goto("/");
  await consentAll(page);
  await page.getByRole("button", { name: "Mulai rekam" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Merekam" }).first()).toBeVisible();
  await expect.poll(async () => (await status()).chunksReceived, { timeout: 20_000 }).toBeGreaterThanOrEqual(2);

  // Tablet di-reload di tengah rapat (mis. browser crash), operator membuka rapat dan menekan Mulai lagi.
  await page.reload();
  await consentAll(page);
  await page.getByRole("button", { name: "Mulai rekam" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Merekam" }).first()).toBeVisible();
  const before = (await status()).chunksReceived;
  await expect.poll(async () => (await status()).chunksReceived, { timeout: 20_000 }).toBeGreaterThanOrEqual(before + 2);

  // Engine tak terjangkau tepat saat rapat selesai: sinyal selesai gagal.
  await page.route("**/finish", (r) => r.abort("connectionrefused"));
  await page.getByRole("button", { name: "Selesai" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Selesai" }).click();
  await expect.poll(async () => (await status()).recordingStatus, { timeout: 10_000 }).toBe("recording");
  await page.waitForTimeout(1500);
  expect((await status()).recordingStatus).toBe("recording");

  // Aplikasi ditutup dan dibuka lagi setelah engine pulih: selesai terkirim sendiri dari penyimpanan perangkat.
  await page.unroute("**/finish");
  await page.reload();
  await expect.poll(async () => (await status()).status, { timeout: 30_000 }).toBe("processing");
  const st = await status();
  expect(st.totalChunks).toBeGreaterThanOrEqual(4);
  expect(st.chunksReceived).toBe(st.totalChunks); // potongan setelah reload tidak menimpa potongan awal
});
