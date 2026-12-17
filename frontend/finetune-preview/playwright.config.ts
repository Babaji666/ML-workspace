import { defineConfig } from "@playwright/test";

const baseURL = "http://127.0.0.1:18559";
export default defineConfig({
  testDir: ".",
  testMatch: "preview.spec.ts",
  use: { baseURL },
  outputDir: "../../.cache/stage11a/browser-results",
  webServer: {
    command:
      "node ../node_modules/vite/bin/vite.js --config vite.config.ts --port 18559 --strictPort",
    url: baseURL,
    reuseExistingServer: false,
  },
});
