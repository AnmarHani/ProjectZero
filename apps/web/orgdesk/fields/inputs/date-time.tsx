// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { observer } from "mobx-react";
import { CalendarOutline } from "@makeplane/propel/icons";
import { DateSelect } from "@plane/blocks/property-select";
import { Select } from "@plane/blocks/select";
import { useTranslation } from "@plane/i18n";
import { cn, getDate, renderFormattedPayloadDate } from "@plane/utils";
import { useUser, useUserProfile } from "@/hooks/store/user";
import { at, timeText, TIMES } from "@/orgdesk/components/personal-tasks/schedule";
import { momentAt, timeFrom, wallClock } from "../time";
import { FieldFrame, pickerLook } from "./frame";
import type { TInputProps } from "./frame";

/** `09:30` */
type TTime = { value: string };

const HALF_HOURS: TTime[] = TIMES.map(({ minutes }) => ({
  value: `${String(Math.floor(minutes / 60)).padStart(2, "0")}:${minutes % 60 ? "30" : "00"}`,
}));
/** The time a new day starts with, as for reminders. */
const MORNING = "09:00";

/** A day, or with `withTime` a day and a time on it, both as they are where the person is. */
export const DateInput = observer(function DateInput(props: TInputProps & { withTime?: boolean }) {
  const { field, value, onChange, disabled, error, compact, id, label, description, withTime } = props;
  const { t, currentLocale } = useTranslation();
  const { data: currentUser } = useUser();
  const { data: profile } = useUserProfile();
  const timeZone = currentUser?.user_timezone ?? "UTC";
  const { variant, className } = pickerLook(compact);
  const [isChoosingTime, setIsChoosingTime] = useState(false);

  const given = typeof value === "string" ? value : null;
  const [day, time = MORNING] = withTime && given ? wallClock(new Date(given), timeZone) : [given];

  const choose = (nextDay: string | null | undefined, nextTime: string) => {
    if (!nextDay) return onChange(null);
    onChange(withTime ? momentAt(nextDay, nextTime, timeZone) : nextDay);
  };
  const nameOf = (one: TTime) => {
    const [hours, minutes] = one.value.split(":").map(Number);
    return timeText(at(new Date(2024, 0, 1), hours * 60 + minutes), currentLocale);
  };
  /** Every half hour, and any other time that is typed. */
  const find = async ({ search = "" }: { search?: string }) => {
    const typed = timeFrom(search);
    const found = HALF_HOURS.filter((one) => nameOf(one).toLowerCase().includes(search.trim().toLowerCase()));
    const isNew = typed && !found.some((one) => one.value === typed);
    return { results: isNew ? [{ value: typed }, ...found] : found };
  };

  return (
    <FieldFrame
      compact={compact}
      id={id}
      label={label}
      description={description}
      required={field.required}
      error={error}
    >
      {/* The panel of a work item has no room for both in one line. */}
      <div className={cn("flex items-center", compact ? "h-full" : "gap-2", compact === true && "flex-wrap")}>
        <DateSelect
          value={getDate(day) ?? null}
          onChange={(date) => choose(renderFormattedPayloadDate(date), time)}
          placeholder={t(compact ? "common.none" : "od-forms:choose_date")}
          icon={compact ? undefined : <CalendarOutline />}
          weekStartsOn={profile?.start_of_the_week}
          variant={variant}
          className={cn(className, withTime && day && compact && "w-auto")}
          disabled={disabled}
          clearable={!field.required}
          clearLabel={t("common.clear")}
        />
        {withTime && day && (
          <Select<TTime>
            infinite
            value={{ value: time }}
            getValues={find}
            getOptionValue={(one) => one.value}
            getOptionLabel={nameOf}
            open={isChoosingTime}
            onOpenChange={setIsChoosingTime}
            onChange={(next) => next && choose(day, next)}
            onSearchSubmit={(typed) => {
              const next = timeFrom(typed);
              if (!next) return;
              choose(day, next);
              setIsChoosingTime(false);
            }}
            placeholder={t("od-fields:time")}
            pinSelected={false}
            disabled={disabled}
          >
            <Select.Trigger variant={variant} className={cn(className, compact ? "w-auto" : "w-36 shrink-0")}>
              <Select.Value />
            </Select.Trigger>
          </Select>
        )}
      </div>
    </FieldFrame>
  );
});
