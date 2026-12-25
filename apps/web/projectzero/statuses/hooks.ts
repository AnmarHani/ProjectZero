// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import useSWR from "swr";
import { useTranslation } from "@plane/i18n";
import { statusSetService } from "./status-set.service";
import type { TStatusPlace } from "./status-set.service";

export function useStatusSets(place: TStatusPlace, enabled = true) {
  const { currentLocale } = useTranslation();
  return useSWR(enabled ? ["pz-status-sets", JSON.stringify(place), currentLocale] : null, () =>
    statusSetService.list(place)
  );
}

export function useProjectStatusSet(project: string) {
  const { currentLocale } = useTranslation();
  return useSWR(["pz-project-status-set", project, currentLocale], () => statusSetService.current(project));
}
