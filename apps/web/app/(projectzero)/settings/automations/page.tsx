// SPDX-License-Identifier: AGPL-3.0-only

import { WORKSPACE_SETTINGS } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { PageHead } from "@/components/core/page-title";
import { SettingsContentWrapper } from "@/components/settings/content-wrapper";
import { AutomationSettings } from "@/projectzero/automations/settings/root";
import { ProjectZeroSettingsHeader } from "@/projectzero/settings/page-header";

export default function AutomationSettingsPage() {
  const { t } = useTranslation();
  return (
    <SettingsContentWrapper header={<ProjectZeroSettingsHeader page="automations" />}>
      <PageHead title={t(WORKSPACE_SETTINGS.automations.i18n_label)} />
      <AutomationSettings />
    </SettingsContentWrapper>
  );
}
