// SPDX-License-Identifier: AGPL-3.0-only

import { PageHead } from "@/components/core/page-title";
import { SettingsContentWrapper } from "@/components/settings/content-wrapper";
import { CalendlySettings } from "@/projectzero/meetings/settings/root";
import { ProjectZeroSettingsHeader } from "@/projectzero/settings/page-header";

export default function CalendlySettingsPage() {
  return (
    <SettingsContentWrapper header={<ProjectZeroSettingsHeader page="connected-apps" current="Calendly" />}>
      <PageHead title="Calendly" />
      <CalendlySettings />
    </SettingsContentWrapper>
  );
}
