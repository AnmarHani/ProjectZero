// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useMemo } from "react";
import { useAccess } from "@/projectzero/store/use-access";
import { useCatalogue, usePlaces } from "../flow/choices";
import type { Kinds } from "../flow/graph";
import { ORGANIZATION, placeOf, scopeKey, type Choice } from "../model";
import { useWords } from "../use-words";

/** Where the reader manages automations, by name, with the pictures of the steps. */
export function useManagedPlaces() {
  const { t } = useWords();
  const { me, can } = useAccess();
  const { data, error, mutate } = usePlaces();
  const places = useMemo(() => {
    if (!data || !me) return null;
    const all: Choice[] = can("org.settings.manage")
      ? [{ id: ORGANIZATION, name: t("pz-automation:organization") }]
      : [];
    all.push(...data.projects.filter(({ id }) => can("project.automation.manage", { project: id })));
    for (const { id, name } of data.departments ?? [])
      if (can("dept.settings.manage", { department: id }))
        all.push({ id: scopeKey({ department: id }), name: t("pz-automation:department", { name }) });
    return all;
  }, [data, me, can, t]);
  // The widest place has all steps, so that each one has its picture.
  const widest = places?.find(({ id }) => id === ORGANIZATION || id.startsWith("department:")) ?? places?.[0];
  const { catalogue } = useCatalogue(widest ? placeOf(widest.id) : null);
  const kinds: Kinds = useMemo(() => new Map(catalogue?.steps.map((kind) => [kind.kind, kind])), [catalogue]);
  return { places, kinds, error: error as unknown, reload: () => void mutate() };
}
