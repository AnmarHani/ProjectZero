// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { Tab, Tabs, TabsList } from "@makeplane/propel/components/tabs";
import { WORKSPACE_SETTINGS } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { PageHead } from "@/components/core/page-title";
import { SettingsContentWrapper } from "@/components/settings/content-wrapper";
import { Units } from "@/projectzero/org/units";
import type { TUnitKind } from "@/projectzero/services/unit.service";
import { ProjectZeroSettingsHeader } from "@/projectzero/settings/page-header";
import { useAccess } from "@/projectzero/store/use-access";

export default function DepartmentsAndTeamsPage() {
  const { t } = useTranslation();
  const { can, me } = useAccess();
  const hasTabs =
    can("org.groups.manage") ||
    Object.values(me?.permissions.departments ?? {}).some((held) => held.includes("dept.members.manage"));
  const [kind, setKind] = useState<TUnitKind>("departments");

  return (
    <SettingsContentWrapper header={<ProjectZeroSettingsHeader page="departments" />} hugging>
      <PageHead title={t(WORKSPACE_SETTINGS.departments.i18n_label)} />
      <div className="flex flex-col gap-6">
        {hasTabs && (
          <Tabs variant="underline" value={kind} onValueChange={(next: TUnitKind) => setKind(next)}>
            <TabsList aria-label={t(WORKSPACE_SETTINGS.departments.i18n_label)}>
              <Tab value="departments" label={t("pz-units:departments.title")} />
              <Tab value="teams" label={t("pz-units:teams.title")} />
            </TabsList>
          </Tabs>
        )}
        <Units key={kind} kind={kind} hasTab={hasTabs} />
      </div>
    </SettingsContentWrapper>
  );
}
