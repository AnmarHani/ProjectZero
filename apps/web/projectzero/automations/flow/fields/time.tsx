// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

// Settings about numbers, days and hours.

import { useState } from "react";
import { observer } from "mobx-react";
import { CalendarOutline } from "@makeplane/propel/icons";
import { DateSelect } from "@plane/blocks/property-select";
import { Select } from "@plane/blocks/select";
import { Switch } from "@makeplane/propel/components/switch";
import { useTranslation } from "@plane/i18n";
import { cn, getDate, renderFormattedPayloadDate } from "@plane/utils";
import { useUserProfile } from "@/hooks/store/user";
import { timeFrom } from "@/projectzero/fields/time";
import type { Step } from "../../model";
import { clock, readShift } from "../sentence";
import { expression, hasValue, onlyValue, pathText } from "../values";
import { ValueChip } from "./chip";
import { Frame, input, type ControlProps } from "./frame";
import { OneOf } from "./pick";
import { InsertSlot, SUITS, Templated } from "./templated";

type NumberProps = {
  value: unknown;
  onChange: (value: number | undefined) => void;
  label: string;
  min?: number | null;
  max?: number | null;
  isInvalid?: boolean;
  disabled?: boolean;
  className?: string;
};

export function NumberInput({ value, onChange, label, min, max, isInvalid, disabled, className }: NumberProps) {
  return (
    <input
      type="number"
      inputMode="decimal"
      aria-label={label}
      aria-invalid={isInvalid}
      className={cn(input, "tabular-nums", className)}
      value={typeof value === "number" || typeof value === "string" ? value : ""}
      min={min ?? undefined}
      max={max ?? undefined}
      disabled={disabled}
      onChange={(event) => onChange(event.target.value === "" ? undefined : event.target.valueAsNumber)}
    />
  );
}

export const NumberField = observer(function NumberField(props: ControlProps) {
  const { field, value, onChange, label, problem, disabled } = props;
  return (
    <Templated {...props}>
      <NumberInput
        label={label}
        value={value}
        min={field.min}
        max={field.max}
        isInvalid={!!problem}
        disabled={disabled}
        onChange={onChange}
      />
    </Templated>
  );
});

const HALF_HOURS = Array.from({ length: 48 }, (_, half) => ({
  value: `${String(Math.floor(half / 2)).padStart(2, "0")}:${half % 2 ? "30" : "00"}`,
}));

type TimeProps = { value: unknown; onChange: (time: string) => void; label: string; disabled?: boolean };

/** Every half hour, and any other time that is typed. */
export function TimeInput({ value, onChange, label, disabled }: TimeProps) {
  const { currentLocale } = useTranslation();
  const nameOf = ({ value: time }: { value: string }) => clock(time, currentLocale);
  const find = async ({ search = "" }: { search?: string }) => {
    const typed = timeFrom(search);
    const found = HALF_HOURS.filter((one) => nameOf(one).toLowerCase().includes(search.trim().toLowerCase()));
    return { results: typed && !found.some((one) => one.value === typed) ? [{ value: typed }, ...found] : found };
  };
  return (
    <Select<{ value: string }>
      infinite
      value={typeof value === "string" && value ? { value } : null}
      getValues={find}
      getOptionValue={(one) => one.value}
      getOptionLabel={nameOf}
      onChange={onChange}
      placeholder={label}
      pinSelected={false}
      disabled={disabled}
    >
      <Select.Trigger variant="select-lg" className="w-full min-w-0 max-md:min-h-11">
        <Select.Value placeholder={label} />
      </Select.Trigger>
    </Select>
  );
}

export const TimeField = observer(function TimeField(props: ControlProps) {
  const { value, onChange, label, disabled } = props;
  return (
    <Templated {...props}>
      <TimeInput label={label} value={value} onChange={onChange} disabled={disabled} />
    </Templated>
  );
});

