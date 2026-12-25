/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import React, { useMemo } from "react";
import { observer } from "mobx-react";
import { useParams } from "next/navigation";
import useSWR from "swr";
// plane imports
import { ISSUE_DISPLAY_FILTERS_BY_PAGE } from "@plane/constants";
// PROJECTZERO-PATCH(W24) begin
import { ViewListLoader } from "@/components/ui/loader/view-list-loader";
import { isClosedView } from "@/projectzero/components/views/access";
import { ViewUnavailable } from "@/projectzero/components/views/view-unavailable";
// PROJECTZERO-PATCH(W24) end
import type { EIssueLayoutTypes } from "@plane/types";
import { EIssuesStoreType, STATIC_VIEW_TYPES } from "@plane/types";
// assets
// components
import { IssuePeekOverview } from "@/components/issues/peek-overview";
import { WorkLayout } from "@/projectzero/work-surfaces/layout"; // PROJECTZERO-PATCH(W38)
import { useUser } from "@/hooks/store/user"; // PROJECTZERO-PATCH(W38)
import { WorkspaceLevelWorkItemFiltersHOC } from "@/components/work-item-filters/filters-hoc/workspace-level";
import { LimitedViewNotice } from "@/projectzero/components/views/limited-view-notice"; // PROJECTZERO-PATCH(W24)
import { allowedControls } from "@/projectzero/components/views/controls"; // PROJECTZERO-PATCH(W42)
import { WorkItemFiltersRow } from "@/components/work-item-filters/filters-row";
// hooks
import { useGlobalView } from "@/hooks/store/use-global-view";
import { useIssues } from "@/hooks/store/use-issues";
import { useFindVisit } from "@/projectzero/assistant/use-find-visit"; // PROJECTZERO-PATCH(W34)
import { IssuesStoreContext } from "@/hooks/use-issue-layout-store";
import { useWorkspaceIssueProperties } from "@/hooks/use-workspace-issue-properties";

type Props = {
  isDefaultView: boolean;
  isLoading?: boolean;
  toggleLoading: (value: boolean) => void;
};

