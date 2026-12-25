// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useLayoutEffect, useMemo, useRef, useState } from "react";
import { runInAction } from "mobx";
import { useSearchParams } from "react-router";
import { TextButton } from "@makeplane/propel/components/text-button";
import { useTranslation } from "@plane/i18n";
import { EIssueLayoutTypes, EIssuesStoreType } from "@plane/types";
import type { TWorkItemFilterExpression } from "@plane/types";
import { getComputedDisplayFilters, getComputedDisplayProperties } from "@plane/utils";
import { useIssues } from "@/hooks/store/use-issues";
import { useUser } from "@/hooks/store/user";
import { hasFieldCondition, hasVisibleFieldKeys } from "@/projectzero/filters/visible-fields";
import { installVisit, readListFilter } from "./find-visit";

type Scope = EIssuesStoreType.PROJECT | EIssuesStoreType.GLOBAL;

/** A linked result uses the same list, controls and pagination as any visit. No call to save user filters. */
export function useFindVisit(scope: Scope, slug?: string, id?: string) {
  const { t } = useTranslation();
  const user = useUser();
  const userId = user.data?.id;
  const [params, setParams] = useSearchParams();
  const {
    issuesFilter: { filters },
    issues,
  } = useIssues(scope);
  const workspace = scope === EIssuesStoreType.GLOBAL;
  const raw = !workspace || id === "all-issues" ? params.get("pz_filter") : null;
  const linked = useMemo(() => {
    const richFilters = readListFilter(raw);
    if (!richFilters || !slug || !id || !userId) return;
    return { id, slug, richFilters, user: userId };
  }, [id, slug, raw, userId]);
  const [installed, setInstalled] = useState<typeof linked>();
  const active = useRef<typeof linked>(undefined);
  useLayoutEffect(() => {
    active.current = linked;
    setInstalled(linked);
    if (!linked) return;
    const restore = installVisit(filters, linked.id, {
      richFilters: linked.richFilters,
      displayProperties: getComputedDisplayProperties(),
      displayFilters: getComputedDisplayFilters({
        layout: workspace ? EIssueLayoutTypes.SPREADSHEET : EIssueLayoutTypes.LIST,
        order_by: "-created_at",
        sub_issue: true,
      }),
      kanbanFilters: { group_by: [], sub_group_by: [] },
    });
    return () => {
      active.current = undefined;
      restore(user.data?.id === linked.user);
    };
  }, [linked, filters, workspace, user]);

  const update = (richFilters: TWorkItemFilterExpression) => {
    if (!linked || active.current !== linked || user.data?.id !== linked.user) return;
    runInAction(() => {
      filters[linked.id].richFilters = richFilters;
    });
    void issues.fetchIssuesWithExistingPagination(linked.slug, linked.id, "mutation");
  };
  const reset = () => {
    const next = new URLSearchParams(params);
    next.delete("pz_filter");
    setParams(next, { replace: true });
  };
  return {
    active: !!linked,
    ready: installed === linked,
    key: linked ? [linked.user, raw] : null,
    canQuery:
      !linked || !hasFieldCondition(linked.richFilters) || hasVisibleFieldKeys(linked.user, workspace ? undefined : id),
    update: linked ? update : undefined,
    notice: linked && (
      <div className="flex shrink-0 flex-wrap items-center gap-x-3 border-b border-subtle bg-layer-1 px-page-x py-1 text-body-xs-regular text-secondary">
        <span>{t("pz-assistant:find.temporary")}</span>
        <TextButton size="md" variant="primary" label={t("pz-assistant:find.reset")} onClick={reset} />
      </div>
    ),
  };
}
