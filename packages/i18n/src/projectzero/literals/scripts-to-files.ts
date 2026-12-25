// SPDX-License-Identifier: AGPL-3.0-only

import { createHash } from "node:crypto";
import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";

const INLINE = /<script((?:(?!\ssrc=)[^>])*)>([\s\S]+?)<\/script>/g;

/**
 * React Router and the theme write their scripts into the page. The proxy lets a page run only scripts that are files
 * of ours, so that a text somebody typed can never run as one. After a build, this moves them into files.
 */
export function scriptsToFiles(html: string, write: (name: string, script: string) => void) {
  const folder = /"([^"]*\/assets\/)[^"/]+"/.exec(html)?.[1];
  if (!folder) throw new Error("The page names no file in /assets/");
  return html.replace(INLINE, (_, attributes: string, script: string) => {
    const name = `page-${createHash("sha256").update(script).digest("hex").slice(0, 12)}.js`;
    write(name, script);
    // React takes an async script with an address for one it may move, and would not find its own again.
    return `<script${attributes.replace(/\sasync(="")?/, "")} src="${folder}${name}"></script>`;
  });
}

/** For `buildEnd` of an app that is served as files. */
export function moveScripts(buildDirectory: string) {
  const client = join(buildDirectory, "client");
  const page = join(client, "index.html");
  const html = scriptsToFiles(readFileSync(page, "utf8"), (name, script) =>
    writeFileSync(join(client, "assets", name), script)
  );
  writeFileSync(page, html);
}
