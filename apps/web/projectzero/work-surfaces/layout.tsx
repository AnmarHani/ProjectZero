// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { observer } from "mobx-react";
import { useParams } from "next/navigation";
import { EUserPermissions, EUserPermissionsLevel } from "@plane/constants";
import { EIssueLayoutTypes } from "@plane/types";
import type { TProfileViews } from "@plane/types";
import { BaseCalendarRoot } from "@/components/issues/issue-layouts/calendar/base-calendar-root";
import { BaseGanttRoot } from "@/components/issues/issue-layouts/gantt";
import { BaseKanBanRoot } from "@/components/issues/issue-layouts/kanban/base-kanban-root";
import { BaseListRoot } from "@/components/issues/issue-layouts/list/base-list-root";
import {
  AllIssueQuickActions,
  ProjectIssueQuickActions,
} from "@/components/issues/issue-layouts/quick-action-dropdowns";
import { BaseSpreadsheetRoot } from "@/components/issues/issue-layouts/spreadsheet/base-spreadsheet-root";
import { useUser, useUserPermissions } from "@/hooks/store/user";
import { AssignedCalendarExtras } from "./assigned-calendar-extras";
import { WorkTimeline } from "./timeline";
import { UndatedWork } from "./undated-work";

type Props = { layout?: EIssueLayoutTypes; profile?: TProfileViews };

/** The layout store comes from the enclosing page. Only a profile needs a tab ID on each fetch. */
export const WorkLayout = observer(function WorkLayout({ layout, profile }: Props) {
  const { workspaceSlug, userId } = useParams();
  const { data: user } = useUser();
  const { allowPermissions } = useUserPermissions();
  const common = {
    viewId: profile,
    QuickActions: profile ? ProjectIssueQuickActions : AllIssueQuickActions,
    canEditPropertiesBasedOnProject: (projectId: string) =>
      allowPermissions(
        [EUserPermissions.ADMIN, EUserPermissions.MEMBER],
        EUserPermissionsLevel.PROJECT,
        workspaceSlug?.toString(),
        projectId
      ),
  };
  switch (layout) {
    case EIssueLayoutTypes.LIST:
      return <BaseListRoot {...common} />;
    case EIssueLayoutTypes.KANBAN:
      return <BaseKanBanRoot {...common} />;
    case EIssueLayoutTypes.SPREADSHEET:
      return <BaseSpreadsheetRoot {...common} />;
    case EIssueLayoutTypes.GANTT:
      return (
        <WorkTimeline>
          <BaseGanttRoot viewId={profile} />
        </WorkTimeline>
      );
    case EIssueLayoutTypes.CALENDAR: {
      const calendar = <BaseCalendarRoot {...common} />;
      return (
        <div className="flex h-full min-h-0 flex-col">
          <UndatedWork profile={profile} />
          <div className="min-h-0 flex-1">
            {profile === "assigned" && user && userId === user.id ? (
              <AssignedCalendarExtras>{calendar}</AssignedCalendarExtras>
            ) : (
              calendar
            )}
          </div>
        </div>
      );
    }
    default:
      return null;
  }
});
