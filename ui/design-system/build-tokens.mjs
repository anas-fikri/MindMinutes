// Generator CSS bersama untuk semua aplikasi UI (sumber tunggal: ui/design-system).
// Pakai: node ../design-system/build-tokens.mjs [folder-output]  (dijalankan dari folder aplikasi)
// - tokens.json  -> src/styles/generated/tokens.css (CSS custom properties, tema terang & gelap)
// - bundle.css   -> src/styles/generated/ds-components.css (tanpa @import Google Fonts: font di-self-host lewat @fontsource)
import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const ds = here;
const out = resolve(process.cwd(), process.argv[2] ?? "src/styles/generated");
mkdirSync(out, { recursive: true });

const t = JSON.parse(readFileSync(resolve(ds, "tokens.json"), "utf8"));
const themes = t.color.themes.map((x) => x.id);
const val = (tok, theme) => (typeof tok.value === "string" ? tok.value : tok.value[theme] ?? tok.value[themes[0]]);
const perTheme = (theme) =>
  [...t.color.tokens, ...(t.shadow?.tokens ?? [])].map((k) => `  --${k.name}: ${val(k, theme)};`).join("\n");
const scalar = ["spacing", "radius", "duration", "size"]
  .flatMap((f) => (t[f]?.tokens ?? []).map((k) => `  --${k.name}: ${k.value};`))
  .concat(Object.entries(t.type.families).map(([k, v]) => `  --font-${k}: ${v};`))
  .join("\n");

let css = `/* GENERATED from ui/design-system/tokens.json — jangan diedit manual (npm run tokens) */\n`;
css += `:root,\n[data-theme="${themes[0]}"] {\n${perTheme(themes[0])}\n}\n`;
for (const id of themes.slice(1)) {
  css += `@media (prefers-color-scheme: ${id}) {\n  :root:not([data-theme]) {\n${perTheme(id).replace(/^/gm, "  ")}\n  }\n}\n`;
  css += `[data-theme="${id}"] {\n${perTheme(id)}\n}\n`;
}
css += `:root {\n${scalar}\n}\n`;
writeFileSync(resolve(out, "tokens.css"), css);

const bundle = readFileSync(resolve(ds, "components/bundle.css"), "utf8").replace(/^@import\s+url\([^)]*\)\s*;\s*/m, "");
writeFileSync(resolve(out, "ds-components.css"), `/* GENERATED from ui/design-system/components/bundle.css */\n${bundle}`);
console.log(`tokens: ${t.color.tokens.length} warna, ${themes.length} tema → src/styles/generated/`);
