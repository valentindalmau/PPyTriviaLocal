import { defineConfig } from "@playwright/test";

const python =
  process.platform === "win32"
    ? ".venv\\Scripts\\python.exe"
    : ".venv/bin/python";

export default defineConfig({
  testDir: "./e2e",
  timeout: 30_000,
  use: {
    baseURL: "http://127.0.0.1:8010",
    browserName: "chromium",
    channel: "msedge",
    trace: "retain-on-failure",
  },
  webServer: {
    command: `"${python}" -m scripts.e2e_server`,
    cwd: "..",
    url: "http://127.0.0.1:8010/api/health",
    reuseExistingServer: false,
    timeout: 30_000,
    env: {
      CULTURA_DATABASE_URL: "sqlite:///./.tmp/cultura-local-e2e.db",
      CULTURA_E2E_PORT: "8010",
    },
  },
  reporter: [["list"]],
});
