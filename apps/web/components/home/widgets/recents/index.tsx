/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useRef, useState } from "react";
import { observer } from "mobx-react";
import useSWR from "swr";
import { useTranslation } from "@plane/i18n";
// plane types
import { PagesOutline, ProjectsOutline, WorkItemsOutline } from "@makeplane/propel/icons";
import type { TActivityEntityData, THomeWidgetProps, TRecentActivityFilterKeys } from "@plane/types";
// plane ui
// components
// plane web services
import { WorkspaceService } from "@/services/workspace.service";
// PROJECTZERO-PATCH(W30) begin
import { useUser } from "@/hooks/store/user";
import { Panel, PanelError } from "@/projectzero/your-work/panel";
// PROJECTZERO-PATCH(W30) end
import { RecentsEmptyState } from "../empty-states";
import { EWidgetKeys, WidgetLoader } from "../loaders";
import { FiltersDropdown } from "./filters";
import { RecentIssue } from "./issue";
import { RecentPage } from "./page";
import { RecentProject } from "./project";

const WIDGET_KEY = EWidgetKeys.RECENT_ACTIVITY;
const workspaceService = new WorkspaceService();
const filters: { name: TRecentActivityFilterKeys; icon?: React.ReactNode; i18n_key: string }[] = [
  { name: "all item", i18n_key: "home.recents.filters.all" },
  { name: "issue", icon: <WorkItemsOutline className="h-4 w-4" />, i18n_key: "home.recents.filters.issues" },
  { name: "page", icon: <PagesOutline height={16} width={16} />, i18n_key: "home.recents.filters.pages" },
  { name: "project", icon: <ProjectsOutline height={16} width={16} />, i18n_key: "home.recents.filters.projects" },
];

type TRecentWidgetProps = THomeWidgetProps & {
  presetFilter?: TRecentActivityFilterKeys;
  showFilterSelect?: boolean;
};

export const RecentActivityWidget = observer(function RecentActivityWidget(props: TRecentWidgetProps) {
  const { presetFilter, showFilterSelect = true, workspaceSlug } = props;
  // states
  const [filter, setFilter] = useState<TRecentActivityFilterKeys>(presetFilter ?? filters[0].name);
  const { t } = useTranslation();
  const { data: currentUser } = useUser(); // PROJECTZERO-PATCH(W30)
  // ref
  const ref = useRef<HTMLDivElement>(null);

  // PROJECTZERO-PATCH(W30): `mutate` for the error state
  const {
    data: recents,
    isLoading,
    mutate,
  } = useSWR(
    workspaceSlug ? `WORKSPACE_RECENT_ACTIVITY_${workspaceSlug}_${currentUser?.id}_${filter}` : null, // PROJECTZERO-PATCH(W30): they are personal
    workspaceSlug
      ? () =>
          workspaceService.fetchWorkspaceRecents(
            workspaceSlug.toString(),
            filter === filters[0].name ? undefined : filter
          )
      : null,
    {
      // PROJECTZERO-PATCH(W30): Plane's `revalidateIfStale: false` would leave out what was opened since
      revalidateOnFocus: false,
      revalidateOnReconnect: false,
    }
  );

  const resolveRecent = (activity: TActivityEntityData) => {
    switch (activity.entity_name) {
      case "page":
      case "workspace_page":
        return <RecentPage activity={activity} ref={ref} workspaceSlug={workspaceSlug} />;
      case "project":
        return <RecentProject activity={activity} ref={ref} workspaceSlug={workspaceSlug} />;
      case "issue":
        return <RecentIssue activity={activity} ref={ref} workspaceSlug={workspaceSlug} />;
      default:
        return <></>;
    }
  };

  // PROJECTZERO-PATCH(W30) begin: a part of the overview of "Your work"
  const shown = recents?.filter((recent) => recent.entity_data);
  return (
    <Panel
      title={t("pz-your-work:recent.title")}
      action={
        showFilterSelect && <FiltersDropdown filters={filters} activeFilter={filter} setActiveFilter={setFilter} />
      }
    >
      {!isLoading && !shown && <PanelError text={t("pz-your-work:recent.could_not_load")} retry={mutate} />}
      {shown?.length === 0 && <RecentsEmptyState type={filter} />}
      {(isLoading || !!shown?.length) && (
        <div className="vertical-scrollbar scrollbar-sm flex max-h-60 flex-col overflow-y-auto px-[calc(var(--padding-page-x)-0.5rem)] py-1">
          {isLoading && <WidgetLoader widgetKey={WIDGET_KEY} />}
          {shown?.map((activity) => (
            <div key={activity.id}>{resolveRecent(activity)}</div>
          ))}
        </div>
      )}
    </Panel>
  );
  // PROJECTZERO-PATCH(W30) end
});
