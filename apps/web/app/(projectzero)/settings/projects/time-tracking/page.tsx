// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { Breadcrumbs } from "@plane/blocks/breadcrumb";
import { EUserPermissions, EUserPermissionsLevel, PROJECT_SETTINGS } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { NotAuthorizedView } from "@/components/auth-screens/not-authorized-view";
import { BreadcrumbLink } from "@/components/common/breadcrumb-link";
import { PageHead } from "@/components/core/page-title";
import { SettingsContentWrapper } from "@/components/settings/content-wrapper";
import { SettingsHeading } from "@/components/settings/heading";
import { SettingsPageHeader } from "@/components/settings/page-header";
import { PROJECT_SETTINGS_ICONS } from "@/components/settings/project/sidebar/item-icon";
import { useProject } from "@/hooks/store/use-project";
import { useUserPermissions } from "@/hooks/store/user";
import { ProjectZeroTimeTrackingFeature } from "@/projectzero/time/feature-switch";
import type { Route } from "./+types/page";

/** Beside Plane's own features of a project, and with the same rights. */
function TimeTrackingPage({ params: { workspaceSlug, projectId } }: Route.ComponentProps) {
  const { t } = useTranslation();
  const { getProjectById } = useProject();
  const { workspaceUserInfo, allowPermissions } = useUserPermissions();
  const isAdmin = allowPermissions([EUserPermissions.ADMIN], EUserPermissionsLevel.PROJECT, workspaceSlug, projectId);
  if (workspaceUserInfo && !isAdmin) return <NotAuthorizedView section="settings" isProjectView className="h-auto" />;

  const Icon = PROJECT_SETTINGS_ICONS.features_time;
  const title = t(PROJECT_SETTINGS.features_time.i18n_label);
  const project = getProjectById(projectId);
  return (
    <SettingsContentWrapper
      header={
        <SettingsPageHeader
          leftItem={
            <Breadcrumbs>
              <Breadcrumbs.Item
                component={<BreadcrumbLink label={title} icon={<Icon className="size-4 text-tertiary" />} />}
              />
            </Breadcrumbs>
          }
        />
      }
    >
      <PageHead title={project && `${project.name} - ${title}`} />
      <section className="w-full">
        <SettingsHeading title={title} description={t("pz-time:feature.about_page")} />
        <div className="mt-7">
          <ProjectZeroTimeTrackingFeature workspaceSlug={workspaceSlug} projectId={projectId} isAdmin={isAdmin} />
        </div>
      </section>
    </SettingsContentWrapper>
  );
}

export default observer(TimeTrackingPage);
