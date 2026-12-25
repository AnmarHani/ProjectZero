// SPDX-License-Identifier: AGPL-3.0-only

import { WORKSPACE_SETTINGS } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { PageHead } from "@/components/core/page-title";
import { SettingsContentWrapper } from "@/components/settings/content-wrapper";
import { OrganizationApps } from "@/projectzero/connected-apps/organization-apps";
import { ProjectZeroSettingsHeader } from "@/projectzero/settings/page-header";

export default function ConnectedAppsPage() {
  const { t } = useTranslation();
  return (
    <SettingsContentWrapper header={<ProjectZeroSettingsHeader page="connected-apps" />}>
      <PageHead title={t(WORKSPACE_SETTINGS["connected-apps"].i18n_label)} />
      <OrganizationApps />
    </SettingsContentWrapper>
  );
}
