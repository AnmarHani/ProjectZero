// SPDX-License-Identifier: AGPL-3.0-only

import { format, getDefaultOptions } from "date-fns";

/** Whether dates are written in Arabic. */
export const isArabicDate = (): boolean => getDefaultOptions().locale?.code === "ar";

/**
 * date-fns' `format` in the reader's language, which the app sets as date-fns' default locale.
 * Arabic writes the day before the month, no comma, and a space after the time: "Dec 07, 2026 1:34PM" is
 * "7 ديسمبر 2026 1:34 م".
 */
export function formatDate(...[date, token, options]: Parameters<typeof format>): string {
  const arabic = token.replace(/\b(MMMM?) dd?,?/, "d $1").replace(/\Ba$/, " a");
  return format(date, isArabicDate() ? arabic : token, options);
}