type DateValue = { value: unknown; onChange: (value: unknown) => void; label: string; step: Step; disabled?: boolean };
type Mode = "day" | "later" | "value";
type Shift = { n: number; workdays: boolean };

const withShift = (path: string, { n, workdays }: Shift) =>
  n ? `{{ ${path} | ${workdays ? "add_workdays" : "add_days"}: ${n} }}` : `{{ ${path} }}`;

/** A fixed day, some days after the run, or a date of an earlier step with some days before or after it. */
export const DateInput = observer(function DateInput({ value, onChange, label, step, disabled }: DateValue) {
  const { t } = useTranslation();
  const { data: profile } = useUserProfile();
  const only = onlyValue(value);
  const relative = value && typeof value === "object" ? String((value as { relative?: string }).relative ?? "") : "";
  const shift: Shift | null = relative
    ? { n: Number(/\d+/.exec(relative)?.[0] ?? 0), workdays: false }
    : only
      ? (readShift(only) ?? (only.filters ? null : { n: 0, workdays: false }))
      : null;
  const isToday = !!relative || (only?.path?.length === 1 && only.path[0] === "today");
  const [mode, setMode] = useState<Mode>(isToday ? "later" : only ? "value" : "day");
  const path = only?.path && !isToday ? pathText(only.path) : "";
  const set = (next: Shift, to = mode === "later" ? "today" : path) => onChange(withShift(to, next));
  const n = Math.abs(shift?.n ?? 0);
  const units = [
    { id: "days", name: t("pz-flow:unit.days", { n }) },
    { id: "workdays", name: t("pz-flow:unit.workdays", { n }) },
  ];
  const distance = (withSide: boolean) => {
    const now = shift ?? { n: 0, workdays: false };
    const sign = now.n < 0 ? -1 : 1;
    return (
      <div className={cn("grid gap-2", withSide ? "grid-cols-[4.5rem_1fr_1fr]" : "grid-cols-[4.5rem_1fr]")}>
        <NumberInput
          label={t("pz-flow:date.how_many")}
          value={Math.abs(now.n)}
          min={0}
          max={365}
          disabled={disabled}
          onChange={(count) => set({ ...now, n: sign * Math.round(count ?? 0) })}
        />
        <OneOf
          label={t("pz-flow:date.unit")}
          value={now.workdays ? "workdays" : "days"}
          options={units}
          disabled={disabled}
          onChange={(unit) => set({ ...now, workdays: unit === "workdays" })}
        />
        {withSide && (
          <OneOf
            label={t("pz-flow:date.side")}
            value={sign < 0 ? "before" : "after"}
            options={["after", "before"].map((side) => ({ id: side, name: t(`pz-flow:date.${side}_it`) }))}
            disabled={disabled || !now.n}
            onChange={(side) => set({ ...now, n: Math.abs(now.n) * (side === "before" ? -1 : 1) })}
          />
        )}
      </div>
    );
  };
  return (
    <div className="flex flex-col gap-2">
      <OneOf
        label={label}
        value={mode}
        options={(["day", "later", "value"] as const).map((each) => ({
          id: each,
          name: t(`pz-flow:date.mode.${each}`),
        }))}
        disabled={disabled}
        onChange={(next) => {
          setMode(next as Mode);
          onChange(next === "later" ? withShift("today", { n: 1, workdays: true }) : undefined);
        }}
      />
      {mode === "day" && (
        <DateSelect
          value={getDate(typeof value === "string" ? value : null) ?? null}
          onChange={(date) => onChange(renderFormattedPayloadDate(date) || undefined)}
          placeholder={t("pz-flow:date.choose")}
          icon={<CalendarOutline />}
          weekStartsOn={profile?.start_of_the_week}
          variant="select-lg"
          className="w-full"
          disabled={disabled}
          clearable
          clearLabel={t("common.clear")}
        />
      )}
      {mode === "later" && distance(false)}
      {mode === "value" && (
        <InsertSlot step={step} suits={SUITS.date} onInsert={onChange}>
          {(button) => (
            <>
              <div className="flex min-h-8 items-center justify-between gap-2 rounded-md border border-strong px-1.5 py-1">
                {only && value ? (
                  <ValueChip
                    step={step}
                    raw={shift ? expression(only.path!) : String(value)}
                    disabled={disabled}
                    onChange={(raw) => onChange(raw ?? undefined)}
                  />
                ) : (
                  <span className="px-1 text-body-sm-regular text-placeholder">{t("pz-flow:date.choose_value")}</span>
                )}
                {!disabled && button}
              </div>
              {only && shift && distance(true)}
            </>
          )}
        </InsertSlot>
      )}
    </div>
  );
});

