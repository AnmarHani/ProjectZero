// SPDX-License-Identifier: AGPL-3.0-only

import useSWR from "swr";
import { EmptyStateCompact } from "@plane/blocks/empty-state";
import { Loader } from "@plane/blocks/skeleton";
import { WORKSPACE_SETTINGS } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { SettingsHeading } from "@/components/settings/heading";
import { meetingSettingsService } from "@/orgdesk/services/meetings-settings.service";
import { CalendlyConnection } from "./connection";
import { EventTypeLinks } from "./links";

/** The settings page "Meetings" (design-ui 8.24). It opens nothing of a Meeting itself. */
export function MeetingsSettings() {
  const { t } = useTranslation();
  const { data, error, mutate } = useSWR("od-meeting-settings", meetingSettingsService.load, {
    revalidateOnFocus: false,
    revalidateOnReconnect: false,
  });

  if (error)
    return (
      <EmptyStateCompact
        assetKey="unknown"
        title={t("od-meetings:settings.could_not_load")}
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
      <SettingsHeading
        variant="h4"
        title={t(WORKSPACE_SETTINGS.meetings.i18n_label)}
        description={t("od-meetings:settings.intro")}
      />
      <CalendlyConnection
        settings={data}
        onSaved={(next) => void mutate(next, { revalidate: false })}
        onReload={() => void mutate()}
      />
      {data.calendly.token_set && (
        <EventTypeLinks
          // A new token is read afresh: the list it gives may differ.
          key={data.calendly.connected_at ?? ""}
          windowDays={data.window_days}
          intervalMinutes={data.interval_minutes}
        />
      )}
      <p className="text-body-xs-regular text-tertiary">{t("od-meetings:settings.foot")}</p>
    </div>
  );
}
