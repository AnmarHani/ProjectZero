// SPDX-License-Identifier: AGPL-3.0-only

import type { i18n } from "i18next";

/** Holds the texts of `apps/web/projectzero/i18n/`. They are searched after Plane's. */
export const PROJECTZERO_NAMESPACE = "projectzero";

export type TCatalogues = Record<string, Record<string, unknown>>;

export function addCatalogues(instance: i18n, catalogues: TCatalogues): void {
  for (const [language, texts] of Object.entries(catalogues)) {
    instance.addResourceBundle(language, PROJECTZERO_NAMESPACE, texts, true, true);
  }
}

/** Tell the browser the language of the page, and the side it starts from. */
export function applyDirection(instance: i18n, language: string): void {
  if (typeof document === "undefined") return;
  document.documentElement.lang = language;
  document.documentElement.dir = instance.dir(language);
}
