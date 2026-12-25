// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useEffect } from "react";
import type { Dispatch, SetStateAction } from "react";
import useSWR from "swr";
import { useTranslation } from "@plane/i18n";
import useDebounce from "@/hooks/use-debounce";
import { useUser } from "@/hooks/store/user";
import { templateService } from "@/projectzero/services/template.service";
import type { TUse, TVariable } from "@/projectzero/services/template.service";
import { dateRuleOf } from "../variables";

/** A response from a previous project, draft revision or set of answers must never enable Create. */
export function usePlan(id: string, body: TUse | null, revision?: number) {
  const { data: me } = useUser();
  const { currentLocale } = useTranslation();
  const request = body && JSON.stringify(body);
  const asked = useDebounce(request, 300);
  const active = request && asked === request;
  const { data, error, isValidating, mutate } = useSWR(
    active ? ["pz-template-preview", me?.id, currentLocale, id, revision, asked] : null,
    () => templateService.preview(id, JSON.parse(asked!) as TUse),
    { keepPreviousData: false }
  );
  const plan = active && !error ? data?.plan : undefined;
  const loading = !!body && (!active || isValidating || (!plan && !error));
  return { plan, problems: plan?.problems ?? [], leftOut: plan?.left_out ?? [], loading, error, retry: mutate };
}

export function useDateDefaults(
  variables: TVariable[],
  start: string | null,
  chosen: Set<string>,
  setValues: Dispatch<SetStateAction<Record<string, unknown>>>
) {
  useEffect(() => {
    let current = true;
    for (const variable of variables) {
      const rule = dateRuleOf(variable);
      if (!rule || chosen.has(variable.key)) continue;
      void templateService
        .dateOf(rule, start)
        .then((date) => {
          if (current && date && !chosen.has(variable.key))
            setValues((now) => (now[variable.key] === date ? now : { ...now, [variable.key]: date }));
          return date;
        })
        .catch(() => null);
    }
    return () => {
      current = false;
    };
  }, [variables, start, chosen, setValues]);
}
