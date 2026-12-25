/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { useParams } from "next/navigation";
// plane imports
import { useTranslation } from "@plane/i18n";
import { EmptyStateCompact, EmptyStateDetailed } from "@plane/blocks/empty-state";
// components
import { ListLayout } from "@/components/core/list";
import { ViewListLoader } from "@/components/ui/loader/view-list-loader";
// hooks
import { useCommandPalette } from "@/hooks/store/use-command-palette";
import { useProject } from "@/hooks/store/use-project"; // PROJECTZERO-PATCH(W24)
import { useProjectView } from "@/hooks/store/use-project-view";
// local imports
import { ProjectViewListItem } from "./view-list-item";

export const ProjectViewsList = observer(function ProjectViewsList() {
  const { projectId } = useParams();
  // plane hooks
  const { t } = useTranslation();
  // store hooks
  const { toggleCreateViewModal } = useCommandPalette();
  const { getProjectViews, getFilteredProjectViews, loader } = useProjectView();
  // derived values
  const projectViews = getProjectViews(projectId?.toString());
  const filteredProjectViews = getFilteredProjectViews(projectId?.toString());
  const { currentProjectDetails } = useProject(); // PROJECTZERO-PATCH(W24)
  const canPerformEmptyStateActions = currentProjectDetails?.issue_views_view === true; // PROJECTZERO-PATCH(W43)

  if (loader || !projectViews || !filteredProjectViews) return <ViewListLoader />;

  if (filteredProjectViews.length === 0 && projectViews.length > 0) {
    return (
      <EmptyStateCompact
        assetKey="search-compact"
        title={t("common_empty_state.search.title")}
        description={t("common_empty_state.search.description")}
      />
    );
  }

  return (
    <>
      {filteredProjectViews.length > 0 ? (
        <div className="flex h-full w-full flex-col">
          <ListLayout>
            {filteredProjectViews.map((view) => (
              <ProjectViewListItem key={view.id} view={view} />
            ))}
          </ListLayout>
        </div>
      ) : (
        <EmptyStateDetailed
          assetKey="view"
          title={t("project_empty_state.views.title")}
          description={t("project_empty_state.views.description")}
          actions={
            canPerformEmptyStateActions
              ? [
                  {
                    label: t("project_empty_state.views.cta_primary"),
                    onClick: () => toggleCreateViewModal(true),
                    variant: "primary",
                  },
                ]
              : []
          }
        />
      )}
    </>
  );
});
