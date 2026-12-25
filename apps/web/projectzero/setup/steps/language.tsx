// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { sortBy } from "lodash-es";
import useSWR from "swr";
import { SelectField } from "@makeplane/propel/components/select-field";
import { SUPPORTED_LANGUAGES, useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { TimezoneSelect } from "@/components/global/timezone-select";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { dayName } from "@/projectzero/components/personal-tasks/schedule";
import type { TOrgSettings } from "@/projectzero/services/org-settings.service";
import { orgSettingsService } from "@/projectzero/services/org-settings.service";
import type { TWorkingDays } from "@/projectzero/services/working-days.service";
import { workingDaysService } from "@/projectzero/services/working-days.service";
import { Choice } from "../guide/choice";
import { StepFrame } from "../guide/step-frame";
import type { TStepProps } from "../guide/step-frame";
import { StepLoader } from "../guide/step-loader";

/** The days of a week from its first day, as the server counts them: 0 is Monday. */
const weekFrom = (first: number) => Array.from({ length: 7 }, (_, n) => (first + n) % 7);

export function LanguageStep({ nav }: TStepProps) {
  const { t } = useTranslation();
  const settings = useSWR("pz-org-settings", orgSettingsService.load, { revalidateOnFocus: false });
  const week = useSWR("pz-working-days", workingDaysService.load, { revalidateOnFocus: false });
  if (settings.error || week.error)
    return (
      <CouldNotLoad
        title={t("pz-setup:could_not_load")}
        retry={() => Promise.all([settings.mutate(), week.mutate()])}
      />
    );
  if (!settings.data || !week.data) return <StepLoader />;
  return (
    <LanguageForm
      nav={nav}
      settings={settings.data}
      week={week.data}
      onSaved={async (nextSettings, nextWeek) => {
        await settings.mutate(nextSettings, { revalidate: false });
        await week.mutate(nextWeek, { revalidate: false });
      }}
    />
  );
}

type Props = {
  nav: TStepProps["nav"];
  settings: TOrgSettings;
  week: TWorkingDays;
  onSaved: (settings: TOrgSettings, week: TWorkingDays) => Promise<void>;
};

function LanguageForm({ nav, settings, week, onSaved }: Props) {
  const { t, currentLocale } = useTranslation();
  const [locale, setLocale] = useState(settings.default_locale);
  const [timezone, setTimezone] = useState(settings.timezone);
  const [starts, setStarts] = useState(week.week_starts);
  const [working, setWorking] = useState(week.working_days);

  const save = async () => {
    const nextWeek = await workingDaysService.change({
      week_starts: starts,
      working_days: sortBy(working),
      holidays: week.holidays,
    });
    const nextSettings = await orgSettingsService.change({ default_locale: locale, timezone });
    await onSaved(nextSettings, nextWeek);
  };

  return (
    <StepFrame
      nav={nav}
      title={t("pz-setup:steps.language.title")}
      about={t("pz-setup:steps.language.about")}
      onContinue={save}
      isReady={working.length > 0}
      stage={<WeekPicture locale={locale} timezone={timezone} starts={starts} working={working} />}
    >
      <div className="flex flex-col gap-2">
        <span id="setup-language" className="text-body-xs-medium text-secondary">
          {t("pz-setup:steps.language.new_people")}
        </span>
        <div role="radiogroup" aria-labelledby="setup-language" className="grid grid-cols-2 gap-3">
          {SUPPORTED_LANGUAGES.map(({ value, label }) => (
            <Choice
              key={value}
              kind="one"
              title={label}
              isChosen={locale === value}
              onChoose={() => setLocale(value as TOrgSettings["default_locale"])}
            />
          ))}
        </div>
      </div>
      <TimezoneSelect value={timezone} onChange={setTimezone} fieldLabel={t("timezone")} label={t("timezone")} />
      <div className="flex flex-col gap-2">
        <span id="setup-days" className="text-body-xs-medium text-secondary">
          {t("pz-working-days:days")}
        </span>
        <div role="group" aria-labelledby="setup-days" className="grid grid-cols-4 gap-1.5 sm:grid-cols-7">
          {weekFrom(starts).map((day) => {
            const isWorking = working.includes(day);
            return (
              <button
                key={day}
                type="button"
                aria-pressed={isWorking}
                aria-label={dayName(day, currentLocale, "long")}
                onClick={() => setWorking(isWorking ? working.filter((one) => one !== day) : [...working, day])}
                className={cn(
                  "h-11 min-w-0 truncate rounded-md border border-subtle px-0.5 text-body-xs-medium text-tertiary transition-colors hover:border-strong",
                  { "border-accent-strong bg-accent-subtle text-accent-primary": isWorking }
                )}
              >
                {dayName(day, currentLocale, "short")}
              </button>
            );
          })}
        </div>
      </div>
      <SelectField<number>
        size="lg"
        label={t("pz-working-days:week_starts")}
        options={weekFrom(0).map((day) => ({ value: day, label: dayName(day, currentLocale, "long") }))}
        value={starts}
        onValueChange={(day) => day !== null && setStarts(day)}
      />
    </StepFrame>
  );
}

/** In the language that is chosen, not in the reader's. */
const HELLO = { en: "Hello, team", ar: "أهلًا بالفريق" };

type TWeek = { locale: TOrgSettings["default_locale"]; timezone: string; starts: number; working: number[] };

/** A week as the organization works it, and what time it is there. */
function WeekPicture({ locale, timezone, starts, working }: TWeek) {
  const [now] = useState(() => new Date());
  const time = new Intl.DateTimeFormat(locale === "ar" ? "ar-u-nu-latn" : "en", {
    hour: "numeric",
    minute: "2-digit",
    timeZone: timezone,
  });
  const [hour = 0, minute = 0] = new Intl.DateTimeFormat("en-GB", {
    hour: "2-digit",
    minute: "2-digit",
    timeZone: timezone,
  })
    .format(now)
    .split(":")
    .map(Number);

  return (
    <div
      dir={locale === "ar" ? "rtl" : "ltr"}
      lang={locale}
      className="flex flex-col gap-6 rounded-lg bg-surface-1 p-6 text-primary shadow-raised-200"
    >
      <div className="flex items-center gap-4">
        <svg viewBox="-32 -32 64 64" className="size-16 shrink-0" aria-hidden="true">
          <circle r="28" fill="var(--bg-accent-subtle)" stroke="var(--bg-accent-primary)" strokeWidth="4" />
          <g strokeLinecap="round" className="[&_path]:transition-transform [&_path]:duration-500">
            <path
              d="M0 0V-13"
              stroke="#f0a92e"
              strokeWidth="5"
              style={{ transform: `rotate(${(hour % 12) * 30 + minute / 2}deg)` }}
            />
            <path
              d="M0 0V-19"
              stroke="var(--bg-accent-primary)"
              strokeWidth="3.5"
              style={{ transform: `rotate(${minute * 6}deg)` }}
            />
          </g>
        </svg>
        <div className="min-w-0">
          <p className="text-h4-semibold">{HELLO[locale]}</p>
          <p className="text-body-sm-regular text-tertiary">{time.format(now)}</p>
        </div>
      </div>
      <div className="flex h-44 items-end gap-2" aria-hidden="true">
        {weekFrom(starts).map((day) => {
          const isWorking = working.includes(day);
          return (
            <div key={day} className="flex min-w-0 flex-1 flex-col items-center gap-2">
              <span
                className={cn(
                  "w-full rounded-md bg-layer-3 transition-[height] duration-300 motion-reduce:transition-none",
                  {
                    "bg-accent-primary": isWorking,
                  }
                )}
                style={{ height: isWorking ? 136 : 28 }}
              />
              <span className="max-w-full truncate text-caption-md-medium text-tertiary">
                {dayName(day, locale, "short")}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}
