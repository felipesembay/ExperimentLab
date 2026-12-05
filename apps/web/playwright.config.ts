import { defineConfig } from "@playwright/test";
const baseURL = process.env.PAGES_E2E_BASE_URL;
if (!baseURL || !["127.0.0.1", "localhost", "[::1]"].includes(new URL(baseURL).hostname))
  throw new Error(
    "Set PAGES_E2E_BASE_URL to the local frontend backed by a disposable test database.",
  );
export default defineConfig({
  testDir: "./e2e",
  projects: [
    { name: "pages", testDir: "./e2e" },
    ...(process.env.PAGES_E2E_COMPOSE === "1"
      ? [{ name: "compose", testDir: "./e2e-compose" }]
      : []),
  ],
  forbidOnly: true,
  fullyParallel: false,
  workers: 1,
  retries: 0,
  timeout: 60000,
  use: {
    baseURL,
    channel: process.env.PAGES_E2E_CHANNEL ?? "chromium",
    screenshot: "only-on-failure",
  },
  reporter: "list",
});
