import { defineConfig } from "tsdown";

export default defineConfig({
  entry: ["src/start.ts"],
  outDir: "dist",
  format: ["esm"],
  dts: false,
  clean: true,
  sourcemap: false,
  exports: true,
  // PROJECTZERO-PATCH(L3): the Arabic fonts of our PDF renderer, next to the bundle.
  copy: [{ from: "src/projectzero/pdf/fonts", to: "dist/projectzero-pdf-fonts" }],
});
