// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useId, useState } from "react";
import type { FormEvent } from "react";
import { isEqual, sortBy } from "lodash-es";
import useSWR from "swr";
import { Banner } from "@makeplane/propel/components/banner";
import { Button } from "@makeplane/propel/components/button";
import { CheckboxGroupField, CheckboxGroupFieldOption } from "@makeplane/propel/components/checkbox-group-field";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { InputField } from "@makeplane/propel/components/input-field";
import { RadioGroupField, RadioGroupFieldOption } from "@makeplane/propel/components/radio-group-field";
import { SelectField } from "@makeplane/propel/components/select-field";
import { AddOutline, CalendarOutline, DeleteOutline } from "@makeplane/propel/icons";
import { DateSelect } from "@plane/blocks/property-select";
import type { WeekStart } from "@plane/blocks/property-select";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { getDate, renderFormattedPayloadDate } from "@plane/utils";
import { SettingsHeading } from "@/components/settings/heading";
import { dayName } from "@/projectzero/components/personal-tasks/schedule";
import { label } from "@/projectzero/i18n/label";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { workingDaysService } from "@/projectzero/services/working-days.service";
import type { TDepartmentWorkingDays, THoliday, TWorkingDays } from "@/projectzero/services/working-days.service";
import { useAccess } from "@/projectzero/store/use-access";

type TSaved = TWorkingDays | TDepartmentWorkingDays;
/** A holiday while it is typed: it has no day until one is chosen. */
type TRow = { on: string | null; name: THoliday["name"] };
/** What is wrong, by the place it is shown. A holiday's problem is under its row. */
type TProblems = { days?: string; rows: Record<number, string>; other?: string };

const NO_PROBLEMS: TProblems = { rows: {} };
const EMPTY_ROW: TRow = { on: null, name: { en: "", ar: "" } };

const isBlankRow = ({ on, name }: TRow) => !on && !(name.en + name.ar).trim();
const toForm = ({ week_starts, working_days, holidays, ...rest }: TSaved) => ({
  own: "own" in rest && rest.own,
  week_starts,
  working_days: sortBy(working_days),
  rows: holidays.map(({ on, name }): TRow => ({ on, name: { ...name } })),
});

/** The days of a week from its first day, as the server counts them: 0 is Monday. */
const weekFrom = (first: number) => Array.from({ length: 7 }, (_, n) => (first + n) % 7);
/** The calendar of a date picker counts from Sunday. */
const calendarStart = (first: number) => ((first + 1) % 7) as WeekStart;

const ONCE = { revalidateOnFocus: false, revalidateOnReconnect: false };

/** The days the organization works and its holidays, saved together. Everybody sees them; org admins change them.
 * With `department`, the days of that department for whoever manages it: the organization's, or its own. */
