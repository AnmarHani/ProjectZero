// SPDX-License-Identifier: AGPL-3.0-only

import { format, getDefaultOptions } from "date-fns";

/**
 * date-fns' `format` in the reader's language, which the app sets as date-fns' default locale.
 * Arabic writes the day before the month and no comma: "Dec 07, 2026" is "7 ديسمبر 2026".
 */
export function formatDate(...[date, token, options]: Parameters<typeof format>): string {
  const isArabic = getDefaultOptions().locale?.code === "ar";
  return format(date, isArabic ? token.replace(/\b(MMMM?) dd?,?/, "d $1") : token, options);
}