export const AllIssueLayoutRoot = observer(function AllIssueLayoutRoot(props: Props) {
  const { isDefaultView, isLoading = false, toggleLoading } = props;
  // router
  const { workspaceSlug: routerWorkspaceSlug, globalViewId: routerGlobalViewId } = useParams();
  const workspaceSlug = routerWorkspaceSlug ? routerWorkspaceSlug.toString() : undefined;
  const globalViewId = routerGlobalViewId ? routerGlobalViewId.toString() : undefined;
  // search params
  const { data: user } = useUser(); // PROJECTZERO-PATCH(W38)
  const visit = useFindVisit(EIssuesStoreType.GLOBAL, workspaceSlug, globalViewId); // PROJECTZERO-PATCH(W34)
  // store hooks
  const {
    issuesFilter: { filters, fetchFilters, updateFilterExpression },
    issues: { clear }, // PROJECTZERO-PATCH(W38)
  } = useIssues(EIssuesStoreType.GLOBAL);
  const { fetchAllGlobalViews, getViewDetailsById } = useGlobalView();
  // Derived values
  const viewDetails = globalViewId ? getViewDetailsById(globalViewId) : undefined;
  const workItemFilters = globalViewId ? filters?.[globalViewId] : undefined;
  const activeLayout: EIssueLayoutTypes | undefined = workItemFilters?.displayFilters?.layout;
  // Determine initial work item filters based on view type and availability
  const initialWorkItemFilters = useMemo(() => {
    if (!globalViewId) return undefined;

    const isStaticView = STATIC_VIEW_TYPES.includes(globalViewId);
    const hasViewDetails = Boolean(viewDetails);

    if (!isStaticView && !hasViewDetails) return undefined;

    return {
      displayFilters: workItemFilters?.displayFilters,
      displayProperties: workItemFilters?.displayProperties,
      kanbanFilters: workItemFilters?.kanbanFilters,
      richFilters: (visit.active ? workItemFilters?.richFilters : viewDetails?.rich_filters) ?? {}, // PROJECTZERO-PATCH(W34)
    };
  }, [globalViewId, viewDetails, workItemFilters, visit.active]); // PROJECTZERO-PATCH(W34)

  // Custom hooks
  useWorkspaceIssueProperties(workspaceSlug);

  // Fetch global views
  useSWR(
    workspaceSlug && user ? ["workspace-global-views", workspaceSlug, user.id] : null, // PROJECTZERO-PATCH(W38)
    async () => {
      if (workspaceSlug) {
        await fetchAllGlobalViews(workspaceSlug);
      }
    },
    { revalidateIfStale: false, revalidateOnFocus: false }
  );

  // PROJECTZERO-PATCH(W38) begin
  // Load the settings first. Each Plane layout owns its initial query, including date ranges and group sizes.
  const {
    data: loaded,
    isValidating,
    error,
    mutate,
  } = useSWR(
    workspaceSlug && globalViewId && user && visit.ready
      ? ["workspace-view-settings", user.id, workspaceSlug, globalViewId, visit.key]
      : null,
    async () => {
      if (!workspaceSlug || !globalViewId) return;
      clear();
      toggleLoading(true);
      try {
        if (!visit.active) await fetchFilters(workspaceSlug, globalViewId);
        return true;
      } finally {
        toggleLoading(false);
      }
    },
    { revalidateOnFocus: false, revalidateOnMount: true, shouldRetryOnError: false, dedupingInterval: 0 }
  );
  // PROJECTZERO-PATCH(W38) end

  // PROJECTZERO-PATCH(W24) begin
  if (!visit.ready) return null; // PROJECTZERO-PATCH(W34)
  if (!workspaceSlug || !globalViewId) return null;
  if (error || (!isDefaultView && loaded && !isValidating && !viewDetails)) {
    return (
      <ViewUnavailable
        workspaceSlug={workspaceSlug}
        retry={error && (isDefaultView || !isClosedView(error)) ? () => void mutate() : undefined}
      />
    );
  }
  if (!loaded || isValidating || isLoading || !workItemFilters || (!isDefaultView && !viewDetails))
    return <ViewListLoader />; // PROJECTZERO-PATCH(W38)
  // PROJECTZERO-PATCH(W24) end

  return (
    <IssuesStoreContext.Provider value={EIssuesStoreType.GLOBAL}>
      <WorkspaceLevelWorkItemFiltersHOC
        enableSaveView
        enableUpdateView
        entityId={globalViewId}
        entityType={EIssuesStoreType.GLOBAL}
        filtersToShowByLayout={ISSUE_DISPLAY_FILTERS_BY_PAGE.my_issues.filters}
        initialWorkItemFilters={initialWorkItemFilters}
        // PROJECTZERO-PATCH(W34) begin
        showOnMount={visit.active || undefined}
        updateFilters={visit.update ?? updateFilterExpression.bind(updateFilterExpression, workspaceSlug, globalViewId)}
        // PROJECTZERO-PATCH(W34) end
        workspaceSlug={workspaceSlug}
      >
        {({ filter: globalWorkItemsFilter }) => (
          <div className="h-full overflow-hidden bg-surface-1">
            <div className="flex h-full w-full flex-col border-b border-strong">
              {/* PROJECTZERO-PATCH(W24) begin */}
              {viewDetails?.pz?.filters_limited && (
                <LimitedViewNotice canSave={globalWorkItemsFilter?.saveViewOptions?.isDisabled === false} />
              )}
              {/* PROJECTZERO-PATCH(W24) end */}
              {visit.notice} {/* PROJECTZERO-PATCH(W34) */}
              {(isDefaultView || allowedControls(viewDetails).has("filters")) && globalWorkItemsFilter && (
                <WorkItemFiltersRow filter={globalWorkItemsFilter} />
              )}{" "}
              {/* PROJECTZERO-PATCH(W42) */}
              {/* PROJECTZERO-PATCH(W38) begin */}
              <div className="relative min-h-0 flex-1 overflow-auto">
                <WorkLayout key={globalViewId} layout={activeLayout} />
              </div>
              {/* PROJECTZERO-PATCH(W38) end */}
            </div>
            {/* peek overview */}
            <IssuePeekOverview />
          </div>
        )}
      </WorkspaceLevelWorkItemFiltersHOC>
    </IssuesStoreContext.Provider>
  );
});
