/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { FC } from "react";
import { useCallback, useEffect } from "react";
import { observer } from "mobx-react";
import { useParams } from "next/navigation";
// plane constants
import { EIssueFilterType, EUserPermissions, EUserPermissionsLevel } from "@plane/constants";
// types
import type { EIssuesStoreType, GroupByColumnTypes, TGroupedIssues, TIssueKanbanFilters } from "@plane/types";
import { EIssueLayoutTypes } from "@plane/types";
// constants
// hooks
import { useIssues } from "@/hooks/store/use-issues";
import { useUserPermissions } from "@/hooks/store/user";
// hooks
import { useGroupIssuesDragNDrop } from "@/hooks/use-group-dragndrop";
import { useIssueStoreType } from "@/hooks/use-issue-layout-store";
import { useFieldDisplay, useFieldRefresh } from "@/projectzero/components/field-grouping/use-field-display"; // PROJECTZERO-PATCH(WG1)
import { useIssuesActions } from "@/hooks/use-issues-actions";
// components
import { IssueLayoutHOC } from "../issue-layout-HOC";
import { List } from "./default";
// types
import type { IQuickActionProps, TRenderQuickActions } from "./list-view-types";
import { areSameGroupFamily, nestedSubGroupKey } from "@/projectzero/components/field-groups/due-date"; // PROJECTZERO-PATCH(WG2)

type ListStoreType =
  | EIssuesStoreType.PROJECT
  | EIssuesStoreType.MODULE
  | EIssuesStoreType.CYCLE
  | EIssuesStoreType.PROJECT_VIEW
  | EIssuesStoreType.PROFILE
  | EIssuesStoreType.ARCHIVED
  | EIssuesStoreType.WORKSPACE_DRAFT
  | EIssuesStoreType.TEAM
  | EIssuesStoreType.TEAM_VIEW
  | EIssuesStoreType.EPIC;

