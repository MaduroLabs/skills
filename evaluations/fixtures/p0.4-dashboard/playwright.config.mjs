import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./tests",
  timeout: 15_000,
  expect: { timeout: 5_000 },
  fullyParallel: false,
  reporter: [["list"], ["json", { outputFile: process.env.P04_RESULTS_FILE || "artifacts/playwright-results.json" }]],
  use: {
    baseURL: "http://127.0.0.1:4173",
    browserName: "chromium",
    headless: true,
    screenshot: "only-on-failure",
  trace: "off",
    viewport: { width: 1280, height: 900 },
  },
  outputDir: process.env.P04_OUTPUT_DIR || "artifacts/test-results",
  webServer: {
    command: "node server.mjs",
    url: "http://127.0.0.1:4173",
    reuseExistingServer: false,
    timeout: 15_000,
  },
});
