// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useMemo } from "react";
import { useTranslation } from "@plane/i18n";

/** The usual `t` is another function at every drawing. This one stays the same until the language changes. */
export function useWords() {
  const { t, currentLocale } = useTranslation();
  return useMemo(() => ({ t, currentLocale }), [currentLocale]); // oxlint-disable-line react/exhaustive-deps
}
