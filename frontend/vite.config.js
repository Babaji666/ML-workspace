import { createHash } from "node:crypto";
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";

function files(directory) {
  return readdirSync(directory, { withFileTypes: true }).flatMap((entry) => {
    const path = join(directory, entry.name).replaceAll("\\", "/");
    return entry.isDirectory() ? files(path) : [path];
  });
}

function frontendInputId() {
  const inputs = [
    "index.html",
    "package.json",
    "package-lock.json",
    "tsconfig.json",
    "vite.config.js",
    ...files("src"),
    ...files("public"),
  ].sort();
  const entries = inputs.map((path) => [
    path,
    createHash("sha256").update(readFileSync(path)).digest("hex"),
  ]);
  return createHash("sha256").update(JSON.stringify(entries)).digest("hex");
}
import { defineConfig } from "vite";

const inputId = frontendInputId();

export default defineConfig({
  base: "/dashboard-assets/",
  define: { __MLW_FRONTEND_INPUT_ID__: JSON.stringify(inputId) },
  plugins: [
    {
      name: "mlw-frontend-identity",
      generateBundle() {
        this.emitFile({
          type: "asset",
          fileName: "frontend-input-id.txt",
          source: inputId + "\n",
        });
      },
    },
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
