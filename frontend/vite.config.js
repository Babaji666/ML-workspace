import { defineConfig } from "vite";

export default defineConfig({
  base: "/dashboard-assets/",
  build: {
    outDir: "../src/ml_workspace/static",
    emptyOutDir: true,
  },
});
