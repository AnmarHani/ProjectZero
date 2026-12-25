// SPDX-License-Identifier: AGPL-3.0-only

import { Button } from "@makeplane/propel/components/button";
import { useTranslation } from "@plane/i18n";
import { isolated } from "@/projectzero/i18n/label";
import { dateText } from "@/projectzero/i18n/dates";
import type { TLeave } from "./leave.service";
import { useLeave } from "./use-leave";
import { useLeaveForm } from "./use-leave-form";

/** What is true today, in one sentence. */
export function useLeaveSentence() {
  const { t, currentLocale } = useTranslation();
  return ({ now, ends_on, starts_on, decides }: TLeave): string => {
    const date = isolated(dateText(ends_on, currentLocale));
    if (!now) return t("pz-leave:from_until", { from: isolated(dateText(starts_on, currentLocale)), until: date });
    const until = t("pz-leave:you_are_away", { date });
    return `${until} ${decides ? t("pz-leave:decides", { name: isolated(decides.display_name) }) : t("pz-leave:nobody_decides")}`;
  };
}

/** "Leave and stand-in" on the page of a person's preferences. */
export function ProjectZeroLeavePreferences() {
  const { t } = useTranslation();
  const { data: leave, error, mutate } = useLeave();

  const body = () => {
    if (leave !== undefined)
      return <Form key={`${leave?.starts_on} ${leave?.ends_on} ${leave?.stand_in?.id}`} leave={leave} />;
    if (!error) return <div aria-hidden="true" className="h-36 animate-pulse rounded-md bg-layer-1" />;
    return (
      <div className="flex flex-wrap items-center gap-3 text-body-xs-regular text-tertiary">
        {t("pz-leave:could_not_load")}
        <Button variant="secondary" size="sm" stretch="auto" label={t("common.retry")} onClick={() => void mutate()} />
      </div>
    );
  };

  return (
    <section aria-labelledby="pz-leave-heading" className="flex flex-col gap-y-3">
      <div className="flex flex-col gap-1">
        <h3 id="pz-leave-heading" className="text-h6-medium text-primary">
          {t("pz-leave:title")}
        </h3>
        <p className="text-body-xs-regular text-tertiary">{t("pz-leave:about")}</p>
      </div>
      {body()}
    </section>
  );
}

function Form({ leave }: { leave: TLeave | null }) {
  const { t } = useTranslation();
  const sentence = useLeaveSentence();
  const { fields, dialog, isBusy, isSame, save, end } = useLeaveForm(leave);
  return (
    <form
      className="flex max-w-2xl flex-col gap-4"
      onSubmit={(event) => {
        event.preventDefault();
        void save();
      }}
    >
      {leave && <p className="text-body-xs-medium text-primary">{sentence(leave)}</p>}
      {fields}
      <div className="flex flex-wrap gap-2">
        <Button
          type="submit"
          variant="primary"
          size="md"
          stretch="auto"
          label={t("pz-leave:save")}
          loading={isBusy}
          disabled={isSame}
        />
        {leave && (
          <Button
            variant="secondary"
            size="md"
            stretch="auto"
            label={t(leave.now ? "pz-leave:end" : "pz-leave:remove")}
            disabled={isBusy}
            onClick={() => void end()}
          />
        )}
      </div>
      {dialog}
    </form>
  );
}
