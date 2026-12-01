import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { expect, type Browser, type Page } from "@playwright/test";

/** Outbox email dev engine (MM_MAIL=file): membaca kode verifikasi seperti pengguna membuka email. */
export const OUTBOX = process.env.MM_E2E_OUTBOX ?? "";

export function latestCode(to: string): string | null {
  let files: string[] = [];
  try { files = readdirSync(OUTBOX).filter((f) => f.endsWith(".eml")).sort().reverse(); } catch { return null; }
  for (const f of files) {
    const raw = readFileSync(join(OUTBOX, f), "utf8");
    if (raw.split(/\r?\n/).includes(`To: ${to}`)) return /^Subject: .*?(\d{6})\r?$/m.exec(raw)?.[1] ?? null;
  }
  return null;
}
export const mailCount = () => { try { return readdirSync(OUTBOX).filter((f) => f.endsWith(".eml")).length; } catch { return 0; } };

export async function codeFor(to: string, before: number) {
  let code: string | null = null;
  await expect.poll(() => (code = mailCount() > before ? latestCode(to) : null), { timeout: 10_000 }).not.toBeNull();
  return code!;
}

export async function register(browser: Browser, email: string, name: string, password: string): Promise<Page> {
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
