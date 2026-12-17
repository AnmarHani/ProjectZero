// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { NumberField } from "@makeplane/propel/components/number-field";
import { Toggle } from "@makeplane/propel/components/toggle";
import { AddOutline, MinusOutline, RepeatOutline } from "@makeplane/propel/icons";
import { Select } from "@plane/blocks/select";
import { useTranslation } from "@plane/i18n";
import { useUserProfile } from "@/hooks/store/user";
import type { TRepeat } from "@/orgdesk/services/personal-task.service";
import { dayName, listOf, REPEAT_UNITS, weekFrom } from "./schedule";

/** "Every 2 weeks on Sunday and Tuesday" */
export const useRepeatText = () => {
  const { t, currentLocale } = useTranslation();
  const { data: profile } = useUserProfile();
  return ({ unit, every, days }: TRepeat) => {
    const often = t(`od-personal:repeat.every_${unit}`, { n: every });
    if (!days?.length) return often;
    const inOrder = weekFrom(profile?.start_of_the_week ?? 0).filter((day) => days.includes(day));
    const names = inOrder.map((day) => dayName(day, currentLocale, "long"));
    return t("od-personal:repeat.on", { often, days: listOf(names, currentLocale) });
  };
};

type TUnit = TRepeat["unit"] | "never";
const UNITS: TUnit[] = ["never", ...REPEAT_UNITS];

type Props = {
  value: TRepeat | null;
  onChange: (value: TRepeat | null) => void;
  disabled: boolean;
  /** A property row, or a pill as under the description of a new work item. */
  variant?: "select-ghost-md" | "pill-md";
};

export function RepeatSelect({ value, onChange, disabled, variant = "select-ghost-md" }: Props) {
  const { t } = useTranslation();
  return (
    <Select<TUnit>
      value={value?.unit ?? "never"}
      getValues={() => UNITS}
      getOptionValue={(unit) => unit}
      getOptionLabel={(unit) => t(`od-personal:repeat.${unit}`)}
      onChange={(unit) => onChange(unit && unit !== "never" ? { unit: unit as TRepeat["unit"], every: 1 } : null)}
      // The control is named after it: "Repeat, Weekly".
      placeholder={t("od-personal:repeat.title")}
      showSearch={false}
      pinSelected={false}
      disabled={disabled}
    >
      <Select.Trigger
        variant={variant}
        className={variant === "pill-md" ? "" : "h-8"}
        prependIcon={variant === "pill-md" ? <RepeatOutline /> : undefined}
      >
        <Select.Value />
      </Select.Trigger>
    </Select>
  );
}

type DetailsProps = { value: TRepeat; onChange: (value: TRepeat) => void };

/** How often, and for weeks on which days. */
export const RepeatDetails = observer(function RepeatDetails({ value, onChange }: DetailsProps) {
  const { t, currentLocale } = useTranslation();
  const { data: profile } = useUserProfile();
  const days = value.days ?? [];
  return (
    <div className="flex flex-col gap-2">
      <div className="flex items-center gap-2 text-body-xs-regular text-secondary">
        <span>{t("od-personal:repeat.interval")}</span>
        <div className="w-24">
          <NumberField
            size="md"
            aria-label={t("od-personal:repeat.interval")}
            min={1}
            max={99}
            value={value.every}
            onValueChange={(every) => every && onChange({ ...value, every })}
            decrement={
              <IconButton
                variant="ghost"
                size="sm"
                aria-label={t("od-personal:repeat.less")}
                icon={<Icon icon={MinusOutline} />}
              />
            }
            increment={
              <IconButton
                variant="ghost"
                size="sm"
                aria-label={t("od-personal:repeat.more")}
                icon={<Icon icon={AddOutline} />}
              />
            }
          />
        </div>
        <span>{t(`od-personal:repeat.unit_${value.unit}`, { n: value.every })}</span>
      </div>
      {value.unit === "week" && (
        <div role="group" aria-label={t("od-personal:repeat.days")} className="flex flex-wrap gap-1">
          {weekFrom(profile?.start_of_the_week ?? 0).map((day) => (
            <Toggle
              key={day}
              size="sm"
              label={dayName(day, currentLocale, "narrow")}
              aria-label={dayName(day, currentLocale, "long")}
              pressed={days.includes(day)}
              onPressedChange={(isOn) =>
                onChange({ ...value, days: isOn ? [...days, day] : days.filter((other) => other !== day) })
              }
            />
          ))}
        </div>
      )}
      <p className="text-caption-sm-regular text-tertiary">{t("od-personal:repeat.hint")}</p>
    </div>
  );
});
