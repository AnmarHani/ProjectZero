// SPDX-License-Identifier: AGPL-3.0-only

// One thing after the other, as a person would do it.
// oxlint-disable no-await-in-loop

// node pictures/record.ts <en|ar> [name…] : records the clips of `clips.ts` for Help, in the light and the dark theme.
// Needs ffmpeg. Each clip becomes `<name>-<language>-<theme>.mp4` and `.webp`, the picture it starts with. Those with
// `isShown` also become a GIF for the README and the feature page, which cannot play a video by themselves.

import { execFileSync } from "node:child_process";
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import type { Page } from "playwright-core";
import { clips } from "./clips.ts";
import type { Clip } from "./clips.ts";
import { Hand } from "./hand.ts";
import { addresses } from "./shots.ts";
import type { Addresses } from "./shots.ts";
import { settle, showAs, Studio, toWebp, visit } from "./studio.ts";
import type { Theme } from "./studio.ts";
import { words } from "./words.ts";

const [language, ...names] = process.argv.slice(2);
if (language !== "en" && language !== "ar") throw new Error("Say which language the company speaks: en or ar");
const folder = fileURLToPath(new URL("../../../apps/web/public/help/", import.meta.url));
const shown = fileURLToPath(new URL("../../../docs/images/clips/", import.meta.url));
for (const each of [folder, shown]) mkdirSync(each, { recursive: true });
const studio = new Studio(language);
const say = words(language);
const SIZE = { width: 1280, height: 720 };

/** What the browser paints, as pictures with the time of each. */
async function film(page: Page, act: () => Promise<void>, into: string) {
  const client = await page.context().newCDPSession(page);
  const frames: { file: string; at: number }[] = [];
  client.on("Page.screencastFrame", ({ data, metadata, sessionId }) => {
    const file = join(into, `${String(frames.length).padStart(5, "0")}.jpg`);
    writeFileSync(file, Buffer.from(data, "base64"));
    frames.push({ file, at: metadata.timestamp ?? 0 });
    void client.send("Page.screencastFrameAck", { sessionId });
  });
  await client.send("Page.startScreencast", { format: "jpeg", quality: 92, everyNthFrame: 2 });
  await act();
  await client.send("Page.stopScreencast");
  const ended = Date.now() / 1000;
  // A frame stays until the next one is painted.
  const rows = frames.map(({ file, at }, number) => {
    const until = frames[number + 1]?.at ?? ended;
    return `file '${file}'\nduration ${Math.max(until - at, 0.02).toFixed(3)}`;
  });
  writeFileSync(join(into, "frames.txt"), [...rows, `file '${frames.at(-1)?.file}'`].join("\n"));
}

/** With colors of its own and only what moves in each picture, so that it stays small. */
function toGif(from: string, into: string) {
  const colors = "[a]palettegen=max_colors=160:stats_mode=full[colors]";
  const draw = "[b][colors]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle";
  const filter = `fps=10,scale=960:-1:flags=lanczos,split[a][b];${colors};${draw}`;
  execFileSync("ffmpeg", ["-y", "-loglevel", "error", "-i", from, "-vf", filter, "-loop", "0", into]);
}

async function record(clip: Clip, at: Addresses, theme: Theme) {
  const page = await studio.page(clip.who, theme, false);
  await page.setViewportSize(SIZE);
  page.setDefaultTimeout(12_000);
  const flow = clip.example && (await studio.begin(clip.who, clip.example));
  const work = mkdtempSync(join(tmpdir(), "clip-"));
  const name = join(folder, `${clip.name}-${language}-${theme}`);
  try {
    if (clip.layout) await showAs(page, clip.layout);
    await visit(page, flow ? `/automations/${flow}/` : clip.path(at));
    const hand = new Hand(page);
    await hand.appear();
    await settle(page);
    writeFileSync(`${name}.webp`, await toWebp(page, await page.screenshot({ scale: "css" }), 0.8));
    await film(page, () => clip.act(page, hand, say), work);
    const filter = "fps=20,scale=1280:720:flags=lanczos,format=yuv420p";
    // prettier-ignore
    execFileSync("ffmpeg", ["-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", join(work, "frames.txt"),
      "-vf", filter, "-c:v", "libx264", "-preset", "slow", "-crf", "27", "-threads", "2", "-movflags", "+faststart", `${name}.mp4`]);
    if (clip.isShown && theme === "light") toGif(`${name}.mp4`, join(shown, `${clip.name}-${language}.gif`));
    console.log(`${clip.name} ${theme}`);
  } catch (error) {
    await page.screenshot({ path: join(tmpdir(), `clip-${clip.name}.png`) }).catch(() => undefined);
    console.log(`${clip.name} ${theme} FAILED ${String(error).split("\n").slice(0, 3).join(" ")}`);
  } finally {
    rmSync(work, { recursive: true });
    await page.close();
    if (flow) await studio.send(clip.who, "DELETE", `/api/pz/automation/flows/${flow}/`);
    await clip.tidy?.(studio);
  }
}

try {
  const at = await addresses(studio);
  for (const clip of clips) {
    if (names.length > 0 && !names.includes(clip.name)) continue;
    for (const theme of ["light", "dark"] as const) await record(clip, at, theme);
  }
} finally {
  await studio.close();
}
