// SPDX-License-Identifier: AGPL-3.0-only

import { SelectField } from "@makeplane/propel/components/select-field";
import { useTranslation } from "@plane/i18n";
import { DayField } from "@/projectzero/components/day-field";
import { dateAndTime } from "@/projectzero/i18n/dates";
import { endChoices, endDays, endOf } from "./model";
import type { TEndChoice } from "./model";

export type TEnd = { choice: TEndChoice; day: string };

type Props = {
  value: TEnd;
  onChange: (end: TEnd) => void;
  /** The longest lifetime in days that the organization allows, or null for any. */
  longest: number | null;
  error?: string;
};

/** When a token stops working. */
export function EndField({ value: { choice, day }, onChange, longest, error }: Props) {
  const { t } = useTranslation();
  const end = endOf(choice, day);
  const limit = longest ? t("pz-tokens:form.end_limit", { days: longest }) : "";
  const labelOf = (each: TEndChoice) =>
    each === "day" || each === "never" ? t(`pz-tokens:end.${each}`) : t("pz-tokens:end.days", { days: Number(each) });

  return (
    <div className="flex flex-col gap-3">
      <SelectField<TEndChoice>
        size="lg"
        label={t("pz-tokens:form.end")}
        options={endChoices(longest).map((each) => ({ value: each, label: labelOf(each) }))}
        value={choice}
        onValueChange={(next) => next && onChange({ choice: next, day })}
        hint={
          choice === "never"
            ? t("pz-tokens:form.end_never")
            : `${end ? t("pz-tokens:form.end_at", { date: dateAndTime(end) }) : ""} ${limit}`.trim()
        }
      />
      {choice === "day" && (
        <DayField
          label={t("pz-tokens:form.end_day")}
          value={day}
          onChange={(next) => onChange({ choice, day: next })}
          error={error}
          {...endDays(longest)}
          required
        />
      )}
    </div>
  );
}
