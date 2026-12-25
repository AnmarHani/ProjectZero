// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import useSWR from "swr";
import { Switch } from "@makeplane/propel/components/switch";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { useUser } from "@/hooks/store/user";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { inGroups } from "@/projectzero/notices/groups";
import { DRAWINGS } from "@/projectzero/pictures/drawings";
import { Picture } from "@/projectzero/pictures/picture";
import { notifyPrefService } from "@/projectzero/services/notify-pref.service";
import type { TNoticeKind } from "@/projectzero/services/notify-pref.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { StepFrame } from "@/projectzero/setup/guide/step-frame";
import { StepLoader } from "@/projectzero/setup/guide/step-loader";
import type { TWelcomeProps } from "./welcome";

/** One switch for each subject. The settings have one for every single kind. */
export const EmailsScreen = observer(function EmailsScreen({ nav }: TWelcomeProps) {
  const { t, currentLocale } = useTranslation();
  const { data: user } = useUser();
  const { data, error, mutate } = useSWR(
    user ? ["pz-notification-preferences", user.id, currentLocale] : null,
    notifyPrefService.list
  );

  const save = async (kinds: TNoticeKind[], email: boolean) => {
    const changing = kinds.filter((kind) => kind.email !== email);
    const names = new Set(changing.map(({ kind }) => kind));
    const all = async () => {
      let saved: TNoticeKind[] = [];
      // The server takes one kind at a time and answers with all of them.
      // oxlint-disable-next-line no-await-in-loop
      for (const { kind } of changing) saved = await notifyPrefService.save({ kind, email });
      return saved;
    };
    try {
      await mutate(all(), {
        optimisticData: (before = []) => before.map((one) => (names.has(one.kind) ? { ...one, email } : one)),
      });
    } catch (refusal) {
      setToast({
        type: "error",
        title: t("pz-welcome:not_saved"),
        message: (refusal as TPzError).message || t("pz-settings:try_again"),
      });
    }
  };

  if (error && !data) return <CouldNotLoad title={t("pz-request-notices:could_not_load")} retry={mutate} />;
  if (!data) return <StepLoader />;
  const groups = inGroups(data.filter(({ email_state }) => email_state !== "off"));

  return (
    <StepFrame
      nav={nav}
      title={t("pz-welcome:emails.title")}
      about={t("pz-welcome:emails.about")}
      continueLabel={t("pz-welcome:start")}
      stage={<Picture label={t("pz-welcome:emails.picture")}>{DRAWINGS.mail()}</Picture>}
    >
      <ul className="divide-y divide-subtle rounded-lg border border-subtle">
        {groups.map(({ key, label, kinds }) => {
          const open = kinds.filter(({ email_state }) => email_state !== "required");
          const isLocked = open.length === 0;
          return (
            <li key={key} className="flex items-center justify-between gap-4 px-4 py-3">
              <div className="flex min-w-0 flex-col gap-0.5">
                <span className="text-body-sm-medium text-primary">{label}</span>
                {isLocked && (
                  <span className="text-caption-md-regular text-tertiary">{t("pz-request-notices:required")}</span>
                )}
              </div>
              <Switch
                size="sm"
                checked={isLocked || open.some(({ email }) => email)}
                disabled={isLocked}
                aria-label={label}
                onCheckedChange={(isOn) => void save(open, isOn)}
              />
            </li>
          );
        })}
      </ul>
      {groups.length === 0 && <p className="text-body-sm-regular text-secondary">{t("pz-welcome:emails.none")}</p>}
    </StepFrame>
  );
});
