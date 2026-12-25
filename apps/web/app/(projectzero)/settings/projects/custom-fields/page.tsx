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
import { FieldSettings } from "@/projectzero/components/field-settings/root";
import { NotFound } from "@/projectzero/components/not-found";
import { useAccess } from "@/projectzero/store/use-access";
import type { Route } from "./+types/page";

function CustomFieldsPage({ params: { projectId } }: Route.ComponentProps) {
  const { t } = useTranslation();
  const { currentProjectDetails } = useProject();
  const { me, can, isLoading } = useAccess();
  if (!me && isLoading) return null;
  if (!can("project.fields.manage", { project: projectId })) return <NotFound />;

  const Icon = PROJECT_SETTINGS_ICONS.custom_fields;
  const title = t(PROJECT_SETTINGS.custom_fields.i18n_label);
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
      <FieldSettings projectId={projectId} />
    </SettingsContentWrapper>
  );
}

export default observer(CustomFieldsPage);
