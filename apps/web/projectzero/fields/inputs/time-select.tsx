// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { Select } from "@plane/blocks/select";
import type { SelectVariant } from "@plane/blocks/select";
import { useTranslation } from "@plane/i18n";
import { at, timeText, TIMES } from "@/projectzero/components/personal-tasks/schedule";
import { timeFrom } from "../time";

/** `09:30` */
type TTime = { value: string };

const HALF_HOURS: TTime[] = TIMES.map(({ minutes }) => ({
  value: `${String(Math.floor(minutes / 60)).padStart(2, "0")}:${minutes % 60 ? "30" : "00"}`,
}));

type Props = {
  value: string;
  onChange: (time: string) => void;
  variant: SelectVariant;
  className?: string;
  disabled?: boolean;
};

/** Every half hour, and any other time that is typed. */
export function TimeSelect({ value, onChange, variant, className, disabled }: Props) {
  const { t, currentLocale } = useTranslation();
  const [isOpen, setIsOpen] = useState(false);
  const nameOf = (one: TTime) => {
    const [hours, minutes] = one.value.split(":").map(Number);
    return timeText(at(new Date(2024, 0, 1), hours * 60 + minutes), currentLocale);
  };
  const find = async ({ search = "" }: { search?: string }) => {
    const typed = timeFrom(search);
    const found = HALF_HOURS.filter((one) => nameOf(one).toLowerCase().includes(search.trim().toLowerCase()));
    const isNew = typed && !found.some((one) => one.value === typed);
    return { results: isNew ? [{ value: typed }, ...found] : found };
  };
  return (
    <Select<TTime>
      infinite
      value={{ value }}
      getValues={find}
      getOptionValue={(one) => one.value}
      getOptionLabel={nameOf}
      open={isOpen}
      onOpenChange={setIsOpen}
      onChange={(next) => next && onChange(next)}
      onSearchSubmit={(typed) => {
        const next = timeFrom(typed);
        if (!next) return;
        onChange(next);
        setIsOpen(false);
      }}
      placeholder={t("pz-fields:time")}
      pinSelected={false}
      disabled={disabled}
    >
      <Select.Trigger variant={variant} className={className}>
        <Select.Value />
      </Select.Trigger>
    </Select>
  );
}
