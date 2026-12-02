/// <reference types="vitest/config" />
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { VitePWA } from "vite-plugin-pwa";
import tokens from "../design-system/tokens.json" with { type: "json" };

// Warna manifest diambil dari token (satu sumber): nilai yang ditulis tangan sempat tertinggal teal v0.3 (T-ngs2).
const light = (name: string) => {
  const t = tokens.color.tokens.find((x) => x.name === name);
  if (!t || typeof t.value === "string") throw new Error(`token ${name} tidak punya nilai per tema`);
  return t.value.light;
};

export default defineConfig({
  plugins: [
    react(),
    VitePWA({
      registerType: "autoUpdate",
      includeAssets: ["icon.svg"],
      manifest: {
        name: "MindMinutes — Perekam Ruang Rapat",
        short_name: "MindMinutes",
        description: "Perekam notulen ruang rapat. Diproses di server internal.",
        lang: "id",
        display: "fullscreen",
        orientation: "landscape",
        background_color: light("bg"),
        theme_color: light("brand"),
        icons: [
          { src: "icon-192.png", sizes: "192x192", type: "image/png" },
          { src: "icon-512.png", sizes: "512x512", type: "image/png" },
          { src: "icon.svg", sizes: "any", type: "image/svg+xml" }
        ]
      },
      workbox: {
        // Hanya app shell. Audio & data rapat TIDAK pernah di-cache service worker.
        navigateFallback: "/index.html",
        runtimeCaching: []
      }
    })
  ],
  server: { port: 5173, fs: { allow: [".", "../shared"] } },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./tests/unit/setup.ts"],
    include: ["tests/unit/**/*.test.{ts,tsx}"]
  }
});
