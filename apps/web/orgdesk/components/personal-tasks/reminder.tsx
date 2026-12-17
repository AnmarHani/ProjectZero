// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { DateSelect } from "@plane/blocks/property-select";
import { Select } from "@plane/blocks/select";
import { useTranslation } from "@plane/i18n";
import { useUserProfile } from "@/hooks/store/user";
import { at, minutesOf, remindOn, timesLeft, timeText } from "./schedule";
import type { TTime } from "./schedule";

type Props = { value: string | null; onChange: (value: string | null) => void; disabled: boolean };

/** A day, and then a time on that day. */
export const ReminderSelect = observer(function ReminderSelect({ value, onChange, disabled }: Props) {
  const { t, currentLocale } = useTranslation();
  const { data: profile } = useUserProfile();
  const now = new Date();
  const moment = value ? new Date(value) : null;

  return (
    <>
      <DateSelect
        value={moment}
        onChange={(day) => onChange((day && remindOn(day, moment, now)?.toISOString()) ?? null)}
        // After half past eleven at night, today has no time left.
        minDate={timesLeft(now, now).length ? now : at(now, 24 * 60)}
        placeholder={t("od-personal:reminder.none")}
        tooltipHeading={t("od-personal:reminder.title")}
        weekStartsOn={profile?.start_of_the_week}
        variant="select-ghost-md"
        className="h-8"
        disabled={disabled}
        clearable
      />
      {moment && (
        <Select<TTime>
          value={{ value: String(minutesOf(moment)), minutes: minutesOf(moment) }}
          getValues={() => timesLeft(moment, now)}
          getOptionValue={(time) => time.value}
          getOptionLabel={(time) => timeText(at(moment, time.minutes), currentLocale)}
          onChange={(minutes) => minutes && onChange(at(moment, Number(minutes)).toISOString())}
          placeholder={t("od-personal:reminder.time")}
          showSearch={false}
          pinSelected={false}
          disabled={disabled}
        >
          <Select.Trigger variant="select-ghost-md" className="h-8">
            <Select.Value />
          </Select.Trigger>
        </Select>
      )}
    </>
  );
});
