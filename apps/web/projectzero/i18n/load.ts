// SPDX-License-Identifier: AGPL-3.0-only

const FILES = import.meta.glob<Record<string, unknown>>("./{en,ar}/*.json", { eager: true, import: "default" });

/**
 * Our texts, as `{ en: { "pz-people:title": … }, ar: … }`.
 *
 * Plane reads a colon as part of a key, so `t("pz-people:title.short")` looks for "pz-people:title" and then "short".
 */
export function loadProjectZeroCatalogues(): Record<string, Record<string, unknown>> {
  const catalogues: Record<string, Record<string, unknown>> = {};
  for (const [path, texts] of Object.entries(FILES)) {
    const [language, file] = path.slice("./".length).split("/");
    const feature = file.replace(".json", "");
    for (const [key, text] of Object.entries(texts)) {
      (catalogues[language] ??= {})[`pz-${feature}:${key}`] = text;
    }
  }
  return catalogues;
}
