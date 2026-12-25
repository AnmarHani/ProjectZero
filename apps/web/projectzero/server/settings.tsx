// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import useSWR from "swr";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { SettingsHeading } from "@/components/settings/heading";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { serverService } from "@/projectzero/services/server.service";
import type { TReleases, TUpdate } from "@/projectzero/services/server.service";
import { Address } from "./address";
import { DailyCheck } from "./daily-check";
import { Health } from "./health";
import { isOver } from "./progress";
import { UpdateEnd, UpdateProgress } from "./update-progress";
import { Version } from "./version";

/** The settings page about the server itself: its version, its address and whether it is well. */
export function ServerSettings() {
  const { t } = useTranslation();
  const { data, error, mutate } = useSWR("pz-server", serverService.load, { revalidateOnFocus: false });
  // Stays while the server is away, when nothing can be loaded.
  const [started, setStarted] = useState<TUpdate | null>(null);
  const [hasEnded, setHasEnded] = useState(false);
  const running = started ?? (data?.update && !isOver(data.update) ? data.update : null);

  const keep = (found: TReleases) => mutate(data && { ...data, ...found }, { revalidate: false });

  const end = async (update: TUpdate) => {
    setStarted(update);
    setHasEnded(true);
    await mutate();
    setStarted(null);
  };

  const body = () => {
    if (running) return <UpdateProgress key={running.id} started={running} onEnd={end} />;
    if (!data && error) return <CouldNotLoad title={t("pz-server:could_not_load")} retry={mutate} />;
    if (!data)
      return (
        <Loader className="flex flex-col gap-4">
          <Loader.Item height="112px" width="100%" />
          <Loader.Item height="48px" width="100%" />
          <Loader.Item height="160px" width="100%" />
        </Loader>
      );
    return (
      <>
        <div className="flex flex-col gap-4">
          {data.update && <UpdateEnd update={data.update} isNew={hasEnded} />}
          <Version server={data} onChecked={keep} onStarted={setStarted} />
          <DailyCheck isOn={data.check.automatic} onChanged={keep} />
        </div>
        <Address https={data.https} />
        <Health server={data} />
      </>
    );
  };

  return (
    <div className="flex w-full flex-col gap-8">
      <SettingsHeading title={t("pz-settings:pages.server")} description={t("pz-server:about")} />
      {body()}
    </div>
  );
}
