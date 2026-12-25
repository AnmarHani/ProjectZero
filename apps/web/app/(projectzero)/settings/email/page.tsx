// SPDX-License-Identifier: AGPL-3.0-only

import { WORKSPACE_SETTINGS } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { PageHead } from "@/components/core/page-title";
import { SettingsContentWrapper } from "@/components/settings/content-wrapper";
import { EmailSettings } from "@/projectzero/email/settings";
import { ProjectZeroSettingsHeader } from "@/projectzero/settings/page-header";

export default function EmailSettingsPage() {
  const { t } = useTranslation();
  return (
    <SettingsContentWrapper header={<ProjectZeroSettingsHeader page="email" />}>
      <PageHead title={t(WORKSPACE_SETTINGS.email.i18n_label)} />
      <EmailSettings />
    </SettingsContentWrapper>
  );
}
