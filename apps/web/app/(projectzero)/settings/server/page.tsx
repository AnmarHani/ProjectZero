// SPDX-License-Identifier: AGPL-3.0-only

import { WORKSPACE_SETTINGS } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { PageHead } from "@/components/core/page-title";
import { SettingsContentWrapper } from "@/components/settings/content-wrapper";
import { ServerSettings } from "@/projectzero/server/settings";
import { ProjectZeroSettingsHeader } from "@/projectzero/settings/page-header";

export default function ServerPage() {
  const { t } = useTranslation();
  return (
    <SettingsContentWrapper header={<ProjectZeroSettingsHeader page="server" />}>
      <PageHead title={t(WORKSPACE_SETTINGS.server.i18n_label)} />
      <ServerSettings />
    </SettingsContentWrapper>
  );
}
