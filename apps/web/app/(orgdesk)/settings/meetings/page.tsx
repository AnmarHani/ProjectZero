// SPDX-License-Identifier: AGPL-3.0-only

import { WORKSPACE_SETTINGS } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { PageHead } from "@/components/core/page-title";
import { SettingsContentWrapper } from "@/components/settings/content-wrapper";
import { MeetingsSettings } from "@/orgdesk/meetings/settings/root";
import { OrgdeskSettingsHeader } from "@/orgdesk/settings/page-header";

export default function MeetingsSettingsPage() {
  const { t } = useTranslation();
  return (
    <SettingsContentWrapper header={<OrgdeskSettingsHeader page="meetings" />}>
      <PageHead title={t(WORKSPACE_SETTINGS.meetings.i18n_label)} />
      <MeetingsSettings />
    </SettingsContentWrapper>
  );
}
