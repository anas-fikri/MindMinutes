/// <reference types="vitest/config" />
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// UI & API wajib satu origin (cookie sesi SameSite=Strict, tanpa CORS kredensial). Dev/preview: proxy ke engine.
// Host asli dipertahankan (changeOrigin: false) agar engine memilih redirect_uri dari MM_WEB_ORIGINS yang cocok.
const engine = process.env.VITE_ENGINE_URL;
const proxy = engine ? Object.fromEntries(["/v1", "/auth"].map((p) => [p, { target: engine, changeOrigin: false }])) : undefined;

export default defineConfig({
  plugins: [react()],
  server: { proxy, fs: { allow: [".", "../shared"] } },
  preview: { proxy },
  test: { environment: "jsdom", globals: true, setupFiles: ["./tests/unit/setup.ts"], include: ["tests/unit/**/*.test.{ts,tsx}"] },
});
