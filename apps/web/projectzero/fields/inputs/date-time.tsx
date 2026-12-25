// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { CalendarOutline } from "@makeplane/propel/icons";
import { DateSelect } from "@plane/blocks/property-select";
import { useTranslation } from "@plane/i18n";
import { cn, getDate, renderFormattedPayloadDate } from "@plane/utils";
import { useUser, useUserProfile } from "@/hooks/store/user";
import { momentAt, wallClock } from "../time";
import { FieldFrame, pickerLook } from "./frame";
import type { TInputProps } from "./frame";
import { TimeSelect } from "./time-select";

/** The time a new day starts with, as for reminders. */
const MORNING = "09:00";

/** A day, or with `withTime` a day and a time on it, both as they are where the person is. */
export const DateInput = observer(function DateInput(props: TInputProps & { withTime?: boolean }) {
  const { field, value, onChange, disabled, error, compact, id, label, description, withTime } = props;
  const { t } = useTranslation();
  const { data: currentUser } = useUser();
  const { data: profile } = useUserProfile();
  const timeZone = currentUser?.user_timezone ?? "UTC";
  const { variant, className } = pickerLook(compact);

  const given = typeof value === "string" ? value : null;
  const [day, time = MORNING] = withTime && given ? wallClock(new Date(given), timeZone) : [given];

  const choose = (nextDay: string | null | undefined, nextTime: string) => {
    if (!nextDay) return onChange(null);
    onChange(withTime ? momentAt(nextDay, nextTime, timeZone) : nextDay);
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
          placeholder={t(compact ? "common.none" : "pz-forms:choose_date")}
          icon={compact ? undefined : <CalendarOutline />}
          weekStartsOn={profile?.start_of_the_week}
          variant={variant}
          className={cn(className, withTime && day && compact && "w-auto")}
          disabled={disabled}
          clearable={!field.required}
          clearLabel={t("common.clear")}
        />
        {withTime && day && (
          <TimeSelect
            value={time}
            onChange={(next) => choose(day, next)}
            variant={variant}
            className={cn(className, compact ? "w-auto" : "w-36 shrink-0")}
            disabled={disabled}
          />
        )}
      </div>
    </FieldFrame>
  );
});