export const DateField = observer(function DateField(props: ControlProps) {
  const { step, field, value, onChange, id, label, problem, disabled } = props;
  return (
    <Frame id={id} label={label} help={field.help} required={field.required} problem={problem?.message}>
      <DateInput step={step} label={label} value={value} onChange={onChange} disabled={disabled} />
    </Frame>
  );
});

type Duration = { amount?: unknown; unit?: string };
const UNITS = ["minutes", "hours", "days"];

export const DurationField = observer(function DurationField(props: ControlProps) {
  const { step, value, onChange, label, field, id, problem, disabled } = props;
  const { t } = useTranslation();
  const { amount, unit = "days" } = (value ?? {}) as Duration;
  const set = (change: Duration) => onChange({ amount, unit, ...change });
  const row = (
    <div className="grid grid-cols-2 gap-2">
      {hasValue(amount) ? (
        <div className="flex min-h-8 items-center rounded-md border border-strong px-1.5">
          <ValueChip step={step} raw={amount} disabled={disabled} onChange={(raw) => set({ amount: raw ?? 1 })} />
        </div>
      ) : (
        <NumberInput
          label={label}
          value={amount}
          min={1}
          isInvalid={!!problem}
          disabled={disabled}
          onChange={(n) => set({ amount: n })}
        />
      )}
      <OneOf
        label={t("pz-flow:date.unit")}
        value={unit}
        options={UNITS.map((each) => ({ id: each, name: t(`pz-flow:unit.${each}`, { n: Number(amount) || 2 }) }))}
        disabled={disabled}
        onChange={(next) => set({ unit: next })}
      />
    </div>
  );
  return (
    <InsertSlot step={step} suits={SUITS.duration} onInsert={(raw) => set({ amount: raw })}>
      {(button) => (
        <Frame
          id={id}
          label={label}
          help={field.help}
          required={field.required}
          problem={problem?.message}
          aside={!disabled && button}
        >
          {row}
        </Frame>
      )}
    </InsertSlot>
  );
});

type Repeat = {
  every: "minutes" | "hour" | "day" | "week" | "month";
  step: number;
  time: string;
  weekdays: number[];
  day: number;
  workdays_only: boolean;
};
const EVERY: Record<Repeat["every"], { unit: string; min: number; max: number; first: number }> = {
  minutes: { unit: "minutes", min: 5, max: 1440, first: 15 },
  hour: { unit: "hours", min: 1, max: 24, first: 1 },
  day: { unit: "days", min: 1, max: 30, first: 1 },
  week: { unit: "weeks", min: 1, max: 12, first: 1 },
  month: { unit: "months", min: 1, max: 12, first: 1 },
};
const LAST = 31;

