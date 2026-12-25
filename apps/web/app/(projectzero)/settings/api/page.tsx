// SPDX-License-Identifier: AGPL-3.0-only

import { WORKSPACE_SETTINGS } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { PageHead } from "@/components/core/page-title";
import { SettingsContentWrapper } from "@/components/settings/content-wrapper";
import { ProjectZeroSettingsHeader } from "@/projectzero/settings/page-header";
import { ApiSettings } from "@/projectzero/tokens/settings";

export default function ApiSettingsPage() {
  const { t } = useTranslation();
  return (
    <SettingsContentWrapper header={<ProjectZeroSettingsHeader page="api" />}>
      <PageHead title={t(WORKSPACE_SETTINGS.api.i18n_label)} />
      <ApiSettings />
    </SettingsContentWrapper>
  );
}
