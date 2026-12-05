import { defineConfig } from "@playwright/test";

// The tests have their own servers and database, apart from the working queue.
const BACKEND = "http://127.0.0.1:8100";
const DASHBOARD = "http://localhost:5174";

export default defineConfig({
  testDir: "e2e",
  outputDir: "e2e/test-results",
  reporter: "list",
  workers: 1,
  use: { baseURL: DASHBOARD },
  webServer: [
    {
      command:
        "uv run -m backend.reset && uv run -m uvicorn backend.main:app --port 8100",
      env: { UNDERCOVER_DB: "e2e/e2e.db" },
      url: `${BACKEND}/api/health`,
    },
    {
      command: "npx vite dashboard --port 5174 --strictPort --bypass-lock",
      env: { BACKEND_PORT: "8100" },
      url: DASHBOARD,
    },
  ],
});
