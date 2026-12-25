// SPDX-License-Identifier: AGPL-3.0-only

import Link from "next/link";
import { useParams } from "next/navigation";
import { observer } from "mobx-react";
import { Button } from "@makeplane/propel/components/button";
import { CalendarOutline } from "@makeplane/propel/icons";
import { WORKSPACE_SETTINGS } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { useBrand } from "@plane/utils";
import { SettingsHeading } from "@/components/settings/heading";
import { useMeetingSettings } from "@/projectzero/meetings/settings/use-meeting-settings";
import { AppCard } from "./app-card";

/** The apps that the organization works with. Each has a card here and a page under this one. */
export function OrganizationApps() {
  const { t } = useTranslation();
  const { product_name } = useBrand();
  return (
    <div className="flex flex-col gap-6">
      <SettingsHeading
        title={t(WORKSPACE_SETTINGS["connected-apps"].i18n_label)}
        description={t("pz-connected-apps:organization.about", { product: product_name })}
      />
      <CalendlyCard />
      <p className="text-body-xs-regular text-tertiary">
        {t("pz-connected-apps:organization.own")}{" "}
        <Link
          className="rounded-sm text-accent-primary underline focus-visible:ring-2 focus-visible:ring-accent-strong"
          href="/settings/profile/connected-apps/"
        >
          {t("pz-connected-apps:organization.open_own")}
        </Link>
      </p>
    </div>
  );
}

const CalendlyCard = observer(function CalendlyCard() {
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  const { data, error, mutate } = useMeetingSettings();
  const found = data?.calendly;
  return (
    <AppCard
      name="Calendly"
      icon={CalendarOutline}
      about={t("pz-connected-apps:organization.calendly")}
      state={found && (found.state === "ok" ? "connected" : found.state === "off" ? "off" : "attention")}
      account={found?.account}
      retry={error && !data ? () => mutate() : undefined}
      control={
        <Button
          variant={found?.token_set ? "secondary" : "primary"}
          size="md"
          stretch="auto"
          label={t(found?.token_set ? "pz-connected-apps:manage" : "pz-connected-apps:connect")}
          aria-label={t(found?.token_set ? "pz-connected-apps:manage_app" : "pz-connected-apps:connect_app", {
            app: "Calendly",
          })}
          nativeButton={false}
          render={<Link href={`/${workspaceSlug}/settings/connected-apps/calendly/`} />}
        />
      }
    />
  );
});
