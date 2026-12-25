// SPDX-License-Identifier: AGPL-3.0-only

import type { ReactNode } from "react";
import { observer } from "mobx-react";
import { CalendarOutline } from "@makeplane/propel/icons";
import { DateSelect } from "@plane/blocks/property-select";
import { useTranslation } from "@plane/i18n";
import { cn, getDate, renderFormattedDate, renderFormattedPayloadDate } from "@plane/utils";
import { useUserProfile } from "@/hooks/store/user";

type Props = {
  label: string;
  /** `2026-01-31`, or "" without one. */
  value: string;
  onChange: (day: string) => void;
  hint?: string;
  error?: string;
  /** The first and the last day that can be chosen. */
  min?: string;
  max?: string;
  required?: boolean;
  disabled?: boolean;
  /** What stands beside the day, such as its time. */
  children?: ReactNode;
};

/** A day in a form. The browser's own box for it would speak the browser's language and not the person's. */
export const DayField = observer(function DayField(props: Props) {
  const { label, value, onChange, hint, error, min, max, required, disabled, children } = props;
  const { t } = useTranslation();
  const { data: profile } = useUserProfile();
  return (
    <div className="flex min-w-0 flex-col gap-1.5">
      <div className="flex min-w-0 flex-wrap items-end gap-2">
        <label className="flex min-w-32 flex-1 flex-col gap-1.5 text-body-xs-medium text-secondary">
          <span>
            {label}
            {required && <span className="text-danger-primary"> *</span>}
            {/* The label names the button in place of what it shows. */}
            {value && <span className="sr-only">, {renderFormattedDate(value)}</span>}
          </span>
          <DateSelect
            value={getDate(value) ?? null}
            onChange={(day) => onChange(renderFormattedPayloadDate(day) ?? "")}
            placeholder={t("pz-forms:choose_date")}
            icon={<CalendarOutline />}
            weekStartsOn={profile?.start_of_the_week}
            minDate={getDate(min)}
            maxDate={getDate(max)}
            variant="select-lg"
            className={cn("w-full", { "border-danger-strong": error })}
            disabled={disabled}
            clearable={!required}
            clearLabel={t("common.clear")}
          />
        </label>
        {children}
      </div>
      {(error || hint) && (
        <p
          role={error ? "alert" : undefined}
          className={cn("text-body-xs-regular", error ? "text-danger-primary" : "text-tertiary")}
        >
          {error || hint}
        </p>
      )}
    </div>
  );
});
