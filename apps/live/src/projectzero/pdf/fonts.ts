// SPDX-License-Identifier: AGPL-3.0-only

import { existsSync } from "node:fs";
import { createRequire } from "node:module";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { Font } from "@react-pdf/renderer";

export const LATIN = "Inter";
export const ARABIC = "Plex Arabic";
const WEIGHTS = [400, 500, 600] as const;

/**
 * IBM Plex Sans Arabic, the Arabic letters only, as the web ships them, made TrueType because the PDF library cannot
 * cut a WOFF2 file down to the letters used. The build copies them next to the bundle (`tsdown.config.ts`).
 */
function arabicFolder(): string {
  const here = path.dirname(fileURLToPath(import.meta.url));
  const found = [path.join(here, "fonts"), path.join(here, "projectzero-pdf-fonts")].find((folder) =>
    existsSync(path.join(folder, "plex-arabic-400.ttf"))
  );
  if (!found) throw new Error("The Arabic fonts of the PDF renderer are missing");
  return found;
}

let registered = false;

/** Registers both families once. Text uses both, in the order of its language, so each letter finds its font. */
export function registerFonts(): void {
  if (registered) return;
  const require = createRequire(import.meta.url);
  const inter = path.join(path.dirname(require.resolve("@fontsource/inter/package.json")), "files");
  const arabic = arabicFolder();
  Font.register({
    family: LATIN,
    fonts: WEIGHTS.map((weight) => ({
      src: path.join(inter, `inter-latin-${weight}-normal.woff`),
      fontWeight: weight,
    })),
  });
  Font.register({
    family: ARABIC,
    fonts: WEIGHTS.map((weight) => ({ src: path.join(arabic, `plex-arabic-${weight}.ttf`), fontWeight: weight })),
  });
  // A word is never cut in two at the end of a line.
  Font.registerHyphenationCallback((word) => [word]);
  registered = true;
}

export const families = (locale: "en" | "ar"): string[] => (locale === "ar" ? [ARABIC, LATIN] : [LATIN, ARABIC]);
