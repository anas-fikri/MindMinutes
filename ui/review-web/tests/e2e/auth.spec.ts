import { expect, test } from "@playwright/test";
import { bothThemes } from "./helpers";

test.skip(!!process.env.VITE_ENGINE_URL, "skenario ini memakai mock engine (VITE_ENGINE_URL kosong)");

test("Masuk, daftar (batas domain + kode), lupa sandi, dan menu sesuai peran", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Keluar" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Masuk ke MindMinutes" })).toBeVisible();
  await expect(page.getByRole("tab", { name: "Masuk" })).toHaveAttribute("aria-selected", "true");
  await bothThemes(page, "layar masuk");

  // Masuk gagal → pesan umum; masuk benar
  await page.getByLabel("Email kantor", { exact: true }).fill("rina@mindminutes.example");
  await page.getByLabel("Kata sandi", { exact: true }).fill("salah-salah-salah");
  await page.getByRole("button", { name: "Masuk", exact: true }).click();
  await expect(page.getByRole("alert")).toHaveText("Email atau kata sandi salah.");
  await page.getByRole("button", { name: "Tampilkan" }).click();
  await expect(page.getByLabel("Kata sandi", { exact: true })).toHaveAttribute("type", "text");
  await page.getByLabel("Kata sandi", { exact: true }).fill("kopi-tubruk-rapat-pagi");
  await page.getByRole("button", { name: "Masuk", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Rapat saya" })).toBeVisible();

  // Daftar akun baru: domain luar ditolak, lalu kode → akun tanpa peran
  await page.getByRole("button", { name: "Keluar" }).click();
  await page.getByRole("tab", { name: "Daftar" }).click();
  await expect(page.getByText("Gunakan email @mindminutes.example")).toBeVisible();
  await page.getByLabel("Email kantor", { exact: true }).fill("nina@gmail.com");
  await page.getByRole("button", { name: "Kirim kode" }).click();
  await expect(page.getByRole("alert")).toContainText("Gunakan email kantor @mindminutes.example");
  await page.getByLabel("Email kantor", { exact: true }).fill("nina@mindminutes.example");
  await page.getByRole("button", { name: "Kirim kode" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Masukkan kode dari email" })).toBeFocused();
  await expect(page.getByRole("status")).toContainText("Jika email ini bisa dipakai, kode sudah dikirim");
  await bothThemes(page, "daftar langkah 2");
  await page.getByLabel("Kode dari email", { exact: true }).fill("12a3456");
  await expect(page.getByLabel("Kode dari email", { exact: true })).toHaveValue("123456"); // hanya angka
  await page.getByLabel("Nama lengkap", { exact: true }).fill("Nina Lestari");
  await page.getByLabel("Kata sandi", { exact: true }).fill("teh-melati-sore-hari");
  await page.getByRole("button", { name: "Buat akun" }).click();
  await expect(page.getByText("Nina Lestari").first()).toBeVisible();
  const nav = page.getByRole("navigation", { name: "Navigasi utama" });
  await expect(nav.getByRole("link")).toHaveText(["Rapat saya", "Privasi Saya"]); // tanpa peran: tanpa menu konsol
  await page.goto("/#/admin");
  await expect(page.getByRole("alert")).toContainText("khusus peran Admin");

  // Lupa kata sandi
  await page.getByRole("button", { name: "Keluar" }).click();
  await page.getByRole("button", { name: "Lupa kata sandi?" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Atur ulang kata sandi" })).toBeVisible();
  await page.getByLabel("Email kantor", { exact: true }).fill("rina@mindminutes.example");
  await page.getByRole("button", { name: "Kirim kode" }).click();
  await page.getByLabel("Kode dari email", { exact: true }).fill("123456");
  await page.getByLabel("Kata sandi baru", { exact: true }).fill("nasi-uduk-pagi-hari");
  await page.getByRole("button", { name: "Simpan kata sandi baru" }).click();
  await expect(page.getByRole("status")).toContainText("Kata sandi sudah diganti");
  await page.getByLabel("Email kantor", { exact: true }).fill("rina@mindminutes.example");
  await page.getByLabel("Kata sandi", { exact: true }).fill("nasi-uduk-pagi-hari");
  await page.getByRole("button", { name: "Masuk", exact: true }).click();
  await expect(nav.getByRole("link", { name: "Admin" })).toBeVisible();
});
