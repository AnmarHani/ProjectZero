// SPDX-License-Identifier: AGPL-3.0-only

import { readFileSync } from "node:fs";
import type { Language } from "./studio.ts";

const HOMES = ["../../../apps/web/projectzero/i18n", "../../i18n/src/locales"];
/** A key of the app's texts, or what a person writes: in English and in Arabic. */
export type Say = (key: string | readonly [string, string]) => string;

/** The texts of the app, as `say("pz-dashboards:new")` or, for Plane's own, `say("common:save")`. */
export function words(language: Language): Say {
  return (key) => {
    if (typeof key !== "string") return key[language === "ar" ? 1 : 0];
    const [space, path] = key.split(":");
    const [home, name] = space.startsWith("pz-") ? [HOMES[0], space.slice(3)] : [HOMES[1], space];
    const all = JSON.parse(readFileSync(new URL(`${home}/${language}/${name}.json`, import.meta.url), "utf8"));
    const found: unknown =
      all[path] ?? path.split(".").reduce((part: Record<string, unknown>, step) => part?.[step] as never, all);
    if (typeof found !== "string") throw new Error(`No text ${key}`);
    return found;
  };
}
