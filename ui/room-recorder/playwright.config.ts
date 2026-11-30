import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "tests/e2e",
  timeout: 60_000,
  reporter: "list",
  use: {
    baseURL: "http://localhost:4173",
    // Tablet landscape (perangkat ruang rapat)
    viewport: { width: 1280, height: 800 },
    permissions: ["microphone"],
    launchOptions: {
      args: ["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"]
    }
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"], viewport: { width: 1280, height: 800 } } }],
  webServer: {
    command: "npm run build && npm run preview",
    url: "http://localhost:4173",
    reuseExistingServer: false, // build selalu baru: mock vs engine sungguhan ditentukan VITE_ENGINE_URL saat build
    timeout: 180_000
  }
});
