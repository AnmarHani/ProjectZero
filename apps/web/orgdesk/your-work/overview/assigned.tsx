// SPDX-License-Identifier: AGPL-3.0-only

import { useCallback, useRef } from "react";
import { observer } from "mobx-react";
import { EmptyStateCompact } from "@plane/blocks/empty-state";
import { EUserPermissions, EUserPermissionsLevel } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { EIssuesStoreType } from "@plane/types";
import { IssueBlocksList } from "@/components/issues/issue-layouts/list/blocks-list";
import type { TRenderQuickActions } from "@/components/issues/issue-layouts/list/list-view-types";
import { ProjectIssueQuickActions } from "@/components/issues/issue-layouts/quick-action-dropdowns";
import { ListLoaderItemRow } from "@/components/ui/loader/layouts/list-layout-loader";
import { useIssues } from "@/hooks/store/use-issues";
import { useUserPermissions } from "@/hooks/store/user";
import { useIssuesActions } from "@/hooks/use-issues-actions";
import type { TSelectionHelper } from "@/hooks/use-multiple-select";
import { Panel, PanelError, SeeAll } from "../panel";
import type { TOverviewProps } from "./overview";
import { useAssigned } from "./use-assigned";

const SHOWN = 6;
const PROPERTIES = { key: true, state: true, due_date: true };
const NO_SELECTION: TSelectionHelper = {
  handleClearSelection: () => {},
  handleEntityClick: () => {},
  getIsEntitySelected: () => false,
  getIsEntityActive: () => false,
  handleGroupClick: () => {},
  isGroupSelected: () => "empty",
  isSelectionDisabled: true,
};

/** The first rows of the tab "Assigned to me", drawn by Plane's list. */
export const AssignedToMe = observer(function AssignedToMe({ workspaceSlug, root }: TOverviewProps) {
  const { t } = useTranslation();
  const list = useRef<HTMLDivElement>(null);
  const { issues, total, hasFailed, retry } = useAssigned();
  const { issueMap } = useIssues();
  const { allowPermissions } = useUserPermissions();
  const { updateIssue, removeIssue, archiveIssue } = useIssuesActions(EIssuesStoreType.PROFILE);

  const canEdit = useCallback(
    (projectId: string | undefined) =>
      allowPermissions(
        [EUserPermissions.ADMIN, EUserPermissions.MEMBER],
        EUserPermissionsLevel.PROJECT,
        workspaceSlug,
        projectId
      ),
    [allowPermissions, workspaceSlug]
  );
  const quickActions: TRenderQuickActions = ({ issue, parentRef }) => (
    <ProjectIssueQuickActions
      parentRef={parentRef}
      issue={issue}
      handleDelete={() => removeIssue(issue.project_id, issue.id)}
      handleUpdate={async (data) => updateIssue?.(issue.project_id, issue.id, data)}
      handleArchive={async () => archiveIssue?.(issue.project_id, issue.id)}
      readOnly={!canEdit(issue.project_id ?? undefined)}
    />
  );

  const content = () => {
    if (hasFailed) return <PanelError text={t("od-your-work:assigned.could_not_load")} retry={retry} />;
    if (!issues) return [1, 2, 3].map((row) => <ListLoaderItemRow key={row} defaultPropertyCount={2} />);
    if (issues.length === 0)
      return (
        <EmptyStateCompact
          rootClassName="py-10"
          assetKey="work-item"
          assetClassName="size-20"
          title={t("od-your-work:assigned.empty")}
          description={t("od-your-work:assigned.empty_text")}
        />
      );
    return (
      <IssueBlocksList
        issueIds={issues.slice(0, SHOWN).map(({ id }) => id)}
        issuesMap={issueMap}
        groupId="assigned-to-me"
        canEditProperties={canEdit}
        updateIssue={updateIssue}
        quickActions={quickActions}
        displayProperties={PROPERTIES}
        containerRef={list}
        isDragAllowed={false}
        canDropOverIssue={false}
        selectionHelpers={NO_SELECTION}
      />
    );
  };

  const title = t("od-your-work:tab.assigned");
  return (
    <Panel title={title} count={total} action={total > 0 && <SeeAll href={`${root}/assigned/`} of={title} />}>
      <div ref={list}>{content()}</div>
    </Panel>
  );
});
