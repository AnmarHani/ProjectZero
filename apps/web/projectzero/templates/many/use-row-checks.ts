// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import useSWR from "swr";
import { useTranslation } from "@plane/i18n";
import { useUser } from "@/hooks/store/user";
import useDebounce from "@/hooks/use-debounce";
import { templateService } from "../../services/template.service";
import type { TUse, TPreview, TPlanProblem } from "../../services/template.service";

export type Check = Partial<TPreview["rows"][number]> & { problems: TPlanProblem[] };

/** A batch must be checked together: cycle collisions, repeated codes and total limits span rows. */
export function useRowChecks(id: string, body: TUse | null, positions: number[], preview: number | null) {
  const { data: me } = useUser();
  const { currentLocale } = useTranslation();
  const index = preview === null ? -1 : positions.indexOf(preview);
  const detail = index < 0 ? undefined : index;
  const request = body && JSON.stringify(body);
  const delayed = useDebounce(request, 400);
  const active = request && delayed === request;
  const { data, error, isValidating, mutate } = useSWR(
    active ? ["pz-many", me?.id, id, currentLocale, delayed, detail] : null,
    () => templateService.previewMany(id, JSON.parse(delayed!), detail),
    { keepPreviousData: false, shouldRetryOnError: false }
  );
  const checks: Record<number, Check> = {};
  if (active && !error && data)
    data.rows.forEach((check, i) => {
      checks[positions[i]] = check;
    });
  const loading = !!body && (!active || isValidating || (!error && !data));
  return {
    checks,
    plan: active && !error ? data?.plan : null,
    error,
    loading,
    retry: mutate,
    ready: !!active && !loading && !error && data?.rows.length === positions.length && data.rows.every((row) => row.ok),
  };
}
