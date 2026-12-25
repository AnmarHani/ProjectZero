/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import i18n from "i18next";
import { initReactI18next } from "react-i18next";
import resourcesToBackend from "i18next-resources-to-backend";
import { SUPPORTED_LANGUAGES, FALLBACK_LANGUAGE, LANGUAGE_STORAGE_KEY } from "../constants/language";
import { NAMESPACES, DEFAULT_NAMESPACE } from "../constants/namespaces";
// PROJECTZERO-PATCH(W7) begin
import { addCatalogues, applyDirection, PROJECTZERO_NAMESPACE } from "../projectzero/catalogue";
import type { TCatalogues } from "../projectzero/catalogue";
import { formatOptions, ProjectZeroFormat } from "../projectzero/format";
import { loadLiterals, setLiteralLanguage } from "../projectzero/literals/literal";
import { rewordCatalogue } from "../projectzero/words";
// PROJECTZERO-PATCH(W7) end

import type { i18n as I18nInstance } from "i18next";

// oxlint-disable-next-line import/no-named-as-default-member -- PROJECTZERO-PATCH(W7): Plane's own line, checked since this file is patched
export const i18nInstance: I18nInstance = i18n.createInstance();

i18nInstance
  .use(ProjectZeroFormat) // PROJECTZERO-PATCH(W7)
  .use(initReactI18next)
  // PROJECTZERO-PATCH(W7) begin
  .use(
    resourcesToBackend((language: string, namespace: string) =>
      import(`../locales/${language}/${namespace}.json`).then((texts) =>
        rewordCatalogue(language, namespace, texts.default ?? texts)
      )
    )
  );
// PROJECTZERO-PATCH(W7) end

// PROJECTZERO-PATCH(W7) begin
i18nInstance.on("languageChanged", (language) => {
  setLiteralLanguage(language);
  applyDirection(i18nInstance, language);
});

// `init` calls it as well. A namespace would also load the English texts for an Arabic page, which never shows them.
const changeLanguage = i18nInstance.changeLanguage.bind(i18nInstance);
i18nInstance.changeLanguage = async (language, done) => {
  await loadLiterals(language ?? initialLng).catch(() => {});
  return changeLanguage(language, done);
};

/** Calls the listener with the language of the page, now and at every change, before the page is drawn again. */
export const onLanguage = (listener: (language: string) => void): void => {
  listener(i18nInstance.resolvedLanguage ?? i18nInstance.language ?? initialLng);
  i18nInstance.on("languageChanged", listener);
};

/** Our texts. Call it before the first page is drawn. */
export const registerCatalogueLoader = (load: () => TCatalogues): void => addCatalogues(i18nInstance, load());

export const getDirection = (language: string): "ltr" | "rtl" => i18nInstance.dir(language);
// PROJECTZERO-PATCH(W7) end

const initialLng =
  typeof window !== "undefined" ? localStorage.getItem(LANGUAGE_STORAGE_KEY) || FALLBACK_LANGUAGE : FALLBACK_LANGUAGE;

export const initPromise = i18nInstance
  .init({
    lng: initialLng,
    fallbackLng: FALLBACK_LANGUAGE,
    supportedLngs: SUPPORTED_LANGUAGES.map((l) => l.value),
    ns: NAMESPACES,
    defaultNS: DEFAULT_NAMESPACE,
    // fallbackNS ensures all namespaces are searched for any key, so components
    // don't need to pass NAMESPACES to useTranslation (which triggers re-render cascades).
    // PROJECTZERO-PATCH(W7) begin
    fallbackNS: [...NAMESPACES.filter((ns) => ns !== DEFAULT_NAMESPACE), PROJECTZERO_NAMESPACE],
    i18nFormat: formatOptions,
    showSupportNotice: false,
    // PROJECTZERO-PATCH(W7) end
    partialBundledLanguages: true,
    keySeparator: ".",
    nsSeparator: false,
    interpolation: { escapeValue: false },
    returnNull: false,
    returnEmptyString: false,
    // Pinned explicitly even though it's the default - i18next-icu intercepts the
    // format pipeline and returns raw objects regardless of this flag, so the runtime
    // guard in useTranslation is what actually prevents React crashes. Documenting
    // intent here so this isn't accidentally flipped.
    returnObjects: false,
    react: { useSuspense: false },
  })
  // Eagerly pre-load all namespaces for the initial language so they're cached
  // before any component renders. This prevents the re-render cascade that occurs
  // when react-i18next triggers concurrent async loads for unloaded namespaces.
  .then(() => i18nInstance.loadNamespaces(NAMESPACES));
