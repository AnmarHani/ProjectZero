/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import useSWR from "swr";
// plane imports
// PROJECTZERO-PATCH(W24) begin
import { EIssuesStoreType } from "@plane/types";
import { useIssues } from "@/hooks/store/use-issues";
import { ViewListLoader } from "@/components/ui/loader/view-list-loader";
import { isClosedView } from "@/projectzero/components/views/access";
import { ViewUnavailable } from "@/projectzero/components/views/view-unavailable";
// PROJECTZERO-PATCH(W24) end
// components
import { PageHead } from "@/components/core/page-title";
import { ProjectViewLayoutRoot } from "@/components/issues/issue-layouts/roots/project-view-layout-root";
// hooks
import { useProject } from "@/hooks/store/use-project";
import { useProjectView } from "@/hooks/store/use-project-view";
import type { Route } from "./+types/page";

function ProjectViewIssuesPage({ params }: Route.ComponentProps) {
  // router
  const { workspaceSlug, projectId, viewId } = params;
  // store hooks
  const { fetchViewDetails, getViewById } = useProjectView();
  const { getProjectById } = useProject();
  // derived values
  const projectView = getViewById(viewId);
  const project = getProjectById(projectId);
  const pageTitle = project?.name && projectView?.name ? `${project?.name} - ${projectView?.name}` : undefined;

  // PROJECTZERO-PATCH(W24) begin
  const { issuesFilter } = useIssues(EIssuesStoreType.PROJECT_VIEW);
  const {
    data: loaded,
    error,
    mutate,
    isValidating,
  } = useSWR(
    ["project-view", workspaceSlug, projectId, viewId],
    async () => {
      const view = await fetchViewDetails(workspaceSlug, projectId, viewId);
      issuesFilter.mutateFilters(workspaceSlug, viewId, view);
      return true;
    },
    { shouldRetryOnError: false, revalidateOnMount: true }
  );

  if (error || (loaded && !isValidating && !projectView)) {
    return (
      <ViewUnavailable
        workspaceSlug={workspaceSlug}
        projectId={projectId}
        retry={error && !isClosedView(error) ? () => void mutate() : undefined}
      />
    );
  }
  if (!loaded || !projectView) return <ViewListLoader />;
  // PROJECTZERO-PATCH(W24) end

  return (
    <>
      <PageHead title={pageTitle} />
      <ProjectViewLayoutRoot />
    </>
  );
}

export default observer(ProjectViewIssuesPage);
