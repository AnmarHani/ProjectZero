// SPDX-License-Identifier: AGPL-3.0-only

import type { MutableRefObject } from "react";
import { observer } from "mobx-react";
import { ChevronDownOutline, ChevronUpOutline, CircleDashedOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import type { IGroupByColumn, IIssueDisplayProperties, TIssue, TIssueMap } from "@plane/types";
import { IssueBlocksList } from "@/components/issues/issue-layouts/list/blocks-list";
import type { TRenderQuickActions } from "@/components/issues/issue-layouts/list/list-view-types";
import { ListLoaderItemRow } from "@/components/ui/loader/layouts/list-layout-loader";
import { useIssuesStore } from "@/hooks/use-issue-layout-store";
import type { TSelectionHelper } from "@/hooks/use-multiple-select";
import { nestedSubGroupKey } from "./due-date";

interface Props {
  group: IGroupByColumn;
  subGroup: IGroupByColumn;
  issueIds: string[];
  issuesMap: TIssueMap;
  updateIssue: ((projectId: string | null, issueId: string, data: Partial<TIssue>) => Promise<void>) | undefined;
  quickActions: TRenderQuickActions;
  displayProperties: IIssueDisplayProperties | undefined;
  canEditProperties: (projectId: string | undefined) => boolean;
  containerRef: MutableRefObject<HTMLDivElement | null>;
  selectionHelpers: TSelectionHelper;
  showEmptyGroup?: boolean;
  isExpanded: boolean;
  onToggleExpand: () => void;
  loadMoreIssues: (groupId?: string, subGroupId?: string) => void;
  isEpic?: boolean;
}

/** One collapsible sub-group inside an outer List group (2-level nested List view, FR-10.6). */
export const NestedListSubGroup = observer(function NestedListSubGroup(props: Props) {
  const {
    group,
    subGroup,
    issueIds,
    issuesMap,
    updateIssue,
    quickActions,
    displayProperties,
    canEditProperties,
    containerRef,
    selectionHelpers,
    showEmptyGroup = false,
    isExpanded,
    onToggleExpand,
    loadMoreIssues,
    isEpic = false,
  } = props;

  const { t } = useTranslation();
  const {
    issues: { getGroupIssueCount, getPaginationData, getIssueLoader },
  } = useIssuesStore();

  const subGroupIssueCount = getGroupIssueCount(group.id, subGroup.id, false) ?? 0;
  if (!showEmptyGroup && subGroupIssueCount <= 0) return null;

  const nextPageResults = getPaginationData(group.id, subGroup.id)?.nextPageResults;
  const isPaginating = !!getIssueLoader(group.id, subGroup.id);
  const shouldLoadMore = nextPageResults === undefined ? issueIds.length < subGroupIssueCount : !!nextPageResults;
  const cellKey = nestedSubGroupKey(group.id, subGroup.id);

  return (
    <div className="border-b border-subtle last:border-b-0">
      <button
        type="button"
        aria-expanded={isExpanded && subGroupIssueCount > 0}
        aria-label={`${group.name}: ${subGroup.name}`}
        onClick={onToggleExpand}
        className="flex w-full cursor-pointer items-center gap-2 bg-surface-1 py-1.5 ps-5 pe-4 text-start outline-none hover:bg-layer-1-hover focus-visible:ring-2 focus-visible:ring-accent-strong sm:ps-8"
      >
        <span className="flex size-4 shrink-0 items-center justify-center text-tertiary">
          {isExpanded && subGroupIssueCount > 0 ? (
            <ChevronUpOutline className="size-3.5" />
          ) : (
            <ChevronDownOutline className="size-3.5" />
          )}
        </span>
        <span className="grid shrink-0 place-items-center overflow-hidden">
          {subGroup.icon ?? <CircleDashedOutline className="size-3.5 text-tertiary" />}
        </span>
        <span className="min-w-0 truncate text-body-xs-medium text-primary">{subGroup.name}</span>
        <span className="ms-1 shrink-0 text-body-xs-medium text-tertiary">{subGroupIssueCount}</span>
      </button>

      {isExpanded && subGroupIssueCount > 0 && (
        <div className="ms-4 border-s border-subtle ps-2 sm:ms-6 sm:ps-3">
          <IssueBlocksList
            issueIds={issueIds}
            groupId={cellKey}
            issuesMap={issuesMap}
            updateIssue={updateIssue}
            quickActions={quickActions}
            displayProperties={displayProperties}
            canEditProperties={canEditProperties}
            containerRef={containerRef}
            isDragAllowed={false}
            canDropOverIssue={false}
            selectionHelpers={selectionHelpers}
            isEpic={isEpic}
          />
          {shouldLoadMore &&
            (isPaginating ? (
              <ListLoaderItemRow />
            ) : (
              <button
                type="button"
                onClick={() => loadMoreIssues(group.id, subGroup.id)}
                className="relative flex h-11 w-full cursor-pointer items-center gap-2 border-t border-subtle-1 bg-surface-1 px-3 ps-6 text-start text-body-xs-medium text-accent-primary hover:text-accent-secondary hover:underline focus-visible:ring-2 focus-visible:ring-accent-strong focus-visible:outline-none"
              >
                {t("common.load_more")} &darr;
              </button>
            ))}
        </div>
      )}
    </div>
  );
});
