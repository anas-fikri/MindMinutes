import { expect, test } from "@playwright/test";

/**
 * Integrasi web review ↔ engine sungguhan (bukan mock). Mengubah data: jalankan pada engine yang baru di-seed.
 *   mm-engine seed-demo --review-sample
 *   mm-engine issue-user-token --person u-rina   → MM_USER_TOKEN (notulis/organizer)
 *   mm-engine issue-user-token --person u-budi   → MM_PEER_TOKEN (peserta biasa)
 *   MM_CORS_ORIGINS=http://localhost:4174 uvicorn mindminutes_engine.api:create_app --factory --port 8077
 *   VITE_ENGINE_URL=http://localhost:8077 MM_ENGINE_URL=http://localhost:8077 MM_USER_TOKEN=… MM_PEER_TOKEN=… npx playwright test integration --trace off
 */
const ENGINE = process.env.MM_ENGINE_URL;
const TOKEN = process.env.MM_USER_TOKEN;
const PEER = process.env.MM_PEER_TOKEN;
test.skip(!ENGINE || !TOKEN || !PEER || !process.env.VITE_ENGINE_URL, "butuh engine sungguhan (MM_ENGINE_URL, MM_USER_TOKEN, MM_PEER_TOKEN, VITE_ENGINE_URL)");

const MID = "m-ops-kemarin";

test("web review ↔ engine: login token, review, audio sumber, terbit, ACL & draf terkunci", async ({ page, request }) => {
  const api = (path: string, token: string) => request.get(`${ENGINE}/v1/review${path}`, { headers: { Authorization: `Bearer ${token}` } });

  // ACL sebelum terbit: draf hanya untuk organizer; peserta biasa belum boleh melihat notulen
  expect((await api(`/meetings/${MID}`, PEER!)).status()).toBe(403);
  expect((await api(`/meetings/${MID}/minutes`, PEER!)).status()).toBe(404);

  // Login: token salah ditolak, token benar diterima
  await page.goto("/");
  await expect(page.getByText("Mode demo · data contoh")).toHaveCount(0);
  await page.getByLabel("Token pengguna").fill("mmu_salah");
  await page.getByRole("button", { name: "Masuk" }).click();
  await expect(page.getByRole("alert")).toHaveText("Token tidak valid atau dicabut.");
  await page.getByLabel("Token pengguna").fill(TOKEN!);
  await page.getByRole("button", { name: "Masuk" }).click();
  await expect(page.getByText("Rina Wulandari").first()).toBeVisible();
  await expect(page.getByText("5 hal perlu dicek")).toBeVisible();
  await page.getByRole("button", { name: "Buka review" }).click();

  // Data dari mesin aturan engine (tanpa AI generatif)
  await expect(page.getByTestId("queue-progress")).toHaveText("0 dari 9 selesai");
  const publishBtn = page.getByRole("button", { name: "Terbitkan notulen" });
  await expect(publishBtn).toBeDisabled();
  await expect(page.locator(".mm-word--fixed").first()).toHaveAttribute("title", "Dikoreksi glosarium dari “lain hol”");

  // Audio sumber: potongan WAV didekripsi engine, hanya untuk organizer
  const audioResp = page.waitForResponse((r) => r.url().includes(`/meetings/${MID}/audio`));
  await page.getByRole("button", { name: "Putar dari 00:00:07" }).click();
  const ar = await audioResp;
  expect(ar.status()).toBe(200);
  expect(ar.headers()["content-type"]).toContain("audio/wav");
  await expect(page.getByLabel("Pemutar audio sumber")).toHaveAttribute("src", /^blob:/);

  // Tugas: PIC dari aturan → konfirmasi
  const card = (text: string) => page.locator("article.mm-card", { hasText: text });
  await card("Nanti saya follow up").filter({ hasText: "Tugas" }).getByRole("button", { name: "Konfirmasi", exact: true }).click();
  await card("tolong cek empat belas POD").getByRole("button", { name: "Konfirmasi", exact: true }).click();
  // Keputusan: konfirmasi yang ditandai & "final", abaikan "Setuju." dari pembicara tak dikenal
  await card("Ditandai").getByRole("button", { name: "Konfirmasi", exact: true }).click();
  await card("Biaya tambahan armada").getByRole("button", { name: "Konfirmasi", exact: true }).click();
  await card("Setuju.").getByRole("button", { name: "Abaikan" }).click();
  await expect(page.getByText("Diabaikan (1)")).toBeVisible();
  // Pembicara tak dikenal → tamu (sekali untuk seluruh cluster)
  await page.getByRole("button", { name: /^Pembicara 1, belum dikenali/ }).click();
  await page.getByRole("dialog").getByLabel(/Tamu 1 \(vendor armada\)/).check();
  await page.getByRole("dialog").getByRole("button", { name: "Simpan nama" }).click();
  await expect(page.getByRole("button", { name: /^Tamu 1 \(vendor armada\), dikonfirmasi manual/ })).toBeVisible();

  // Cek terbit dihitung server
  await expect(publishBtn).toBeEnabled();
  await publishBtn.click();
  await page.getByRole("dialog", { name: "Terbitkan notulen?" }).getByRole("button", { name: "Terbitkan", exact: true }).click();
  await expect(page).toHaveURL(new RegExp(`#/minutes/${MID}$`));
  const mom = page.locator("article.minutes");
  await expect(mom).toContainText("versi 1");
  await expect(mom.locator("ol li")).toHaveCount(2);
  await expect(mom.locator("tbody tr")).toHaveCount(2);
  await expect(mom.locator("tbody")).toContainText("Andi Pratama");
  await expect(mom.locator("tbody")).toContainText("Budi Santoso");

  // Setelah terbit: peserta boleh membaca notulen (snapshot), draf tetap tertutup untuknya, dan draf terkunci untuk organizer
  const peerMom = await api(`/meetings/${MID}/minutes`, PEER!);
  expect(peerMom.status()).toBe(200);
  expect((await peerMom.json()).snapshot.actions).toHaveLength(2);
  expect((await api(`/meetings/${MID}/transcript`, PEER!)).status()).toBe(403);
  const segs = await (await api(`/meetings/${MID}/transcript`, TOKEN!)).json();
  const locked = await request.patch(`${ENGINE}/v1/review/segments/${segs[0].id}`, { headers: { Authorization: `Bearer ${TOKEN}` }, data: { text: "ubah setelah terbit" } });
  expect(locked.status()).toBe(409);
});
