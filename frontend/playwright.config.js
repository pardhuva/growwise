import process from "node:process";
import { defineConfig } from "@playwright/test";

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
    baseURL: process.env.E2E_BASE_URL || "http://localhost:8000",
    // Uses the browser already installed, so nothing is downloaded.
    channel: process.env.E2E_BROWSER || "chrome",
    screenshot: "only-on-failure",
  },
});
