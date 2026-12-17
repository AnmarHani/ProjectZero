// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import useSWR from "swr";
import { Switch } from "@makeplane/propel/components/switch";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { DataTable } from "@/components/common/data-table";
import type { DataTableColumn } from "@/components/common/data-table";
import { ProfileSettingsHeading } from "@/components/settings/profile/heading";
import { useUser } from "@/hooks/store/user";
import { CouldNotLoad } from "@/orgdesk/components/could-not-load";
import { notifyPrefService } from "@/orgdesk/services/notify-pref.service";
import type { TNoticeKind } from "@/orgdesk/services/notify-pref.service";
import type { TOdError } from "@/orgdesk/services/od-api.service";

const PLACES = ["in_app", "email"] as const;

/** Where a person hears about requests, under Plane's switches for work items. */
export const RequestPreferences = observer(function RequestPreferences() {
  const { t, currentLocale } = useTranslation();
  const { data: currentUser } = useUser();
  const { data, error, mutate } = useSWR(
    currentUser ? ["od-notification-preferences", currentUser.id, currentLocale] : null,
    notifyPrefService.list
  );
  const kinds = data?.filter(({ label }) => label) ?? [];

  const save = async (changed: TNoticeKind) => {
    try {
      await mutate(notifyPrefService.save(changed), {
        optimisticData: (all = []) => all.map((one) => (one.kind === changed.kind ? changed : one)),
      });
    } catch (refusal) {
      const { message } = refusal as TOdError;
      setToast({
        type: "error",
        title: t("od-request-notices:not_saved"),
        message: message || t("od-common:try_again"),
      });
    }
  };

  const columns: DataTableColumn<TNoticeKind>[] = [
    {
      key: "label",
      content: t("od-request-notices:when"),
      tdRender: ({ label }) => <div className="py-1 whitespace-normal text-primary">{label}</div>,
    },
    ...PLACES.map((place) => ({
      key: place,
      content: t(`od-request-notices:${place}`),
      tdRender: (kind: TNoticeKind) => (
        <Switch
          size="sm"
          checked={kind[place]}
          aria-label={`${kind.label}: ${t(`od-request-notices:${place}`)}`}
          onCheckedChange={(isOn) => void save({ ...kind, [place]: isOn })}
        />
      ),
    })),
  ];

  return (
    <section className="mt-10 flex flex-col gap-4">
      <ProfileSettingsHeading title={t("od-request-notices:title")} description={t("od-request-notices:description")} />
      {error && !data ? (
        <CouldNotLoad title={t("od-request-notices:could_not_load")} retry={mutate} />
      ) : (
        <>
          <DataTable
            columns={columns}
            data={kinds.filter(({ needs_action }) => !needs_action)}
            keyExtractor={({ kind }) => kind}
            isLoading={!data}
          />
          {data && (
            <div className="flex flex-col gap-1 text-body-xs-regular text-tertiary">
              <p>{t("od-request-notices:always")}</p>
              <ul className="list-disc ps-5">
                {kinds
                  .filter(({ needs_action }) => needs_action)
                  .map(({ kind, label }) => (
                    <li key={kind}>{label}</li>
                  ))}
              </ul>
            </div>
          )}
        </>
      )}
    </section>
  );
});
