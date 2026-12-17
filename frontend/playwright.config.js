import process from "node:process";
import { defineConfig } from "@playwright/test";

// There is no default, because the usual address is the developer's own copy.
if (!process.env.E2E_BASE_URL) {
  throw new Error(
    "Set E2E_BASE_URL to a copy of Growwise that uses a test database. See SETUP.md."
  );
}

/**
 * Browser test against a running copy of Growwise. It creates accounts, so
 * never point it at a database you care about.
 */
export default defineConfig({
  testDir: "./e2e",
  testMatch: "*.e2e.js",
  timeout: 60_000,
  forbidOnly: Boolean(process.env.CI),
  reporter: "list",
  use: {
    baseURL: process.env.E2E_BASE_URL,
    // Uses the browser already installed, so nothing is downloaded.
    channel: process.env.E2E_BROWSER || "chrome",
    screenshot: "only-on-failure",
  },
});
