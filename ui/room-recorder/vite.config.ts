/// <reference types="vitest/config" />
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { VitePWA } from "vite-plugin-pwa";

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
        background_color: "#f6f7f9",
        theme_color: "#0f6e66",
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
