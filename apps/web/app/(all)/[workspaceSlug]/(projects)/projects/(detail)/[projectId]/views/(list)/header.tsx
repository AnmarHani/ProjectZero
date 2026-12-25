/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
import { useParams } from "next/navigation";
import { useTranslation } from "@plane/i18n"; // PROJECTZERO-PATCH(W24)
// ui
import { Button } from "@makeplane/propel/components/button";
import { ViewsOutline } from "@makeplane/propel/icons";
import { Breadcrumbs } from "@plane/blocks/breadcrumb";
import { Header } from "@plane/blocks/layout";
// components
import { BreadcrumbLink } from "@/components/common/breadcrumb-link";
import { ViewListHeader } from "@/components/views/view-list-header";
// hooks
import { useCommandPalette } from "@/hooks/store/use-command-palette";
import { useProject } from "@/hooks/store/use-project";
// plane web imports
import { CommonProjectBreadcrumbs } from "@/components/breadcrumbs/common";
import { useProjectCrumbProps } from "@/components/breadcrumbs/use-project-crumb-props";

export const ProjectViewsHeader = observer(function ProjectViewsHeader() {
  const { workspaceSlug, projectId } = useParams();
  const projectCrumb = useProjectCrumbProps(workspaceSlug?.toString(), projectId?.toString());
  // store hooks
  const { toggleCreateViewModal } = useCommandPalette();
  const { loader, currentProjectDetails } = useProject();
  const { t } = useTranslation(); // PROJECTZERO-PATCH(W24)
  const canCreate = currentProjectDetails?.issue_views_view === true; // PROJECTZERO-PATCH(W43)

  return (
    <>
      <Header>
        <Header.LeftItem>
          <Breadcrumbs isLoading={loader === "init-loader"}>
            <CommonProjectBreadcrumbs
              workspaceSlug={workspaceSlug?.toString()}
              projectId={projectId?.toString()}
              {...projectCrumb}
            />
            <Breadcrumbs.Item
              component={
                <BreadcrumbLink
                  label={t("views")}
                  href={`/${workspaceSlug}/projects/${projectId}/views/`}
                  icon={<ViewsOutline className="h-4 w-4 text-tertiary" />}
                  isLast
                />
              }
              isLast
            />
          </Breadcrumbs>
        </Header.LeftItem>
        <Header.RightItem>
          <ViewListHeader />
          {canCreate && (
            <Button
              variant="primary"
              size="md"
              stretch="auto"
              label={t("workspace_views.add_view")}
              onClick={() => toggleCreateViewModal(true)}
            />
          )}
        </Header.RightItem>
      </Header>
    </>
  );
});
