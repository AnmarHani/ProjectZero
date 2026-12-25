// SPDX-License-Identifier: AGPL-3.0-only

import { useMemo } from "react";
import { useTranslation } from "@plane/i18n";

/** Every currency, with its code and its name in the language of the reader. */
export const useCurrencies = () => {
  const { currentLocale } = useTranslation();
  return useMemo(() => {
    const names = new Intl.DisplayNames(currentLocale, { type: "currency" });
    return Intl.supportedValuesOf("currency").map((code) => ({ code, label: `${code} · ${names.of(code)}` }));
  }, [currentLocale]);
};
