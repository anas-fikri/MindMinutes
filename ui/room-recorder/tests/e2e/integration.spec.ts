import { expect, test } from "@playwright/test";

/**
 * Integrasi perekam ↔ engine sungguhan (bukan mock).
 * Jalankan: engine di MM_ENGINE_URL dengan data demo + token perangkat di MM_DEVICE_TOKEN, lalu
 *   VITE_ENGINE_URL=$MM_ENGINE_URL npx playwright test integration --trace off
 */
const ENGINE = process.env.MM_ENGINE_URL;
const TOKEN = process.env.MM_DEVICE_TOKEN;
test.skip(!ENGINE || !TOKEN || !process.env.VITE_ENGINE_URL, "butuh engine sungguhan (MM_ENGINE_URL, MM_DEVICE_TOKEN, VITE_ENGINE_URL)");

test("perekam ↔ engine: QR tamu asli, consent gate, unggah potongan webm, finish", async ({ page, context, request }) => {
  await context.addInitScript((t) => localStorage.setItem("mm.deviceToken", t), TOKEN!);
  await page.goto("/");
  await expect(page.getByText("Mode demo · engine tiruan")).toHaveCount(0);
  await page.getByRole("button", { name: "Buka check-in" }).first().click();
  await expect(page.getByTestId("consent-summary")).toHaveText(/5 dari 6 setuju · 1 belum/);
  await expect(page.getByRole("button", { name: "Mulai rekam" })).toBeDisabled();

  // Tamu memindai QR → halaman persetujuan publik engine
  await page.getByRole("button", { name: /QR persetujuan tamu/ }).click();
  const linkText = await page.getByText(/^Tautan: /).textContent();
  const url = linkText!.replace("Tautan: ", "").trim();
  expect(url).toMatch(/\/s\/[A-Z2-9]{6}$/);
  const guest = await context.newPage();
  await guest.goto(url);
  await expect(guest.getByRole("heading", { name: "Rapat ini akan direkam untuk notulen" })).toBeVisible();
  await guest.getByRole("button", { name: "Setuju direkam" }).click();
  await expect(guest.getByText(/Persetujuan Anda tercatat/)).toBeVisible();
  await guest.close();
  await page.getByRole("button", { name: "Tutup" }).click();

  // Perekam menangkap persetujuan lewat polling engine
  await expect(page.getByTestId("consent-summary")).toHaveText(/6 dari 6 setuju/, { timeout: 10_000 });
  await page.getByRole("button", { name: "Mulai rekam" }).click();
  await expect(page.getByRole("status").filter({ hasText: "Merekam" }).first()).toBeVisible();
  await page.waitForTimeout(3000);
  await page.keyboard.press("k");
  await page.waitForTimeout(8000);
  await page.getByRole("button", { name: "Selesai" }).click();
  await page.getByRole("dialog").getByRole("button", { name: "Selesai" }).click();
  await expect(page.getByTestId("upload-status")).toHaveText(/Semua rekaman sudah diunggah/, { timeout: 20_000 });

  // Engine: semua potongan diterima & job antre
  const headers = { Authorization: `Bearer ${TOKEN}` };
  await expect.poll(async () => (await (await request.get(`${ENGINE}/v1/meetings/m-ops/status`, { headers })).json()).totalChunks, { timeout: 15_000 }).toBeGreaterThan(1);
  const st = await (await request.get(`${ENGINE}/v1/meetings/m-ops/status`, { headers })).json();
  expect(st.status).toBe("processing");
  expect(st.chunksReceived).toBe(st.totalChunks);
});
