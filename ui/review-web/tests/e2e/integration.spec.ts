import { readFileSync } from "node:fs";
import { expect, test, type Browser, type Page } from "@playwright/test";

/**
 * Integrasi web review ↔ engine sungguhan ↔ IdP OIDC, lewat browser (bukan mock). Mengubah data: pakai engine yang baru di-seed.
 *   engine/.venv/bin/python engine/devtools/dev_idp.py --port 8090 --redirect http://localhost:4174/auth/callback
 *   mm-engine seed-demo --review-sample
 *   MM_OIDC_ISSUER=http://localhost:8090 MM_OIDC_CLIENT_ID=mindminutes-web MM_OIDC_CLIENT_SECRET=dev-secret \
 *     uvicorn mindminutes_engine.api:create_app --factory --port 8077
 *   MM_E2E_SSO=1 VITE_ENGINE_URL=http://localhost:8077 npx playwright test integration --trace off
 * Dengan Keycloak sungguhan (realm dari engine/devtools/keycloak_dev_realm.py), tambahkan:
 *   MM_E2E_IDP=keycloak MM_E2E_IDP_PASSWORD=<sandi yang dicetak keycloak_dev_realm.py>   (engine: MM_OIDC_ISSUER=http://localhost:8180/realms/mindminutes)
 * UI & API satu origin (proxy Vite preview → engine), sama seperti reverse proxy di produksi.
 */
test.skip(!process.env.MM_E2E_SSO || !process.env.VITE_ENGINE_URL, "butuh engine + dev IdP sungguhan (MM_E2E_SSO=1, VITE_ENGINE_URL)");

const MID = "m-ops-kemarin";
const KEYCLOAK = process.env.MM_E2E_IDP === "keycloak";
const KC_USER: Record<string, string> = { "Rina Wulandari": "rina", "Budi Santoso": "budi", "Orang Luar": "luar", "Akun Belum Verifikasi": "belumverif" };

async function ssoLogin(browser: Browser, who: string): Promise<Page> {
  const ctx = await browser.newContext({ acceptDownloads: true });
  const page = await ctx.newPage();
  await page.goto("/");
  await expect(page.getByLabel("Token pengguna")).toHaveCount(0); // token PoC mati bila SSO aktif
  await page.getByRole("button", { name: "Masuk dengan SSO perusahaan" }).click();
  if (KEYCLOAK) {
    // Form login Keycloak asli (kata sandi tidak pernah melewati MindMinutes)
    await expect(page).toHaveURL(/localhost:8180\/realms\/mindminutes\/protocol\/openid-connect\/auth\?/);
    await page.locator("#username").fill(KC_USER[who]!);
    await page.locator("#password").fill(process.env.MM_E2E_IDP_PASSWORD ?? "");
    await page.locator("#kc-login").click();
  } else {
    await expect(page.getByText("IdP TIRUAN untuk pengembangan")).toBeVisible();
    await page.getByRole("button", { name: new RegExp(`^${who} <`) }).click();
  }
  return page;
}

