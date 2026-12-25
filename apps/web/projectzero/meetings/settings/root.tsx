// SPDX-License-Identifier: AGPL-3.0-only

import { EmptyStateCompact } from "@plane/blocks/empty-state";
import { Loader } from "@plane/blocks/skeleton";
import { useTranslation } from "@plane/i18n";
import { useUser } from "@/hooks/store/user";
import { CalendlyConnection } from "./connection";
import { EventTypeLinks } from "./links";
import { useMeetingSettings } from "./use-meeting-settings";

/** The organization's Calendly, under "Connected apps". It opens nothing of a Meeting itself. */
export function CalendlySettings() {
  const { t } = useTranslation();
  const { data: user } = useUser();
  const { data, error, mutate } = useMeetingSettings();

  if (error)
    return (
      <EmptyStateCompact
        assetKey="unknown"
        title={t("pz-meetings:settings.could_not_load")}
        rootClassName="rounded-lg border border-subtle py-10"
        actions={[{ label: t("common.retry"), onClick: () => void mutate(), variant: "secondary" }]}
      />
    );
  if (!data)
    return (
      <Loader className="flex flex-col gap-4">
        <Loader.Item height="48px" width="100%" />
        <Loader.Item height="160px" width="100%" />
      </Loader>
    );

  return (
    <div className="flex flex-col gap-10">
      <CalendlyConnection
        settings={data}
        onSaved={(next) => void mutate(next, { revalidate: false })}
        onReload={() => void mutate()}
      />
      {data.calendly.token_set && (
        <EventTypeLinks
          // A new token is read afresh: the list it gives may differ.
          key={data.calendly.connected_at ?? ""}
          accountKey={`${user?.id}:${data.calendly.connected_at ?? ""}`}
          windowDays={data.window_days}
          intervalMinutes={data.interval_minutes}
        />
      )}
      <p className="text-body-xs-regular text-tertiary">{t("pz-meetings:settings.foot")}</p>
    </div>
  );
}
