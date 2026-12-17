// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { Tab, Tabs, TabsList } from "@makeplane/propel/components/tabs";
import { WORKSPACE_SETTINGS } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { PageHead } from "@/components/core/page-title";
import { SettingsContentWrapper } from "@/components/settings/content-wrapper";
import { RolesList } from "@/orgdesk/access/roles-list";
import { WhoHasAccess } from "@/orgdesk/access/who-has-access";
import { OrgdeskSettingsHeader } from "@/orgdesk/settings/page-header";
import { useAccess } from "@/orgdesk/store/use-access";

type TTab = "access" | "roles";

export default function RolesAndAccessPage() {
  const { t } = useTranslation();
  const { can } = useAccess();
  // Who may only make roles does not decide who gets them.
  const hasTabs = can("org.access.manage");
  const [chosen, setTab] = useState<TTab>("access");
  const tab = hasTabs ? chosen : "roles";
  const title = t(WORKSPACE_SETTINGS.roles.i18n_label);

  return (
    <SettingsContentWrapper header={<OrgdeskSettingsHeader page="roles" />} hugging>
      <PageHead title={title} />
      <div className="flex flex-col gap-6">
        {hasTabs && (
          <Tabs variant="underline" value={tab} onValueChange={(next: TTab) => setTab(next)}>
            <TabsList aria-label={title}>
              <Tab value="access" label={t("od-roles:tabs.access")} />
              <Tab value="roles" label={t("od-roles:tabs.roles")} />
            </TabsList>
          </Tabs>
        )}
        {tab === "access" ? <WhoHasAccess /> : <RolesList />}
      </div>
    </SettingsContentWrapper>
  );
}
