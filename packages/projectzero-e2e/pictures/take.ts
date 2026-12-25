// SPDX-License-Identifier: AGPL-3.0-only

// One thing after the other, as a person would do it.
// oxlint-disable no-await-in-loop

// node pictures/take.ts <en|ar> [name…] : takes the pictures of `shots.ts` from the made-up company.
// With --all-sizes also a phone and the dark theme of every page, into the folder given with --into.

import { mkdirSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { addresses, shots } from "./shots.ts";
import type { Shot } from "./shots.ts";
import { settle, showAs, Studio, toWebp, visit } from "./studio.ts";
import type { Language, Theme } from "./studio.ts";
import { words } from "./words.ts";

const [language, ...rest] = process.argv.slice(2);
const isEverything = rest.includes("--all-sizes");
const into = rest.find((each) => each.startsWith("--into="))?.slice(7);
const names = rest.filter((each) => !each.startsWith("--"));
if (language !== "en" && language !== "ar") throw new Error("Say which language the company speaks: en or ar");

const folder = into ?? fileURLToPath(new URL("../../../docs/images/screens/", import.meta.url));
mkdirSync(folder, { recursive: true });
const studio = new Studio(language satisfies Language);
const say = words(language);

async function take(shot: Shot, path: string, theme: Theme, isPhone: boolean) {
  const name = `${shot.name}-${language}-${theme}${isPhone && !shot.isPhone ? "-phone" : ""}.webp`;
  const page = await studio.page(shot.who, theme, isPhone);
  page.setDefaultTimeout(10_000);
  const notes: string[] = [];
  // The frame of a PDF has no storage, and says so.
  page.on("pageerror", (error) => /localStorage/.test(error.message) || notes.push(error.message.slice(0, 120)));
  page.on("response", (answer) => {
    if (answer.status() >= 400) notes.push(`${answer.status()} ${new URL(answer.url()).pathname}`);
  });
  if (shot.layout) await showAs(page, shot.layout);
  try {
    await visit(page, path);
    if (shot.act) await shot.act(page, say);
    await settle(page);
  } catch (error) {
    notes.push(String(error).split("\n")[0].slice(0, 200));
  }
  const width = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  if (width > 1) notes.push(`${width} px too wide`);
  const png = await page.screenshot({ animations: "disabled" });
  writeFileSync(`${folder}/${name}`, await toWebp(page, png));
  console.log([name, ...new Set(notes)].join("  "));
  await page.close();
}

try {
  const known = await addresses(studio);
  for (const shot of shots) {
    if (names.length > 0 && !names.includes(shot.name)) continue;
    const themes: Theme[] = isEverything || shot.isDark ? ["light", "dark"] : ["light"];
    if (shot.ready) await shot.ready(studio, say);
    // One after the other, so that a small machine can go on with other work.
    for (const theme of themes) await take(shot, shot.path(known), theme, shot.isPhone ?? false);
    if (isEverything && !shot.isPhone) await take(shot, shot.path(known), "light", true);
  }
} finally {
  await studio.close();
}
