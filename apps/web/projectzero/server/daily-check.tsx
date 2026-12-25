// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import useSWR from "swr";
import { Switch } from "@makeplane/propel/components/switch";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { SettingsControlItem } from "@/components/settings/control-item";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { serverService } from "@/projectzero/services/server.service";
import type { TReleases } from "@/projectzero/services/server.service";

type Props = { isOn: boolean; onChanged: (found: TReleases) => unknown };

/** Whether the server asks once a day for a newer version. Off until an admin switches it on. */
export function DailyCheck({ isOn, onChanged }: Props) {
  const { t } = useTranslation();
  const [isSaving, setIsSaving] = useState(false);

  const turn = async (next: boolean) => {
    setIsSaving(true);
    try {
      await onChanged(await serverService.checkDaily(next));
    } catch (refusal) {
      const message = (refusal as TPzError).message || t("pz-settings:try_again");
      setToast({ type: "error", title: t("pz-settings:not_saved"), message });
    }
    setIsSaving(false);
  };

  return (
    <SettingsControlItem
      title={t("pz-server:daily.title")}
      description={t("pz-server:daily.about")}
      control={
        <Switch
          size="md"
          aria-label={t("pz-server:daily.title")}
          checked={isOn}
          disabled={isSaving}
          onCheckedChange={(next) => void turn(next)}
        />
      }
    />
  );
}

/** The same switch at the end of the setup guide. It is left out where there is nothing to compare or to load. */
export function DailyCheckOffer() {
  const { data, mutate } = useSWR("pz-server-releases", serverService.releases, { revalidateOnFocus: false });
  if (!data || data.state === "unknown") return null;
  return (
    <div className="w-full rounded-lg border border-subtle bg-surface-1 px-5 py-2">
      <DailyCheck isOn={data.check.automatic} onChanged={(found) => mutate(found, { revalidate: false })} />
    </div>
  );
}
