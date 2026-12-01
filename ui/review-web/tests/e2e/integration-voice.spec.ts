import { expect, test } from "@playwright/test";
import { OUTBOX, register } from "./outbox";

/**
 * Wizard sidik suara ↔ engine sungguhan dengan SUARA MANUSIA: file WAV (LibriVox-Indonesia) diputar sebagai mikrofon
 * Chromium → MediaRecorder (opus) → engine (PyAV) → pemeriksa kualitas → WeSpeaker → vault terenkripsi.
 * File: 8 dtk hening lalu ucapan. MM_E2E_VOICE_EXPECT = ok | multiple_voices (sesuai isi file).
 *   engine: MM_WESPEAKER_ONNX=…/wespeaker_resnet34_LM.onnx MM_MAIL=file, seed-demo --review-sample
 *   MM_E2E_VOICE=1 MM_E2E_VOICE_WAV=…/one_reader.wav MM_E2E_VOICE_EXPECT=ok MM_E2E_OUTBOX=$MM_DATA_DIR/outbox \
 *     VITE_ENGINE_URL=http://localhost:8077 npx playwright test integration-voice --trace off
 */
const EXPECT = process.env.MM_E2E_VOICE_EXPECT ?? "ok";
test.skip(!process.env.MM_E2E_VOICE || !process.env.MM_E2E_VOICE_WAV || !OUTBOX || !process.env.VITE_ENGINE_URL,
  "butuh engine + model WeSpeaker + WAV suara (MM_E2E_VOICE=1, MM_E2E_VOICE_WAV, MM_E2E_OUTBOX, VITE_ENGINE_URL)");

test(`sidik suara dari suara manusia via browser → ${EXPECT}`, async ({ browser }) => {
  test.setTimeout(150_000);
  const andi = await register(browser, "andi@mindminutes.example", "Andi Pratama", "kopi-susu-gula-aren");
  await andi.getByRole("link", { name: "Privasi Saya" }).click();
  await expect(andi.getByTestId("vp-status")).toHaveText(/^Tidak aktif/);
  await andi.getByRole("link", { name: "Rekam sidik suara" }).click();
  await andi.getByRole("button", { name: "Lanjut" }).click();
  await andi.getByRole("button", { name: "Setuju & lanjut" }).click(); // mikrofon dibuka → file mulai diputar (8 dtk hening)
  await andi.getByRole("button", { name: "Ukur keheningan (3 detik)" }).click();
  await expect(andi.getByRole("status").filter({ hasText: "Ruangan cukup tenang." })).toBeVisible({ timeout: 10_000 });
  await andi.getByRole("button", { name: "Lanjut" }).click();
  await andi.getByRole("button", { name: "Mulai membaca" }).click(); // rekam 30 dtk (berhenti otomatis)
  await expect(andi.getByText("Suara jelas").or(andi.getByRole("meter"))).toBeVisible();

  if (EXPECT === "ok") {
    await expect(andi.getByRole("heading", { level: 1, name: /Sidik suara aktif/ })).toBeVisible({ timeout: 90_000 });
    await expect(andi.getByText(/\d+ detik ucapan dipakai/)).toBeVisible();
    await andi.getByRole("button", { name: "Kembali ke Privasi Saya" }).click();
    await expect(andi.getByTestId("vp-status")).toHaveText(/^Aktif sejak /);
    await expect(andi.locator('.consent-list li[data-purpose="voiceprint"] .mm-status')).toHaveText("Setuju");
    await andi.getByRole("button", { name: "Tampilkan riwayat" }).click();
    await expect(andi.getByTestId("access-log")).toContainText("Membuat sidik suara");
  } else {
    const alert = andi.getByRole("alert");
    await expect(alert).toHaveAttribute("data-reason", EXPECT, { timeout: 90_000 });
    await expect(alert).toContainText("lebih dari satu suara");
    await andi.getByRole("button", { name: "Tidak sekarang" }).click();
    await expect(andi.getByTestId("vp-status")).toHaveText(/^Tidak aktif/);
  }
});
