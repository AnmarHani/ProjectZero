// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useTranslation } from "@plane/i18n";
import { PageHead } from "@/components/core/page-title";
import { SettingsContentWrapper } from "@/components/settings/content-wrapper";
import { ProjectZeroSettingsHeader } from "@/projectzero/settings/page-header";
import { StatusesOverview } from "@/projectzero/settings/statuses-page";

export default function StatusesPage() {
  const { t } = useTranslation();
  return (
    <SettingsContentWrapper header={<ProjectZeroSettingsHeader page="statuses" />}>
      <PageHead title={t("pz-settings:pages.statuses")} />
      <StatusesOverview />
    </SettingsContentWrapper>
  );
}
