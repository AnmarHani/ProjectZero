// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { Breadcrumbs } from "@plane/blocks/breadcrumb";
import { PROJECT_SETTINGS } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { PageHead } from "@/components/core/page-title";
import { SettingsContentWrapper } from "@/components/settings/content-wrapper";
import { SettingsPageHeader } from "@/components/settings/page-header";
import { PROJECT_SETTINGS_ICONS } from "@/components/settings/project/sidebar/item-icon";
import { BreadcrumbLink } from "@/components/common/breadcrumb-link";
import { useProject } from "@/hooks/store/use-project";
import { NotFound } from "@/projectzero/components/not-found";
import { useAccess } from "@/projectzero/store/use-access";
import { ProjectTypes } from "@/projectzero/task-types/project-types";
import type { Route } from "./+types/page";

function WorkItemTypesPage({ params: { projectId } }: Route.ComponentProps) {
  const { t } = useTranslation();
  const { currentProjectDetails } = useProject();
  const { me, can, isLoading } = useAccess();
  if (!me && isLoading) return null;
  if (!can("project.manage", { project: projectId })) return <NotFound />;

  const Icon = PROJECT_SETTINGS_ICONS.work_item_types;
  const title = t(PROJECT_SETTINGS.work_item_types.i18n_label);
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
      <PageHead title={currentProjectDetails && `${currentProjectDetails.name} - ${title}`} />
      <ProjectTypes projectId={projectId} />
    </SettingsContentWrapper>
  );
}

export default observer(WorkItemTypesPage);