export function WorkingDaysSection({ department }: { department?: string }) {
  const { t, currentLocale } = useTranslation();
  const { me } = useAccess();
  const id = useId();
  const { data: saved, mutate } = useSWR<TSaved>(
    department ? ["pz-department-working-days", department] : "pz-working-days",
    () => (department ? workingDaysService.department(department) : workingDaysService.load()),
    ONCE
  );
  // What a department goes back to.
  const { data: organization } = useSWR(department ? "pz-working-days" : null, workingDaysService.load, ONCE);

  const [form, setForm] = useState<ReturnType<typeof toForm> | null>(null);
  const [problems, setProblems] = useState<TProblems>(NO_PROBLEMS);
  const [isSaving, setIsSaving] = useState(false);
  useEffect(() => {
    if (saved) setForm(toForm(saved));
  }, [saved]);

  if (!saved || !form) return null;
  const disabled = !department && !me?.general_editable;
  // A department on the organization's days shows them without changing them.
  const locked = disabled || (!!department && !form.own);
  const unconfirmed = "confirmed" in saved && !saved.confirmed;
  const isChanged = !isEqual(form, toForm(saved));

  const change = (values: Partial<typeof form>) => {
    setForm({ ...form, ...values });
    setProblems(NO_PROBLEMS);
  };
  const changeRow = (index: number, values: Partial<TRow>) =>
    change({ rows: form.rows.map((row, at) => (at === index ? { ...row, ...values } : row)) });

  const choose = (own: boolean) => change({ ...toForm(own || !organization ? saved : organization), own });

  const discard = () => {
    setForm(toForm(saved));
    setProblems(NO_PROBLEMS);
  };

  const save = async (event: FormEvent) => {
    event.preventDefault();
    // A row nobody has filled in is left out. The server reports a holiday by its place in what it was sent.
    const kept = form.rows.map((row, index) => ({ row, index })).filter(({ row }) => !isBlankRow(row));
    const rows: Record<number, string> = {};
    for (const { row, index } of kept) {
      if (!row.on) rows[index] = t("pz-working-days:holidays.day_needed");
      else if (!(row.name.en + row.name.ar).trim()) rows[index] = t("pz-working-days:holidays.name_needed");
    }
    if (Object.keys(rows).length) return setProblems({ rows });

    const days = {
      working_days: form.working_days,
      holidays: kept.map(({ row }) => ({ on: row.on!, name: row.name })),
    };
    setIsSaving(true);
    try {
      const next: TSaved = department
        ? await workingDaysService.changeDepartment(department, { own: form.own, ...days })
        : await workingDaysService.change({ week_starts: form.week_starts, ...days });
      await mutate(next, { revalidate: false });
      setForm(toForm(next));
      setToast({ type: "success", title: t("pz-working-days:saved") });
    } catch (refusal) {
      const { code, message, details } = (refusal ?? {}) as Partial<TPzError>;
      const position = typeof details?.position === "number" ? kept[details.position]?.index : undefined;
      if (position !== undefined) setProblems({ rows: { [position]: message || t("pz-settings:try_again") } });
      else if (code === "no_working_days") setProblems({ rows: {}, days: message });
      else if (code === "too_many_holidays") setProblems({ rows: {}, other: message });
      else
        setToast({ type: "error", title: t("pz-settings:not_saved"), message: message || t("pz-settings:try_again") });
    } finally {
      setIsSaving(false);
    }
  };

  const days = weekFrom(form.week_starts);
  const dayOptions = weekFrom(0).map((day) => ({ value: day, label: dayName(day, currentLocale, "long") }));

  return (
    <form className="flex flex-col gap-6" onSubmit={(event) => void save(event)} noValidate aria-labelledby={id}>
      <SettingsHeading
        variant="h6"
        title={<span id={id}>{t("pz-working-days:title")}</span>}
        description={t(department ? "pz-working-days:department.about" : "pz-working-days:about")}
        control={
          !disabled && (
            <div className="flex gap-2">
              <Button
                variant="secondary"
                size="md"
                stretch="auto"
                label={t("common.discard")}
                onClick={discard}
                disabled={!isChanged || isSaving}
              />
              <Button
                type="submit"
                variant="primary"
                size="md"
                stretch="auto"
                label={t("save")}
                disabled={!isChanged && !unconfirmed}
                loading={isSaving}
              />
            </div>
          )
        }
      />
      {unconfirmed && !disabled && (
        <Banner placement="inline" size="sm" variant="warning" title={t("pz-working-days:not_confirmed")} />
      )}

      {department && (
        <RadioGroupField
          name="own"
          size="lg"
          density="compact"
          label={t("pz-working-days:department.which")}
          value={form.own ? "own" : "organization"}
          onValueChange={(value) => choose(value === "own")}
        >
          <RadioGroupFieldOption value="organization" label={t("pz-working-days:department.organization")} />
          <RadioGroupFieldOption value="own" label={t("pz-working-days:department.own")} />
        </RadioGroupField>
      )}

      <div className="flex flex-col gap-6 @min-[40rem]:flex-row @min-[40rem]:items-start">
        <CheckboxGroupField
          name="working_days"
          size="lg"
          density="compact"
          label={t(department ? "pz-working-days:department.days" : "pz-working-days:days")}
          value={form.working_days.map(String)}
          onValueChange={(chosen) => change({ working_days: sortBy(chosen.map(Number)) })}
          error={problems.days}
          disabled={locked}
        >
          {days.map((day) => (
            <CheckboxGroupFieldOption key={day} value={String(day)} label={dayName(day, currentLocale, "long")} />
          ))}
        </CheckboxGroupField>
        {!department && (
          <SelectField<number>
            label={t("pz-working-days:week_starts")}
            size="md"
            width="fit"
            options={dayOptions}
            value={form.week_starts}
            onValueChange={(day) => day !== null && change({ week_starts: day })}
            disabled={disabled}
          />
        )}
      </div>

      <section className="flex flex-col gap-4" aria-labelledby={`${id}-holidays`}>
        <SettingsHeading
          variant="h6"
          title={<span id={`${id}-holidays`}>{t("pz-working-days:holidays.title")}</span>}
          description={t(department ? "pz-working-days:department.holidays_about" : "pz-working-days:holidays.about")}
          control={
            !locked && (
              <Button
                variant="secondary"
                size="sm"
                stretch="auto"
                icon={<AddOutline />}
                label={t("pz-working-days:holidays.add")}
                onClick={() => change({ rows: [...form.rows, EMPTY_ROW] })}
              />
            )
          }
        />
        {form.rows.length === 0 ? (
          <p className="text-body-sm-regular text-tertiary">{t("pz-working-days:holidays.none")}</p>
        ) : (
          <ul className="flex flex-col gap-4">
            {form.rows.map((row, index) => {
              const problem = problems.rows[index];
              const name = label(row.name, currentLocale) || row.on || String(index + 1);
              return (
                // The rows have no identity of their own until they are saved, and the day can change.
                // oxlint-disable-next-line react/no-array-index-key
                <li key={index} className="flex flex-col gap-1">
                  <div className="flex items-start gap-2">
                    <div className="grid min-w-0 flex-1 gap-2 @min-[40rem]:grid-cols-3">
                      <div className="flex flex-col gap-1">
                        <span className="text-body-sm-medium text-secondary">{t("pz-working-days:holidays.day")}</span>
                        <DateSelect
                          value={getDate(row.on) ?? null}
                          onChange={(date) => changeRow(index, { on: renderFormattedPayloadDate(date) ?? null })}
                          placeholder={t("pz-working-days:holidays.choose_day")}
                          icon={<CalendarOutline />}
                          weekStartsOn={calendarStart(form.week_starts)}
                          variant="select-lg"
                          className="min-h-8 w-full"
                          disabled={locked}
                        />
                      </div>
                      <InputField
                        size="md"
                        orientation="vertical"
                        dir="ltr"
                        maxLength={100}
                        label={t("pz-working-days:holidays.name_en")}
                        value={row.name.en}
                        onChange={(event) => changeRow(index, { name: { ...row.name, en: event.target.value } })}
                        disabled={locked}
                      />
                      <InputField
                        size="md"
                        orientation="vertical"
                        dir="rtl"
                        lang="ar"
                        maxLength={100}
                        label={t("pz-working-days:holidays.name_ar")}
                        value={row.name.ar}
                        onChange={(event) => changeRow(index, { name: { ...row.name, ar: event.target.value } })}
                        disabled={locked}
                      />
                    </div>
                    {!locked && (
                      <div className="pt-6">
                        <IconButton
                          variant="ghost"
                          size="md"
                          icon={<Icon icon={DeleteOutline} />}
                          aria-label={t("pz-working-days:holidays.remove", { name })}
                          onClick={() => change({ rows: form.rows.filter((_, at) => at !== index) })}
                        />
                      </div>
                    )}
                  </div>
                  {problem && (
                    <p role="alert" className="text-body-xs-regular text-danger-primary">
                      {problem}
                    </p>
                  )}
                </li>
              );
            })}
          </ul>
        )}
        {problems.other && (
          <p role="alert" className="text-body-xs-regular text-danger-primary">
            {problems.other}
          </p>
        )}
      </section>
    </form>
  );
}
