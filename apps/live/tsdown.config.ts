import { defineConfig } from "tsdown";

export default defineConfig({
  entry: ["src/start.ts"],
  outDir: "dist",
  format: ["esm"],
  dts: false,
  clean: true,
  sourcemap: false,
  exports: true,
  // ORGDESK-PATCH(L3): the Arabic fonts of our PDF renderer, next to the bundle.
  copy: [{ from: "src/orgdesk/pdf/fonts", to: "dist/orgdesk-pdf-fonts" }],
});
