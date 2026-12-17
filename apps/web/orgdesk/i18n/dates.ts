// SPDX-License-Identifier: AGPL-3.0-only

import { setDefaultOptions } from "date-fns";
import { ar } from "date-fns/locale/ar";

/** Plane writes every date with date-fns and names no language. The default one is set here. */
export function setDateLanguage(language: string): void {
  // The first day of the week is the person's own setting, so the Arabic locale does not bring its Saturday.
  const locale = language === "ar" ? { ...ar, options: { ...ar.options, weekStartsOn: 0 as const } } : undefined;
  setDefaultOptions({ locale });
}
