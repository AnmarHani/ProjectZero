/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useEffect, useRef } from "react";
import { combine } from "@atlaskit/pragmatic-drag-and-drop/combine";
import { autoScrollForElements } from "@atlaskit/pragmatic-drag-and-drop-auto-scroll/element";
import { observer } from "mobx-react";
// plane constants
import { ALL_ISSUES } from "@plane/constants";
// types
import type {
  GroupByColumnTypes,
  TGroupedIssues,
  TSubGroupedIssues, // PROJECTZERO-PATCH(WG2)
  TIssue,
  IIssueDisplayProperties,
  TIssueMap,
  TIssueGroupByOptions,
  TIssueOrderByOptions,
  IGroupByColumn,
  TIssueKanbanFilters,
} from "@plane/types";
// components
import { MultipleSelectGroup } from "@/components/core/multiple-select";
// hooks
import { useIssueStoreType } from "@/hooks/use-issue-layout-store";
// plane web components
import { IssueBulkOperationsRoot } from "@/components/issues/bulk-operations";
// plane web hooks
import { useBulkOperationStatus } from "@/hooks/use-bulk-operation-status";
// utils
import type { GroupDropLocation } from "../utils";
import { getGroupByColumns, isWorkspaceLevel, isSubGrouped } from "../utils";
import { useFieldGroupColumns } from "@/projectzero/components/field-groups/columns"; // PROJECTZERO-PATCH(WG1)
import { ListGroup } from "./list-group";
import type { TRenderQuickActions } from "./list-view-types";

export interface IList {
  groupedIssueIds: TGroupedIssues | TSubGroupedIssues; // PROJECTZERO-PATCH(WG2)
  issuesMap: TIssueMap;
  group_by: TIssueGroupByOptions | null;
  sub_group_by?: TIssueGroupByOptions | null; // PROJECTZERO-PATCH(WG2)
  orderBy: TIssueOrderByOptions | undefined;
  updateIssue: ((projectId: string | null, issueId: string, data: Partial<TIssue>) => Promise<void>) | undefined;
  quickActions: TRenderQuickActions;
  displayProperties: IIssueDisplayProperties | undefined;
  enableIssueQuickAdd: boolean;
  showEmptyGroup?: boolean;
  canEditProperties: (projectId: string | undefined) => boolean;
  quickAddCallback?: (projectId: string | null | undefined, data: TIssue) => Promise<TIssue | undefined>;
  disableIssueCreation?: boolean;
  handleOnDrop: (source: GroupDropLocation, destination: GroupDropLocation) => Promise<void>;
  addIssuesToView?: (issueIds: string[]) => Promise<TIssue>;
  isCompletedCycle?: boolean;
  loadMoreIssues: (groupId?: string, subGroupId?: string) => void; // PROJECTZERO-PATCH(WG2)
  handleCollapsedGroups: (value: string) => void;
  handleCollapsedSubGroups?: (groupId: string, subGroupId: string) => void; // PROJECTZERO-PATCH(WG2)
  collapsedGroups: TIssueKanbanFilters;
  isEpic?: boolean;
}

