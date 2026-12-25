// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { observer } from "mobx-react";
import useSWR from "swr";
import { Switch } from "@makeplane/propel/components/switch";
import { Tab, Tabs, TabsList } from "@makeplane/propel/components/tabs";
import { Loader } from "@plane/blocks/skeleton";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { ProfileSettingsHeading } from "@/components/settings/profile/heading";
import { useUser } from "@/hooks/store/user";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { notifyPrefService } from "@/projectzero/services/notify-pref.service";
import type { TNoticeKind } from "@/projectzero/services/notify-pref.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { inGroups } from "./groups";

type TPlace = "email" | "in_app";

/** What a person hears about, by email and in the inbox. What the organization has decided is locked. */
export const NoticePreferences = observer(function NoticePreferences() {
  const { t, currentLocale } = useTranslation();
  const { data: currentUser } = useUser();
  const [place, setPlace] = useState<TPlace>("email");
  const { data, error, mutate } = useSWR(
    currentUser ? ["pz-notification-preferences", currentUser.id, currentLocale] : null,
    notifyPrefService.list
  );

  const save = async (kind: TNoticeKind, isOn: boolean) => {
    const changed = { ...kind, [place]: isOn };
    try {
      await mutate(notifyPrefService.save({ kind: kind.kind, [place]: isOn }), {
        optimisticData: (all = []) => all.map((one) => (one.kind === kind.kind ? changed : one)),
      });
    } catch (refusal) {
      const { message } = refusal as TPzError;
      setToast({
        type: "error",
        title: t("pz-request-notices:not_saved"),
        message: message || t("pz-common:try_again"),
      });
    }
  };

  /** Why this one cannot be changed. */
  const lockOf = (kind: TNoticeKind) => {
    if (place === "in_app") return kind.needs_action ? t("pz-request-notices:always_in_app") : "";
    return kind.email_state === "required" ? t("pz-request-notices:required") : "";
  };
  const shown = data?.filter((kind) =>
    place === "email" ? kind.email_state !== "off" : kind.in_app !== null || kind.needs_action
  );

  return (
    <div className="flex size-full flex-col gap-6">
      <ProfileSettingsHeading
        title={t("profile.actions.notifications")}
        description={t("pz-request-notices:description")}
      />
      <Tabs variant="underline" value={place} onValueChange={(value) => setPlace(value as TPlace)}>
        <TabsList aria-label={t("pz-request-notices:places")}>
          <Tab value="email" label={t("pz-request-notices:email")} />
          <Tab value="in_app" label={t("pz-request-notices:in_app")} />
        </TabsList>
      </Tabs>
      {error && !data ? (
        <CouldNotLoad title={t("pz-request-notices:could_not_load")} retry={mutate} />
      ) : !shown ? (
        <Loader className="flex flex-col gap-3">
          <Loader.Item height="160px" width="100%" />
          <Loader.Item height="240px" width="100%" />
        </Loader>
      ) : (
        <>
          <p className="text-body-xs-regular text-tertiary">{t(`pz-request-notices:about_${place}`)}</p>
          {inGroups(shown).map(({ key, label, kinds }) => (
            <section key={key} aria-labelledby={`notices-${key}`} className="flex flex-col gap-2">
              <h2 id={`notices-${key}`} className="text-body-sm-medium text-primary">
                {label}
              </h2>
              <ul className="divide-y divide-subtle rounded-lg border border-subtle">
                {kinds.map((kind) => {
                  const lock = lockOf(kind);
                  return (
                    <li key={kind.kind} className="flex min-h-11 items-center justify-between gap-4 px-4 py-2.5">
                      <div className="flex min-w-0 flex-col gap-0.5">
                        <span className="text-body-xs-regular text-primary">{kind.label}</span>
                        {lock && <span className="text-caption-md-regular text-tertiary">{lock}</span>}
                      </div>
                      <Switch
                        size="sm"
                        checked={!!lock || !!kind[place]}
                        disabled={!!lock}
                        aria-label={kind.label}
                        onCheckedChange={(isOn) => void save(kind, isOn)}
                      />
                    </li>
                  );
                })}
              </ul>
            </section>
          ))}
        </>
      )}
    </div>
  );
});
