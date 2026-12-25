// SPDX-License-Identifier: AGPL-3.0-only

// The presentation as a PDF, for those who cannot show a web page:
//   node pictures/slides.ts <en|ar>…
// Needs no server. Take the pictures first (`take.ts`), because the slides show them.

// One language after the other: each is a browser window full of large pictures.
// oxlint-disable no-await-in-loop

import { statSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { chromium } from "playwright-core";

const FOLDER = new URL("../../../docs/presentation/", import.meta.url);
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_EXECUTABLE });
try {
  for (const language of process.argv.slice(2)) {
    const page = await browser.newPage({ viewport: { width: 1280, height: 720 }, reducedMotion: "reduce" });
    await page.goto(`${new URL("index.html", FOLDER)}?lang=${language}`);
    await page.evaluate(async () => {
      await document.fonts.ready;
      await Promise.all([...document.images].map((image) => image.decode()));
    });
    const path = fileURLToPath(new URL(`ProjectZero-${language}.pdf`, FOLDER));
    await page.pdf({ path, preferCSSPageSize: true, printBackground: true });
    console.log(`${path}: ${Math.round(statSync(path).size / 1024)} KB`);
    await page.close();
  }
} finally {
  await browser.close();
}