interface IBaseListRoot {
  QuickActions: FC<IQuickActionProps>;
  addIssuesToView?: (issueIds: string[]) => Promise<any>;
  canEditPropertiesBasedOnProject?: (projectId: string) => boolean;
  viewId?: string | undefined;
  isCompletedCycle?: boolean;
  isEpic?: boolean;
}
export const BaseListRoot = observer(function BaseListRoot(props: IBaseListRoot) {
  const {
    QuickActions,
    viewId,
    addIssuesToView,
    canEditPropertiesBasedOnProject,
    isCompletedCycle = false,
    isEpic = false,
  } = props;
  // router
  const storeType = useIssueStoreType() as ListStoreType;
  //stores
  const { issuesFilter, issues } = useIssues(storeType);
  const {
    fetchIssues,
    fetchNextIssues,
    quickAddIssue,
    updateIssue,
    removeIssue,
    removeIssueFromView,
    archiveIssue,
    restoreIssue,
  } = useIssuesActions(storeType);
  // mobx store
  const { allowPermissions } = useUserPermissions();
  const { issueMap } = useIssues();

  const displayFilters = useFieldDisplay(issuesFilter?.issueFilters?.displayFilters); // PROJECTZERO-PATCH(WG1)
  const displayProperties = issuesFilter?.issueFilters?.displayProperties;
  const orderBy = displayFilters?.order_by || undefined;

  const group_by = (displayFilters?.group_by || null) as GroupByColumnTypes | null; // PROJECTZERO-PATCH(WG1)
  // PROJECTZERO-PATCH(WG2) begin
  const seenSubGroupBy = (displayFilters?.sub_group_by || null) as GroupByColumnTypes | null;
  const sub_group_by = !group_by || areSameGroupFamily(group_by, seenSubGroupBy) ? null : seenSubGroupBy;
  // PROJECTZERO-PATCH(WG2) end
  const showEmptyGroup = displayFilters?.show_empty_groups ?? false;

  const { workspaceSlug, projectId } = useParams();
  const { updateFilters } = useIssuesActions(storeType);
  const collapsedGroups =
    issuesFilter?.issueFilters?.kanbanFilters || ({ group_by: [], sub_group_by: [] } as TIssueKanbanFilters);

  // PROJECTZERO-PATCH(WG2) begin
  const perPageCount = sub_group_by ? 10 : group_by ? 50 : 100; // PROJECTZERO-PATCH(WG1)
  useFieldRefresh(displayFilters, fetchIssues, viewId, true, perPageCount); // PROJECTZERO-PATCH(WG1)
  useEffect(() => {
    fetchIssues("init-loader", { canGroup: true, perPageCount }, viewId);
  }, [fetchIssues, storeType, perPageCount, group_by, sub_group_by, viewId]);
  // PROJECTZERO-PATCH(WG2) end

  const groupedIssueIds = issues?.groupedIssueIds as TGroupedIssues | undefined;
  // auth
  const isEditingAllowed = allowPermissions(
    [EUserPermissions.ADMIN, EUserPermissions.MEMBER],
    EUserPermissionsLevel.PROJECT
  );
  const { enableInlineEditing, enableQuickAdd, enableIssueCreation } = issues?.viewFlags || {};

  // PROJECTZERO-PATCH(WG2) begin
  const canEditProperties = useCallback(
    (targetProjectId: string | undefined) => {
      const isEditingAllowedBasedOnProject =
        canEditPropertiesBasedOnProject && targetProjectId
          ? canEditPropertiesBasedOnProject(targetProjectId)
          : isEditingAllowed;

      return !!enableInlineEditing && isEditingAllowedBasedOnProject;
    },
    [canEditPropertiesBasedOnProject, enableInlineEditing, isEditingAllowed]
  );
  // PROJECTZERO-PATCH(WG2) end

  const handleOnDrop = useGroupIssuesDragNDrop(storeType, orderBy, group_by);

  const renderQuickActions: TRenderQuickActions = useCallback(
    ({ issue, parentRef }) => (
      <QuickActions
        parentRef={parentRef}
        issue={issue}
        handleDelete={async () => removeIssue(issue.project_id, issue.id)}
        handleUpdate={async (data) => updateIssue && updateIssue(issue.project_id, issue.id, data)}
        handleRemoveFromView={async () => removeIssueFromView && removeIssueFromView(issue.project_id, issue.id)}
        handleArchive={async () => archiveIssue && archiveIssue(issue.project_id, issue.id)}
        handleRestore={async () => restoreIssue && restoreIssue(issue.project_id, issue.id)}
        readOnly={!canEditProperties(issue.project_id ?? undefined) || isCompletedCycle}
      />
    ),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [isCompletedCycle, canEditProperties, removeIssue, updateIssue, removeIssueFromView, archiveIssue, restoreIssue]
  );

  // PROJECTZERO-PATCH(WG2) begin
  const loadMoreIssues = useCallback(
    (groupId?: string, subGroupId?: string) => {
      fetchNextIssues(groupId, subGroupId);
    },
    [fetchNextIssues]
  );
  // PROJECTZERO-PATCH(WG2) end

  // kanbanFilters and EIssueFilterType.KANBAN_FILTERS are used because the state is shared between kanban view and list view
  const handleCollapsedGroups = useCallback(
    (value: string) => {
      if (workspaceSlug) {
        // PROJECTZERO-PATCH(WG2) begin
        let nextCollapsedGroups = issuesFilter?.issueFilters?.kanbanFilters?.group_by || [];
        if (nextCollapsedGroups.includes(value)) {
          nextCollapsedGroups = nextCollapsedGroups.filter((_value) => _value != value);
        } else {
          nextCollapsedGroups.push(value);
        }
        updateFilters(projectId?.toString() ?? "", EIssueFilterType.KANBAN_FILTERS, {
          group_by: nextCollapsedGroups,
        } as TIssueKanbanFilters);
        // PROJECTZERO-PATCH(WG2) end
      }
    },
    [workspaceSlug, issuesFilter, projectId, updateFilters]
  );

  // PROJECTZERO-PATCH(WG2) begin
  const handleCollapsedSubGroups = useCallback(
    (groupId: string, subGroupId: string) => {
      if (workspaceSlug) {
        const key = nestedSubGroupKey(groupId, subGroupId);
        let collapsedSubGroups = issuesFilter?.issueFilters?.kanbanFilters?.sub_group_by || [];
        if (collapsedSubGroups.includes(key)) {
          collapsedSubGroups = collapsedSubGroups.filter((_value) => _value !== key);
        } else {
          collapsedSubGroups = [...collapsedSubGroups, key];
        }
        updateFilters(projectId?.toString() ?? "", EIssueFilterType.KANBAN_FILTERS, {
          sub_group_by: collapsedSubGroups,
        } as TIssueKanbanFilters);
      }
    },
    [workspaceSlug, issuesFilter, projectId, updateFilters]
  );
  // PROJECTZERO-PATCH(WG2) end

  return (
    <IssueLayoutHOC layout={EIssueLayoutTypes.LIST}>
      <div className={`relative size-full bg-surface-2`}>
        <List
          issuesMap={issueMap}
          displayProperties={displayProperties}
          group_by={group_by}
          sub_group_by={sub_group_by} // PROJECTZERO-PATCH(WG2)
          orderBy={orderBy}
          updateIssue={updateIssue}
          quickActions={renderQuickActions}
          groupedIssueIds={groupedIssueIds ?? {}}
          loadMoreIssues={loadMoreIssues}
          showEmptyGroup={showEmptyGroup}
          quickAddCallback={quickAddIssue}
          enableIssueQuickAdd={!!enableQuickAdd}
          canEditProperties={canEditProperties}
          disableIssueCreation={!enableIssueCreation || !isEditingAllowed}
          addIssuesToView={addIssuesToView}
          isCompletedCycle={isCompletedCycle}
          handleOnDrop={handleOnDrop}
          handleCollapsedGroups={handleCollapsedGroups}
          handleCollapsedSubGroups={handleCollapsedSubGroups} // PROJECTZERO-PATCH(WG2)
          collapsedGroups={collapsedGroups}
          isEpic={isEpic}
        />
      </div>
    </IssueLayoutHOC>
  );
});
