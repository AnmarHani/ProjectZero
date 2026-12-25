// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import Link from "next/link";
import { useParams } from "next/navigation";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { Switch } from "@makeplane/propel/components/switch";
import { WORKSPACE_SETTINGS } from "@plane/constants";
import { setToast } from "@plane/blocks/toast";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { SettingsControlItem } from "@/components/settings/control-item";
import { SettingsHeading } from "@/components/settings/heading";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { orgSettingsService } from "@/projectzero/services/org-settings.service";
import type { TOrgSettings } from "@/projectzero/services/org-settings.service";
import { Apps } from "./apps";

const RULES = ["automation_web", "automation_email_outside", "automation_scripts"] as const;

/** What automations of the whole organization may do, and the apps with which people sign in at other services. */
export function AutomationSettings() {
  const { t } = useTranslation();
  const { workspaceSlug } = useParams();
  const { data: settings, error, mutate } = useSWR("pz-org-settings", orgSettingsService.load);

  const change = async (values: Partial<TOrgSettings>) => {
    try {
      await mutate(orgSettingsService.change(values), {
        optimisticData: { ...settings!, ...values },
        revalidate: false,
      });
    } catch (refusal) {
      const { message } = refusal as TPzError;
      setToast({ type: "error", title: t("pz-settings:not_saved"), message: message || t("pz-settings:try_again") });
    }
  };

  if (error && !settings) return <CouldNotLoad title={t("pz-automation:settings.load_failed")} retry={mutate} />;
  if (!settings)
    return (
      <Loader className="flex flex-col gap-4">
        <Loader.Item height="160px" width="100%" />
        <Loader.Item height="240px" width="100%" />
      </Loader>
    );
  return (
    <div className="flex flex-col gap-10">
      <section className="flex flex-col gap-y-1">
        <SettingsHeading
          title={t(WORKSPACE_SETTINGS.automations.i18n_label)}
          description={t("pz-automation:settings.about")}
          className="pb-2"
        />
        {RULES.map((rule) => (
          <SettingsControlItem
            key={rule}
            title={t(`pz-automation:settings.${rule}`)}
            description={t(`pz-automation:settings.${rule}_about`)}
            control={
              <Switch
                size="md"
                aria-label={t(`pz-automation:settings.${rule}`)}
                checked={settings[rule]}
                onCheckedChange={(isOn) => void change({ [rule]: isOn })}
              />
            }
          />
        ))}
        <SettingsControlItem
          title={t("pz-automation:settings.ai")}
          description={t("pz-automation:settings.ai_about")}
          control={
            <Button
              variant="secondary"
              size="md"
              stretch="auto"
              label={t("pz-automation:settings.ai_open")}
              nativeButton={false}
              render={<Link href={`/${workspaceSlug}/settings/ai/`} />}
            />
          }
        />
      </section>
      <Apps workspaceSlug={workspaceSlug ?? ""} />
    </div>
  );
}
