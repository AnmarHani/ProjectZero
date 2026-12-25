// SPDX-License-Identifier: AGPL-3.0-only

import { WORKSPACE_SETTINGS } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { PageHead } from "@/components/core/page-title";
import { SettingsContentWrapper } from "@/components/settings/content-wrapper";
import { RolesList } from "@/projectzero/access/roles-list";
import { ProjectZeroSettingsHeader } from "@/projectzero/settings/page-header";

export default function RolesPage() {
  const { t } = useTranslation();
  const title = t(WORKSPACE_SETTINGS.roles.i18n_label);

  return (
    <SettingsContentWrapper header={<ProjectZeroSettingsHeader page="roles" />} hugging>
      <PageHead title={title} />
      <RolesList />
    </SettingsContentWrapper>
  );
}
