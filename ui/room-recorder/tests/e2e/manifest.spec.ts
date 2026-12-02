import { expect, test } from "@playwright/test";
import tokens from "../../../design-system/tokens.json" with { type: "json" };

/** Identitas PWA (warna manifest + ikon) harus mengikuti token design system, bukan nilai lama yang tertinggal (T-ngs2). */
const light = (name: string) => {
  const t = tokens.color.tokens.find((x) => x.name === name);
  if (!t || typeof t.value === "string") throw new Error(`token ${name} tidak punya nilai per tema`);
  return t.value.light.toLowerCase();
};
const rgb = (hex: string) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));

test("manifest & ikon PWA memakai warna token v0.4", async ({ page, request }) => {
  const manifest = await (await request.get("/manifest.webmanifest")).json();
  expect(manifest.theme_color.toLowerCase()).toBe(light("brand"));
  expect(manifest.background_color.toLowerCase()).toBe(light("bg"));

  const svg = await (await request.get("/icon.svg")).text();
  expect(svg.toLowerCase()).toContain(`fill="${light("brand")}"`);

  // Latar ikon PNG (titik tengah atas, di luar sudut membulat) = brand.
  await page.goto("/");
  for (const [file, size] of [["icon-192.png", 192], ["icon-512.png", 512]] as const) {
    const px = await page.evaluate(async ([src, s]) => {
      const img = new Image();
      img.src = src;
      await img.decode();
      const c = document.createElement("canvas");
      c.width = c.height = s;
      const ctx = c.getContext("2d")!;
      ctx.drawImage(img, 0, 0);
      return Array.from(ctx.getImageData(s / 2, Math.round(s * 0.04), 1, 1).data.slice(0, 3));
    }, [`/${file}`, size] as const);
    rgb(light("brand")).forEach((v, i) => expect(Math.abs(px[i]! - v), `${file} kanal ${i}`).toBeLessThanOrEqual(2));
  }
});
