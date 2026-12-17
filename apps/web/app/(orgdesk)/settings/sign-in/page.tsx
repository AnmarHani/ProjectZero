// SPDX-License-Identifier: AGPL-3.0-only

import { WORKSPACE_SETTINGS } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { PageHead } from "@/components/core/page-title";
import { SettingsContentWrapper } from "@/components/settings/content-wrapper";
import { OrgdeskSettingsHeader } from "@/orgdesk/settings/page-header";
import { SignInSettings } from "@/orgdesk/signin/settings";

export default function SignInSettingsPage() {
  const { t } = useTranslation();
  return (
    <SettingsContentWrapper header={<OrgdeskSettingsHeader page="sign-in" />}>
      <PageHead title={t(WORKSPACE_SETTINGS["sign-in"].i18n_label)} />
      <SignInSettings />
    </SettingsContentWrapper>
  );
}
