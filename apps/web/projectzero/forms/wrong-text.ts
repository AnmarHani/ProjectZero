// SPDX-License-Identifier: AGPL-3.0-only

import { useCallback } from "react";
import { useTranslation } from "@plane/i18n";
import type { TItem } from "./types";

/** What is wrong with an answer, in words, with the numbers of the question in them. */
export function useWrongText() {
  const { t, currentLocale } = useTranslation();
  return useCallback(
    (item: TItem, code: string) => {
      const limit = (value: TItem["low"]) =>
        item.type === "date" && value
          ? new Date(`${value}T00:00`).toLocaleDateString(`${currentLocale}-u-nu-latn`, { dateStyle: "long" })
          : (value ?? 0);
      return t(`pz-questionnaires:wrong.${code}`, {
        low: limit(item.low),
        high: limit(item.high),
        shortest: item.shortest ?? 0,
        longest: item.longest ?? (item.type === "short_text" ? 1000 : 65536),
      });
    },
    [t, currentLocale]
  );
}