export const List = observer(function List(props: IList) {
  const {
    groupedIssueIds,
    issuesMap,
    group_by,
    sub_group_by = null, // PROJECTZERO-PATCH(WG2)
    orderBy,
    updateIssue,
    quickActions,
    displayProperties,
    enableIssueQuickAdd,
    showEmptyGroup,
    canEditProperties,
    quickAddCallback,
    disableIssueCreation,
    handleOnDrop,
    addIssuesToView,
    isCompletedCycle = false,
    loadMoreIssues,
    handleCollapsedGroups,
    handleCollapsedSubGroups, // PROJECTZERO-PATCH(WG2)
    collapsedGroups,
    isEpic = false,
  } = props;

  const storeType = useIssueStoreType();
  // plane web hooks
  const isBulkOperationsEnabled = useBulkOperationStatus();

  const containerRef = useRef<HTMLDivElement | null>(null);

  const fieldGroups = useFieldGroupColumns(group_by, groupedIssueIds); // PROJECTZERO-PATCH(WG1)
  const groups =
    fieldGroups ?? // PROJECTZERO-PATCH(WG1)
    getGroupByColumns({
      groupBy: group_by as GroupByColumnTypes,
      includeNone: true,
      isWorkspaceLevel: isWorkspaceLevel(storeType),
      isEpic: isEpic,
    });
  // PROJECTZERO-PATCH(WG2) begin
  const fieldSubGroups = useFieldGroupColumns(sub_group_by, groupedIssueIds, "sub");
  const subGroups = sub_group_by
    ? (fieldSubGroups ??
      getGroupByColumns({
        groupBy: sub_group_by as GroupByColumnTypes,
        includeNone: true,
        isWorkspaceLevel: isWorkspaceLevel(storeType),
        isEpic: isEpic,
      }))
    : undefined;
  // PROJECTZERO-PATCH(WG2) end

  // Enable Auto Scroll for Main Kanban
  useEffect(() => {
    const element = containerRef.current;

    if (!element) return;

    return combine(
      autoScrollForElements({
        element,
      })
    );
  }, [containerRef]);

  if (!groups) return null;

  const getGroupIndex = (groupId: string | undefined) => groups.findIndex(({ id }) => id === groupId);

  // PROJECTZERO-PATCH(WG2) begin
  const is_list = group_by === null;
  // PROJECTZERO-PATCH(WG2) end

  // create groupIds array and entities object for bulk ops
  const groupIds = groups.map((g) => g.id);
  const orderedGroups: Record<string, string[]> = {};
  groupIds.forEach((gID) => {
    orderedGroups[gID] = [];
  });
  let entities: Record<string, string[]> = {};

  if (is_list) {
    entities = Object.assign(orderedGroups, {
      [groupIds[0]]: (groupedIssueIds as TGroupedIssues)[ALL_ISSUES] ?? [], // PROJECTZERO-PATCH(WG2)
    });
  } else if (!isSubGrouped(groupedIssueIds as TGroupedIssues)) {
    entities = Object.assign(orderedGroups, { ...(groupedIssueIds as TGroupedIssues) }); // PROJECTZERO-PATCH(WG2)
  } else {
    entities = orderedGroups;
  }
  return (
    <div className="relative flex size-full flex-col">
      {groups && (
        <MultipleSelectGroup
          containerRef={containerRef}
          entities={entities}
          disabled={!isBulkOperationsEnabled || isEpic}
        >
          {(helpers) => (
            <>
              <div
                ref={containerRef}
                className="vertical-scrollbar relative scrollbar-lg size-full overflow-auto bg-surface-1"
              >
                {groups.map((group: IGroupByColumn) => {
                  // PROJECTZERO-PATCH(WG2) begin
                  const rawGroupIssues = groupedIssueIds?.[group.id];
                  const isNested = Boolean(sub_group_by && subGroups);
                  const flatGroupIssueIds = !isNested && Array.isArray(rawGroupIssues) ? rawGroupIssues : undefined;
                  const subGroupedIssueIds =
                    isNested && rawGroupIssues && !Array.isArray(rawGroupIssues) ? rawGroupIssues : undefined;
                  // PROJECTZERO-PATCH(WG2) end
                  return (
                    <ListGroup
                      key={group.id}
                      groupIssueIds={flatGroupIssueIds} // PROJECTZERO-PATCH(WG2)
                      subGroupedIssueIds={subGroupedIssueIds} // PROJECTZERO-PATCH(WG2)
                      issuesMap={issuesMap}
                      group_by={group_by}
                      sub_group_by={sub_group_by} // PROJECTZERO-PATCH(WG2)
                      subGroups={subGroups} // PROJECTZERO-PATCH(WG2)
                      group={group}
                      updateIssue={updateIssue}
                      quickActions={quickActions}
                      orderBy={orderBy}
                      getGroupIndex={getGroupIndex}
                      handleOnDrop={handleOnDrop}
                      displayProperties={displayProperties}
                      enableIssueQuickAdd={enableIssueQuickAdd}
                      showEmptyGroup={showEmptyGroup}
                      canEditProperties={canEditProperties}
                      quickAddCallback={quickAddCallback}
                      disableIssueCreation={disableIssueCreation}
                      addIssuesToView={addIssuesToView}
                      isCompletedCycle={isCompletedCycle}
                      loadMoreIssues={loadMoreIssues}
                      containerRef={containerRef}
                      selectionHelpers={helpers}
                      handleCollapsedGroups={handleCollapsedGroups}
                      handleCollapsedSubGroups={handleCollapsedSubGroups} // PROJECTZERO-PATCH(WG2)
                      collapsedGroups={collapsedGroups}
                      isEpic={isEpic}
                    />
                  );
                })}
              </div>

              <IssueBulkOperationsRoot selectionHelpers={helpers} />
            </>
          )}
        </MultipleSelectGroup>
      )}
    </div>
  );
});
