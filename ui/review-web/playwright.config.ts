import { existsSync, mkdirSync, statSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { defineConfig, devices } from "@playwright/test";

/**
 * Input mikrofon tiruan yang deterministik. Bip bawaan Chromium terlalu pelan & jarang (puncak ≈ −51 dBFS) untuk
 * menguji meter. Isi: 6 dtk hening (derau −60 dBFS, untuk langkah "ukur keheningan") lalu nada harmonik 220 Hz
 * dengan modulasi amplitudo halus 3 Hz (≈ −16 dBFS). Catatan: versi awal (suku kata dengan selubung yang sering nol,
 * file ditulis ulang di tiap pemuatan config) tidak terbaca oleh input file Chromium; penyebab pastinya belum
 * dipastikan. Versi ini ditulis sekali dan selubungnya tidak pernah nol. Tidak di-commit (dibuat saat tes).
 * Uji dengan suara manusia: set MM_E2E_VOICE_WAV ke file WAV sendiri.
 */
function syntheticMic(): string {
  const sr = 48000, quiet = 6, speech = 60, n = (quiet + speech) * sr;
  const data = Buffer.alloc(44 + n * 2);
  let seed = 7;
  const rnd = () => { seed = (seed * 1103515245 + 12345) & 0x7fffffff; return seed / 0x7fffffff - 0.5; };
  for (let i = 0; i < n; i++) {
    const t = i / sr;
    let v = rnd() * 0.002;
    if (t >= quiet) {
      const env = 0.65 + 0.35 * Math.sin(2 * Math.PI * 3 * t);
      v += env * (0.18 * Math.sin(2 * Math.PI * 220 * t) + 0.06 * Math.sin(2 * Math.PI * 440 * t) + 0.03 * Math.sin(2 * Math.PI * 660 * t));
    }
    data.writeInt16LE(Math.max(-32768, Math.min(32767, Math.round(v * 32767))), 44 + i * 2);
  }
  data.write("RIFF", 0); data.writeUInt32LE(36 + n * 2, 4); data.write("WAVEfmt ", 8); data.writeUInt32LE(16, 16); data.writeUInt16LE(1, 20);
  data.writeUInt16LE(1, 22); data.writeUInt32LE(sr, 24); data.writeUInt32LE(sr * 2, 28); data.writeUInt16LE(2, 32); data.writeUInt16LE(16, 34);
  data.write("data", 36); data.writeUInt32LE(n * 2, 40);
  const dir = join(process.cwd(), "test-results");
  mkdirSync(dir, { recursive: true });
  const file = join(dir, "mic-synthetic-v2.wav");
  if (!existsSync(file) || statSync(file).size !== data.length) writeFileSync(file, data); // worker memuat ulang config: jangan timpa file yang sedang dibaca
  return file;
}
const MIC_WAV = process.env.MM_E2E_VOICE_WAV || syntheticMic();

export default defineConfig({
  testDir: "tests/e2e",
  timeout: 60_000,
  reporter: "list",
  use: { baseURL: "http://localhost:4174", viewport: { width: 1440, height: 900 } },
  projects: [{
    name: "chromium",
    use: {
      ...devices["Desktop Chrome"], viewport: { width: 1440, height: 900 },
      // Mikrofon tiruan Chromium dengan input file WAV (lihat syntheticMic di atas).
      permissions: ["microphone"],
      launchOptions: {
        args: ["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", `--use-file-for-fake-audio-capture=${MIC_WAV}`],
      },
    },
  }],
  webServer: { command: "npm run build && npm run preview", url: "http://localhost:4174", reuseExistingServer: false, timeout: 180_000 },
});
