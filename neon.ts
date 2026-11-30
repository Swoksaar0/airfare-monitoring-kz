import { defineConfig } from "@neon/config/v1";

export default defineConfig({
  // Declare your Neon services here
  auth: false,
  functions: {
    airfarecron: {
      name: "GitHub Actions airfare collector dispatcher",
      source: "functions/dispatch.ts",
      env: {
        GITHUB_DISPATCH_TOKEN: {
          value: process.env.GITHUB_DISPATCH_TOKEN,
          required: true,
        },
        GITHUB_REPO: "Swoksaar0/airfare-monitoring-kz",
        GITHUB_WORKFLOW_FILE: "collect_prices.yml",
        GITHUB_REF: "main",
        COLLECTION_MODE: "hybrid",
      },
    },
  },
  triggers: {
    "collect-schedule": {
      type: "schedule",
      function: "airfarecron",
      cron: "23 4,10,16,22 * * *",
      functionPath: "/trigger",
    },
  },
  // Branch policy: per-branch tuning
  branch: (branch) => {
    if (branch.isDefault) {
      // Default branch: no overrides, uses project defaults
      return {};
    }
    if (!branch.exists) {
      // New non-default branches: auto-expire
      // Run `neon checkout <name>` to create a new branch with these settings
      return { ttl: "7d" };
    }
    // Existing branch: no changes
    return {};
  },
});