/** How often a schedule starts, as one would say it. */
export const RepeatField = observer(function RepeatField(props: ControlProps) {
  const { field, value, onChange, id, label, problem, disabled } = props;
  const { t, currentLocale } = useTranslation();
  const { data: profile } = useUserProfile();
  const now = { ...(field.default as Repeat), ...(value as Repeat) };
  const set = (change: Partial<Repeat>) => onChange({ ...now, ...change });
  const { min, max } = EVERY[now.every];
  const hasDay = now.every === "day" || now.every === "week" || now.every === "month";
  // Monday is 0 here and 1 in the calendar of a person.
  const start = ((profile?.start_of_the_week ?? 1) + 6) % 7;
  const days = Array.from({ length: 7 }, (_, i) => (start + i) % 7);
  const dayName = (day: number, weekday: "narrow" | "long" | "short") =>
    new Intl.DateTimeFormat(currentLocale, { weekday }).format(new Date(2024, 0, 1 + day));
  return (
    <Frame id={id} label={label} help={field.help} required={field.required} problem={problem?.message}>
      <div className="flex flex-col gap-3">
        <div className="grid grid-cols-[auto_5rem_1fr] items-center gap-2">
          <span className="text-body-sm-regular text-secondary">{t("pz-flow:repeat.every")}</span>
          <NumberInput
            label={t("pz-flow:repeat.how_often")}
            value={now.step}
            min={min}
            max={max}
            disabled={disabled}
            onChange={(step) => set({ step })}
          />
          <OneOf
            label={t("pz-flow:date.unit")}
            value={now.every}
            options={(Object.keys(EVERY) as Repeat["every"][]).map((every) => ({
              id: every,
              name: t(`pz-flow:unit.${EVERY[every].unit}`, { n: every === now.every ? now.step : EVERY[every].first }),
            }))}
            disabled={disabled}
            onChange={(every) => set({ every: every as Repeat["every"], step: EVERY[every as Repeat["every"]].first })}
          />
        </div>
        {now.every === "week" && (
          <div role="group" aria-label={t("pz-flow:repeat.weekdays")} className="grid grid-cols-7 gap-1">
            {days.map((day) => {
              const isOn = now.weekdays.includes(day);
              return (
                <button
                  key={day}
                  type="button"
                  aria-pressed={isOn}
                  aria-label={dayName(day, "long")}
                  title={dayName(day, "long")}
                  disabled={disabled}
                  onClick={() =>
                    set({ weekdays: isOn ? now.weekdays.filter((each) => each !== day) : [...now.weekdays, day] })
                  }
                  className={cn(
                    "h-8 rounded-md border text-body-xs-medium focus-visible:outline-2 focus-visible:outline-accent-strong max-md:h-11",
                    isOn
                      ? "border-accent-strong bg-accent-subtle text-accent-primary"
                      : "border-subtle text-secondary hover:bg-layer-transparent-hover"
                  )}
                >
                  {dayName(day, currentLocale === "ar" ? "narrow" : "short").slice(0, 3)}
                </button>
              );
            })}
          </div>
        )}
        {now.every === "month" && (
          <OneOf
            label={t("pz-flow:repeat.month_day")}
            value={String(now.day)}
            options={Array.from({ length: LAST }, (_, i) => ({
              id: String(i + 1),
              name: i + 1 === LAST ? t("pz-flow:repeat.last_day") : t("pz-flow:repeat.on_day", { n: i + 1 }),
            }))}
            disabled={disabled}
            onChange={(day) => set({ day: Number(day) })}
          />
        )}
        {hasDay && (
          <TimeInput
            label={t("pz-flow:repeat.time")}
            value={now.time}
            disabled={disabled}
            onChange={(time) => set({ time })}
          />
        )}
        {(now.every === "day" || now.every === "month" || now.every === "week") && (
          <span className="flex items-center justify-between gap-2 text-body-xs-regular text-secondary">
            {t("pz-flow:repeat.only_workdays")}
            <Switch
              size="sm"
              aria-label={t("pz-flow:repeat.only_workdays")}
              checked={now.workdays_only}
              disabled={disabled}
              onCheckedChange={(workdays_only) => set({ workdays_only })}
            />
          </span>
        )}
      </div>
    </Frame>
  );
});
