import process from "node:process";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    // The deployed backend serves /api itself. See backend/app/server.py.
    proxy: {
      "/api": {
        target: process.env.GROWWISE_API_URL || "http://127.0.0.1:8000",
        rewrite: (path) => path.replace(/^\/api/, ""),
      },
    },
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: "./src/test/setup.js",
    // Longer than the wait in setup.js, so that a failure names what is missing.
    testTimeout: 30_000,
  },
});
