import { defineConfig } from "vite";

export default defineConfig({
  base: "/dashboard-assets/",
  plugins: [
    {
      name: "omit-source-file-help",
      // Direct file opens bypass Vite. HTTP clients receive only the application shell.
      transformIndexHtml(html) {
        return html.replace(
          /<!-- source-file-help -->[\s\S]*?<!-- \/source-file-help -->/,
          "",
        );
      },
    },
  ],
  build: {
    outDir: "../src/ml_workspace/static",
    emptyOutDir: true,
  },
});
