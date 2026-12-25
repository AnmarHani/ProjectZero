/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

// Components
export { TranslationProvider } from "./provider";

// Hooks
export { useTranslation } from "./hooks/use-translation";
export type { TTranslationStore } from "./hooks/use-translation";

// Types
export type { TLanguage, ILanguageOption } from "./types";
export type { TTranslationKeys } from "./types";
export type { TNamespace } from "./constants/namespaces";

// Utilities
export { setLanguage } from "./core/set-language";
export { initPromise } from "./core";
// PROJECTZERO-PATCH(W7) begin
export { getDirection, onLanguage, registerCatalogueLoader } from "./core";
export { registerTextRewrite } from "./projectzero/format";
export { isArabic, literal, onLiteral, setLiteralLanguage } from "./projectzero/literals/literal";
export { LanguageScope } from "./projectzero/scope";
export { reword, rewordCatalogue } from "./projectzero/words";
// PROJECTZERO-PATCH(W7) end

// Constants
export { FALLBACK_LANGUAGE, SUPPORTED_LANGUAGES, LANGUAGE_STORAGE_KEY } from "./constants/language";
