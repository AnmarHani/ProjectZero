// SPDX-License-Identifier: AGPL-3.0-only

import useSWR from "swr";
import { Radio, RadioGroup } from "@makeplane/propel/components/radio";
import { Loader } from "@plane/blocks/skeleton";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { SettingsHeading } from "@/components/settings/heading";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { EMAIL_STATES, emailSettingsService } from "@/projectzero/services/email-settings.service";
import type { TEmailGroup, TEmailState } from "@/projectzero/services/email-settings.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";

const COLUMNS =
  "grid grid-cols-[minmax(0,1fr)_repeat(3,3.5rem)] items-center gap-x-2 sm:grid-cols-[minmax(0,1fr)_repeat(3,5.5rem)]";

const withState = (groups: TEmailGroup[], kind: string, state: TEmailState) =>
  groups.map((group) => ({
    ...group,
    kinds: group.kinds.map((one) => (one.kind === kind ? { ...one, state } : one)),
  }));

/** For every notice that can go by email: off, left to each person, or required. */
export function NoticeRules() {
  const { t, currentLocale } = useTranslation();
  const { data, error, mutate } = useSWR(["pz-email-kinds", currentLocale], emailSettingsService.kinds);

  const save = async (kind: string, state: TEmailState) => {
    try {
      await mutate(emailSettingsService.saveKind(kind, state), {
        optimisticData: (groups = []) => withState(groups, kind, state),
      });
    } catch (refusal) {
      const { message } = refusal as TPzError;
      setToast({
        type: "error",
        title: t("pz-email:rules.not_saved"),
        message: message || t("pz-common:try_again"),
      });
    }
  };

  if (error && !data) return <CouldNotLoad title={t("pz-email:rules.could_not_load")} retry={mutate} />;
  if (!data)
    return (
      <Loader className="flex flex-col gap-3">
        <Loader.Item height="160px" width="100%" />
        <Loader.Item height="240px" width="100%" />
      </Loader>
    );

  return (
    <div className="flex flex-col gap-6">
      <SettingsHeading variant="h6" title={t("pz-email:rules.title")} description={t("pz-email:rules.about")} />
      <dl className="grid gap-x-6 gap-y-3 sm:grid-cols-3">
        {EMAIL_STATES.map((state) => (
          <div key={state} className="flex flex-col gap-0.5">
            <dt className="text-body-xs-medium text-primary">{t(`pz-email:rules.${state}`)}</dt>
            <dd className="text-caption-md-regular text-tertiary">{t(`pz-email:rules.${state}_about`)}</dd>
          </div>
        ))}
      </dl>
      {data.map(({ key, label, kinds }) => (
        <section
          key={key}
          aria-labelledby={`email-rules-${key}`}
          className="overflow-hidden rounded-lg border border-subtle"
        >
          <div className={`${COLUMNS} border-b border-subtle bg-layer-1 px-4 py-2`}>
            <h2 id={`email-rules-${key}`} className="text-body-xs-medium text-primary">
              {label}
            </h2>
            {/* Each choice says its own name, so the headings are only for the eye. */}
            {EMAIL_STATES.map((state) => (
              <span key={state} aria-hidden className="text-center text-caption-md-regular text-secondary">
                {kinds.some((kind) => kind.state) && t(`pz-email:rules.${state}`)}
              </span>
            ))}
          </div>
          <div className="divide-y divide-subtle">
            {kinds.map((kind) =>
              kind.state ? (
                <RadioGroup<TEmailState>
                  key={kind.kind}
                  density="compact"
                  aria-label={kind.label}
                  value={kind.state}
                  onValueChange={(state) => void save(kind.kind, state)}
                  render={<div className={`${COLUMNS} min-h-11 px-4 py-2`} />}
                >
                  <span className="text-body-xs-regular text-primary">{kind.label}</span>
                  {EMAIL_STATES.map((state) => (
                    <span key={state} className="flex justify-center">
                      <Radio value={state} aria-label={t(`pz-email:rules.${state}`)} />
                    </span>
                  ))}
                </RadioGroup>
              ) : (
                <div key={kind.kind} className="flex min-h-11 items-center justify-between gap-4 px-4 py-2">
                  <span className="text-body-xs-regular text-primary">{kind.label}</span>
                  <span className="text-caption-md-regular text-tertiary">{t("pz-email:rules.always")}</span>
                </div>
              )
            )}
          </div>
        </section>
      ))}
    </div>
  );
}
