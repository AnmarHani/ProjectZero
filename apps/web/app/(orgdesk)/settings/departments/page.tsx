// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { Tab, Tabs, TabsList } from "@makeplane/propel/components/tabs";
import { WORKSPACE_SETTINGS } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { PageHead } from "@/components/core/page-title";
import { SettingsContentWrapper } from "@/components/settings/content-wrapper";
import { Units } from "@/orgdesk/org/units";
import type { TUnitKind } from "@/orgdesk/services/unit.service";
import { OrgdeskSettingsHeader } from "@/orgdesk/settings/page-header";
import { useAccess } from "@/orgdesk/store/use-access";

export default function DepartmentsAndTeamsPage() {
  const { t } = useTranslation();
  const { can } = useAccess();
  // Until a team has a page of its own, only who manages all of them finds them here.
  const hasTabs = can("org.groups.manage");
  const [kind, setKind] = useState<TUnitKind>("departments");

  return (
    <SettingsContentWrapper header={<OrgdeskSettingsHeader page="departments" />} hugging>
      <PageHead title={t(WORKSPACE_SETTINGS.departments.i18n_label)} />
      <div className="flex flex-col gap-6">
        {hasTabs && (
          <Tabs variant="underline" value={kind} onValueChange={(next: TUnitKind) => setKind(next)}>
            <TabsList aria-label={t(WORKSPACE_SETTINGS.departments.i18n_label)}>
              <Tab value="departments" label={t("od-units:departments.title")} />
              <Tab value="teams" label={t("od-units:teams.title")} />
            </TabsList>
          </Tabs>
        )}
        <Units key={kind} kind={kind} hasTab={hasTabs} />
      </div>
    </SettingsContentWrapper>
  );
}