test("SSO → review & terbit (Rina) → Privasi Saya (Budi) → akun tak terdaftar → logout", async ({ browser }) => {
  // --- Rina (notulis) masuk lewat SSO ---
  const rina = await ssoLogin(browser, "Rina Wulandari");
  await expect(rina.getByRole("heading", { name: "Rapat saya" })).toBeVisible();
  await expect(rina.getByText("Rina Wulandari").first()).toBeVisible();
  const cookies = await rina.context().cookies();
  const sess = cookies.find((c) => c.name === "__Host-mm_session");
  expect(sess, "cookie sesi __Host-").toBeTruthy();
  expect(sess!.httpOnly && sess!.secure && sess!.sameSite === "Strict" && sess!.path === "/").toBe(true);
  expect(await rina.evaluate(() => document.cookie)).not.toContain("mm_session"); // tidak terbaca JavaScript

  // CSRF: request tulis tanpa header/Origin yang sah ditolak walau cookie sesi sah
  expect((await rina.request.patch("/v1/review/segments/x", { data: { text: "x" } })).status()).toBe(403);
  expect((await rina.request.patch("/v1/review/segments/x", { data: { text: "x" }, headers: { "X-Requested-With": "mindminutes" } })).status()).toBe(403);

  await rina.getByRole("button", { name: "Buka review" }).click();
  await expect(rina.getByTestId("queue-progress")).toHaveText("0 dari 9 selesai");
  await rina.getByRole("button", { name: "Putar dari 00:00:13" }).click();       // audio Budi diputar → tercatat di riwayat aksesnya
  await expect(rina.getByLabel("Pemutar audio sumber")).toHaveAttribute("src", /^blob:/);
  const card = (text: string) => rina.locator("article.mm-card", { hasText: text });
  await card("Nanti saya follow up").filter({ hasText: "Tugas" }).getByRole("button", { name: "Konfirmasi", exact: true }).click();
  await card("tolong cek empat belas POD").getByRole("button", { name: "Konfirmasi", exact: true }).click();
  await card("Ditandai").getByRole("button", { name: "Konfirmasi", exact: true }).click();
  await card("Biaya tambahan armada").getByRole("button", { name: "Konfirmasi", exact: true }).click();
  await card("Setuju.").getByRole("button", { name: "Abaikan" }).click();
  await rina.getByRole("button", { name: "Terbitkan notulen" }).click();
  await rina.getByRole("dialog").getByRole("button", { name: "Terbitkan", exact: true }).click();
  await expect(rina).toHaveURL(new RegExp(`#/minutes/${MID}$`));
  await expect(rina.locator("article.minutes")).toContainText("versi 1");
  // Unduh PDF & DOCX dari snapshot (tautan GET dengan cookie sesi), nama berkas dari engine
  for (const [label, ext, magic] of [["Unduh PDF (versi 1)", "pdf", "%PDF-"], ["Unduh DOCX (versi 1)", "docx", "PK"]] as const) {
    const dl = rina.waitForEvent("download");
    await rina.getByRole("link", { name: label }).click();
    const file = await dl;
    expect(file.suggestedFilename()).toBe(`notulen-rapat-operasional-hub-surabaya-kemarin-v1.${ext}`);
    expect(readFileSync((await file.path())!).subarray(0, magic.length).toString("latin1")).toBe(magic);
  }

  // --- Budi (peserta) masuk lewat SSO → Privasi Saya ---
  const budi = await ssoLogin(browser, "Budi Santoso");
  expect((await budi.request.get(`/v1/review/meetings/${MID}`)).status()).toBe(403);     // draf bukan haknya
  expect((await budi.request.get(`/v1/review/meetings/${MID}/minutes`)).status()).toBe(200); // notulen terbit boleh
  await budi.getByRole("link", { name: "Privasi Saya" }).click();
  await expect(budi.getByTestId("vp-status")).toHaveText(/^Aktif sejak /);
  const meet = budi.getByTestId("my-meetings").locator(":scope > li", { hasText: "Rapat Operasional Hub Surabaya (kemarin)" }).first();
  await expect(meet).toContainText("2 ucapan atas nama Anda");
  await meet.getByRole("button", { name: "Lihat ucapan saya" }).click();
  await expect(meet.locator(".my-segs li")).toHaveCount(2);
  await expect(meet.locator(".my-segs")).not.toContainText("linehaul"); // ucapan Rina tidak tampil
  await meet.locator(".my-segs li").first().getByRole("button", { name: "Ini bukan saya" }).click();
  await expect(meet).toContainText("1 dilaporkan “bukan saya”");

  await budi.getByRole("button", { name: "Tampilkan riwayat" }).click();
  const log = budi.getByTestId("access-log");
  await expect(log.locator("tr", { hasText: "Memutar audio rapat" })).toContainText("Rina Wulandari");
  await expect(log).toContainText("Menerbitkan notulen");
  await expect(log).toContainText("Mengikat akun SSO");

  await budi.getByRole("button", { name: "Jeda identifikasi" }).click();
  await expect(budi.getByTestId("vp-status")).toHaveText(/^Dijeda/);
  await budi.getByRole("button", { name: "Hapus permanen" }).click();
  await budi.getByRole("dialog").getByLabel("Ketik HAPUS untuk melanjutkan").fill("HAPUS");
  await budi.getByRole("dialog").getByRole("button", { name: "Hapus permanen" }).click();
  await expect(budi.getByTestId("vp-status")).toHaveText(/^Tidak aktif/);

  await budi.getByLabel("Rapat terkait (opsional)").selectOption({ label: "Rapat Operasional Hub Surabaya (kemarin)" });
  await budi.getByLabel("Keterangan").fill("Mohon hapus ucapan saya dari rekaman rapat kemarin.");
  await budi.getByRole("button", { name: "Kirim permintaan" }).click();
  await expect(budi.getByTestId("dsr-list").locator("li").first()).toContainText(/sisa 7[12] jam/);

  const dl = budi.waitForEvent("download");
  await budi.getByRole("button", { name: "Unduh JSON" }).click();
  const data = JSON.parse(readFileSync(await (await dl).path(), "utf8"));
  const mk = data.meetings.find((m: { meetingId: string }) => m.meetingId === MID);
  expect(mk.mySegments).toHaveLength(1);                       // 1 dicabut lewat "bukan saya"
  expect(JSON.stringify(mk.mySegments)).not.toContain("linehaul");
  expect(mk.publishedMinutes.version).toBe(1);
  expect(data.voiceprint.enrolled).toBe(false);

  // --- Akun SSO yang tidak ada di direktori ditolak ---
  const luar = await ssoLogin(browser, "Orang Luar");
  await expect(luar.getByRole("alert")).toContainText("belum terdaftar");
  await expect(luar).not.toHaveURL(/login_error/); // kode dibersihkan dari URL
  expect((await luar.request.get("/v1/review/me")).status()).toBe(401);
  if (KEYCLOAK) { // klaim email_verified=false dari IdP sungguhan → ditolak
    const unv = await ssoLogin(browser, "Akun Belum Verifikasi");
    await expect(unv.getByRole("alert")).toContainText("belum terverifikasi");
  }

  // --- Logout: sesi dicabut di engine + logout di IdP, kembali ke layar masuk ---
  await rina.getByRole("button", { name: "Keluar" }).click();
  await expect(rina.getByRole("button", { name: "Masuk dengan SSO perusahaan" })).toBeVisible(); // tanpa halaman konfirmasi IdP
  expect((await rina.request.get("/v1/review/me")).status()).toBe(401);
  // Sesi SSO di IdP juga berakhir: masuk lagi WAJIB isi sandi (penting untuk perangkat bersama)
  await rina.getByRole("button", { name: "Masuk dengan SSO perusahaan" }).click();
  if (KEYCLOAK) await expect(rina.locator("#password")).toBeVisible();
  else await expect(rina.getByText("IdP TIRUAN untuk pengembangan")).toBeVisible();
});
