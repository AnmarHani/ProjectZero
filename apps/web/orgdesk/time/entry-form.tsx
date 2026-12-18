// SPDX-License-Identifier: AGPL-3.0-only

import { useId, useState } from "react";
import type { FormEvent } from "react";
import { Button } from "@makeplane/propel/components/button";
import { InputField } from "@makeplane/propel/components/input-field";
import { useTranslation } from "@plane/i18n";
import type { TFormQuestion } from "@/orgdesk/components/forms/types";
import { DateInput } from "@/orgdesk/fields/inputs/date-time";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import type { TTimeInput } from "@/orgdesk/services/time.service";
import { MOST_MINUTES, MOST_NOTE, minutesFrom, parts } from "./duration";

type TField = "entry_date" | "minutes" | "note";
type TProblems = Partial<Record<TField, string>>;

type Props = {
  initial: TTimeInput;
  saveLabel: string;
  /** What the button that closes the form says; "Discard" unless given. */
  closeLabel?: string;
  /** Throws the server's error, which the form shows. */
  onSave: (input: TTimeInput) => Promise<void>;
  onClose: () => void;
};

const dayQuestion = (id: string, label: string): TFormQuestion => ({
  field_id: id,
  type: "date",
  label: { en: label, ar: label },
  help: { en: "", ar: "" },
  required: true,
  options: [],
});

/** The day, the time and the note of an entry, for time added by hand and for a change (FR-25.1, FR-25.4). */
export function TimeEntryForm({ initial, saveLabel, closeLabel, onSave, onClose }: Props) {
  const { t, currentLocale } = useTranslation();
  const formId = useId();
  const start = parts(initial.minutes);
  const [day, setDay] = useState(initial.entry_date);
  const [hours, setHours] = useState(initial.minutes ? String(start.hours) : "");
  const [minutes, setMinutes] = useState(initial.minutes ? String(start.minutes) : "");
  const [note, setNote] = useState(initial.note);
  const [problems, setProblems] = useState<TProblems>({});
  const [failure, setFailure] = useState("");
  const [saving, setSaving] = useState(false);

  const check = (): TProblems => {
    const total = minutesFrom(hours, minutes);
    const found: TProblems = {};
    if (!day) found.entry_date = t("od-time:error.no_day");
    if (total === null) found.minutes = t("od-time:error.invalid");
    else if (total < 1 || total > MOST_MINUTES) found.minutes = t("od-time:error.out_of_range");
    if (note.trim().length > MOST_NOTE) found.note = t("od-time:error.too_long");
    return found;
  };

  const save = async (event: FormEvent) => {
    event.preventDefault();
    const found = check();
    setProblems(found);
    setFailure("");
    const total = minutesFrom(hours, minutes);
    if (Object.keys(found).length || total === null) return;
    setSaving(true);
    try {
      await onSave({ entry_date: day, minutes: total, note: note.trim() });
    } catch (error) {
      const { code, message, details } = error as TOdError;
      const fields = (code === "invalid_time" ? details.fields : null) as Record<string, string[]> | null;
      const known = Object.entries(fields ?? {}).filter(([key]) => ["entry_date", "minutes", "note"].includes(key));
      if (known.length)
        setProblems(Object.fromEntries(known.map(([key, [first]]) => [key, t(`od-time:error.${first}`)])));
      else setFailure(message || t("od-common:try_again"));
    } finally {
      setSaving(false);
    }
  };

  return (
    <form noValidate onSubmit={(event) => void save(event)} className="flex flex-col gap-3 py-1">
      <DateInput
        compact={false}
        language={currentLocale}
        disabled={saving}
        id={`${formId}-day`}
        label={t("od-time:form.day")}
        field={dayQuestion(`${formId}-day`, t("od-time:form.day"))}
        value={day}
        onChange={(value) => setDay(typeof value === "string" ? value : "")}
        error={problems.entry_date}
      />
      <fieldset className="flex min-w-0 flex-col gap-1.5" disabled={saving}>
        <legend className="mb-1.5 text-body-xs-medium text-primary">{t("od-time:form.time")}</legend>
        <div className="flex gap-2">
          <InputField
            size="lg"
            orientation="vertical"
            label={t("od-time:form.hours")}
            inputMode="numeric"
            autoComplete="off"
            dir="ltr"
            maxLength={2}
            value={hours}
            onChange={(event) => setHours(event.target.value)}
          />
          <InputField
            size="lg"
            orientation="vertical"
            label={t("od-time:form.minutes")}
            inputMode="numeric"
            autoComplete="off"
            dir="ltr"
            maxLength={4}
            value={minutes}
            onChange={(event) => setMinutes(event.target.value)}
          />
        </div>
        {problems.minutes && (
          <p role="alert" className="text-body-xs-regular text-danger-primary">
            {problems.minutes}
          </p>
        )}
      </fieldset>
      <InputField
        size="lg"
        orientation="vertical"
        label={t("od-time:form.note")}
        maxLength={MOST_NOTE}
        dir={note ? "auto" : undefined}
        disabled={saving}
        value={note}
        error={problems.note}
        onChange={(event) => setNote(event.target.value)}
      />
      {failure && (
        <p role="alert" className="text-body-xs-regular text-danger-primary">
          {failure}
        </p>
      )}
      <div className="flex flex-wrap justify-end gap-2">
        <Button
          variant="secondary"
          size="sm"
          stretch="auto"
          label={closeLabel ?? t("common.discard")}
          disabled={saving}
          onClick={onClose}
        />
        <Button variant="primary" size="sm" stretch="auto" type="submit" label={saveLabel} loading={saving} />
      </div>
    </form>
  );
}
