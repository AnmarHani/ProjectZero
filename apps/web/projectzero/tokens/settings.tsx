// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { Tab, Tabs, TabsList } from "@makeplane/propel/components/tabs";
import { useTranslation } from "@plane/i18n";
import { SettingsHeading } from "@/components/settings/heading";
import { ReferenceLink } from "@/projectzero/api-reference/reference-link";
import { useAccess } from "@/projectzero/store/use-access";
import { AllTokens } from "./all-tokens";
import { ServiceAccounts } from "./service-accounts";

const TABS = [
  { key: "accounts", permission: "org.service_accounts.manage", Body: ServiceAccounts },
  { key: "tokens", permission: "org.tokens.manage", Body: AllTokens },
] as const;

/** Programs that work here: accounts of their own, and the tokens of everybody. Each half has its own permission. */
export function ApiSettings() {
  const { t } = useTranslation();
  const { can } = useAccess();
  const [chosen, setChosen] = useState<string>();
  const tabs = TABS.filter(({ permission }) => can(permission));
  const shown = tabs.find(({ key }) => key === chosen) ?? tabs[0];

  return (
    <div className="flex flex-col gap-6">
      <SettingsHeading
        title={t("pz-settings:pages.api")}
        description={
          <>
            {t("pz-tokens:settings.about")} <ReferenceLink />
          </>
        }
      />
      {tabs.length > 1 && (
        <Tabs variant="underline" value={shown.key} onValueChange={(next: string) => setChosen(next)}>
          <TabsList aria-label={t("pz-settings:pages.api")}>
            {tabs.map(({ key }) => (
              <Tab key={key} value={key} label={t(`pz-tokens:settings.${key}`)} />
            ))}
          </TabsList>
        </Tabs>
      )}
      {shown && <shown.Body />}
    </div>
  );
}
