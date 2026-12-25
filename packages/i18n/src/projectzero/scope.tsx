// SPDX-License-Identifier: AGPL-3.0-only

import { useMemo } from "react";
import type { ReactNode } from "react";
import { I18nextProvider } from "react-i18next";
import { i18nInstance } from "../core";
import type { TLanguage } from "../types";

/** What stands inside speaks this language, whatever the page around it speaks. */
export function LanguageScope({ language, children }: { language: TLanguage; children: ReactNode }) {
  const instance = useMemo(() => i18nInstance.cloneInstance({ lng: language }), [language]);
  return <I18nextProvider i18n={instance}>{children}</I18nextProvider>;
}
