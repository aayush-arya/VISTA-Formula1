import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  // In CI, also emit GitHub annotations so failures are visible on the run page.
  reporter: process.env.CI ? [["list"], ["github"]] : "list",
  use: {
    baseURL: "http://localhost:4173",
    // Motion off so accessibility scans measure contrast at rest, not mid-transition.
    reducedMotion: "reduce",
    // Set PW_CHANNEL=chrome to use an installed Chrome instead of downloading Playwright's browser.
    channel: process.env.PW_CHANNEL || undefined,
  },
  webServer: {
    command: "pnpm build && pnpm exec vite preview --port 4173",
    url: "http://localhost:4173",
    reuseExistingServer: !process.env.CI,
    timeout: 120_000,
  },
});
