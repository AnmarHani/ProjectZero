// SPDX-License-Identifier: AGPL-3.0-only

// One thing after the other, as a person would do it.
// oxlint-disable no-await-in-loop

// node pictures/stills.ts <en|ar> [name…] : the stills of `help-shots.ts`, one for each article of Help without a clip,
// as `apps/web/public/help/<article>-<language>-<theme>.webp`, the size of the first picture of a clip.

import { mkdirSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { follow, helpAddresses, helpShots } from "./help-shots.ts";
import type { HelpAddresses, HelpShot } from "./help-shots.ts";
import { settle, showAs, Studio, toWebp, visit } from "./studio.ts";
import type { Language, Theme } from "./studio.ts";
import { words } from "./words.ts";

const [language, ...names] = process.argv.slice(2);
if (language !== "en" && language !== "ar") throw new Error("Say which language the company speaks: en or ar");

const folder = fileURLToPath(new URL("../../../apps/web/public/help/", import.meta.url));
mkdirSync(folder, { recursive: true });
const studio = new Studio(language satisfies Language);
const say = words(language);
// The size of the clips, so that a still and a clip look alike in Help.
const SIZE = { width: 1280, height: 720 };

async function take(shot: HelpShot, at: HelpAddresses, theme: Theme) {
  const name = `${shot.name}-${language}-${theme}.webp`;
  const page = await studio.page(shot.who, theme, false);
  await page.setViewportSize(SIZE);
  page.setDefaultTimeout(10_000);
  const notes: string[] = [];
  page.on("pageerror", (error) => notes.push(error.message.slice(0, 120)));
  page.on("response", (answer) => {
    if (answer.status() >= 400) notes.push(`${answer.status()} ${new URL(answer.url()).pathname}`);
  });
  if (shot.layout) await showAs(page, shot.layout);
  try {
    await visit(page, shot.path(at));
    // What the article says to do, unless the shot knows better.
    await (shot.act ? shot.act(page, say) : follow(page, shot.name));
    await settle(page);
  } catch (error) {
    notes.push(String(error).split("\n")[0].slice(0, 200));
  }
  const png = await page.screenshot({ scale: "css", animations: "disabled" });
  writeFileSync(`${folder}/${name}`, await toWebp(page, png, 0.8));
  console.log([name, ...new Set(notes)].join("  "));
  await page.close();
}

// Three at a time. The theme belongs to the account, so all light ones come first, then all dark ones.
const AT_ONCE = 3;

try {
  const at = await helpAddresses(studio);
  const wanted = helpShots.filter((shot) => names.length === 0 || names.includes(shot.name));
  for (const shot of wanted) if (shot.ready) await shot.ready(studio, say);
  for (const theme of ["light", "dark"] as const) {
    const left = [...wanted];
    await Promise.all(
      Array.from({ length: AT_ONCE }, async () => {
        for (let shot = left.shift(); shot; shot = left.shift()) await take(shot, at, theme);
      })
    );
  }
} finally {
  await studio.close();
}
