/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { observer } from "mobx-react";
// plane imports
import { useTranslation } from "@plane/i18n"; // PROJECTZERO-PATCH(W20)
import { EUserPermissions, EUserPermissionsLevel } from "@plane/constants";
// components
import { PageHead } from "@/components/core/page-title";
import { ProjectDetailsForm } from "@/components/project/form";
import { ProjectDetailsFormLoader } from "@/components/project/form-loader";
import { SettingsContentWrapper } from "@/components/settings/content-wrapper";
import { ProjectZeroProjectBudget } from "@/projectzero/budget/project-budget"; // PROJECTZERO-PATCH(WB478)
import { ProjectZeroProjectClients } from "@/projectzero/clients/project-clients"; // PROJECTZERO-PATCH(W85)
// hooks
import { useProject } from "@/hooks/store/use-project";
import { useUserPermissions } from "@/hooks/store/user";
// local imports
import type { Route } from "./+types/page";
import { GeneralProjectSettingsHeader } from "./header";
import { GeneralProjectSettingsControlSection } from "@/components/project/settings/control-section";

function ProjectSettingsPage({ params }: Route.ComponentProps) {
  // router
  const { workspaceSlug, projectId } = params;
  const { t } = useTranslation(); // PROJECTZERO-PATCH(W20)
  // store hooks
  const { currentProjectDetails } = useProject();
  const { allowPermissions } = useUserPermissions();
  // derived values
  const isAdmin = allowPermissions([EUserPermissions.ADMIN], EUserPermissionsLevel.PROJECT, workspaceSlug, projectId);

  const pageTitle = currentProjectDetails?.name
    ? `${currentProjectDetails?.name} - ${t("pz-screens:settings.general_tab")}`
    : undefined; // PROJECTZERO-PATCH(W20)

  return (
    <SettingsContentWrapper header={<GeneralProjectSettingsHeader />}>
      <PageHead title={pageTitle} />
      <div className={`w-full ${isAdmin ? "" : "opacity-60"}`}>
        {currentProjectDetails ? (
          <ProjectDetailsForm
            project={currentProjectDetails}
            workspaceSlug={workspaceSlug}
            projectId={projectId}
            isAdmin={isAdmin}
          />
        ) : (
          <ProjectDetailsFormLoader />
        )}
      </div>
      {/* PROJECTZERO-PATCH(W85): the clients the project is done for */}
      {currentProjectDetails?.id === projectId && <ProjectZeroProjectClients key={projectId} projectId={projectId} />}
      {/* PROJECTZERO-PATCH(WB478) */}
      {currentProjectDetails?.id === projectId && <ProjectZeroProjectBudget key={projectId} projectId={projectId} />}
      {isAdmin && <GeneralProjectSettingsControlSection projectId={projectId} />}
    </SettingsContentWrapper>
  );
}

export default observer(ProjectSettingsPage);
