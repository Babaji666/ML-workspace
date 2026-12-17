import { defineConfig } from "@playwright/test";
import { resolve } from "node:path";

const port = Number(process.env.MLW_TEST_PORT || 18546);
if (!Number.isInteger(port) || port < 1 || port > 65535)
  throw Error("Invalid MLW_TEST_PORT.");
const baseURL = "http://127.0.0.1:" + port;
const python = process.env.MLW_TEST_PYTHON
  ? resolve(process.env.MLW_TEST_PYTHON)
  : resolve(
      "..",
      ".venv",
      process.platform === "win32" ? "Scripts/python.exe" : "bin/python",
    );

export default defineConfig({
  testDir: "./e2e",
  workers: 1,
  timeout: 45000,
  use: {
    baseURL,
    locale: "en-US",
    timezoneId: "UTC",
    viewport: { width: 1440, height: 900 },
    screenshot: "only-on-failure",
    trace: "retain-on-failure",
  },
  webServer: {
    command:
      process.env.MLW_TEST_SERVER_COMMAND ??
      `"${python}" -I e2e/serve_fixture.py ${port}`,
    url: baseURL + "/api/v1/health",
    timeout: 60000,
    reuseExistingServer: false,
  },
});
