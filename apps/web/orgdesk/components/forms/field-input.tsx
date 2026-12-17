// SPDX-License-Identifier: AGPL-3.0-only

import { useId } from "react";
import { observer } from "mobx-react";
import { CheckboxField } from "@makeplane/propel/components/checkbox-field";
import { InputField } from "@makeplane/propel/components/input-field";
import { SelectField } from "@makeplane/propel/components/select-field";
import { TextAreaField } from "@makeplane/propel/components/text-area-field";
import { CalendarOutline } from "@makeplane/propel/icons";
import { DateSelect } from "@plane/blocks/property-select";
import { useTranslation } from "@plane/i18n";
import { getDate, renderFormattedPayloadDate } from "@plane/utils";
import { useUserProfile } from "@/hooks/store/user";
import { label as inLanguage } from "@/orgdesk/i18n/label";
import type { TAnswers, TFormQuestion } from "./types";

type Props = {
  question: TFormQuestion;
  value: TAnswers[string] | undefined;
  /** A code of `od-forms:error`. */
  error?: string;
  onChange: (value: TAnswers[string]) => void;
  disabled?: boolean;
  language: string;
};

/** Where to move the focus for a question. */
export const inputId = (fieldId: string) => `od-field-${fieldId}`;

/** One question with Plane's own input for its type, its help text and what is wrong with the answer. */
export const FieldInput = observer(function FieldInput({
  question,
  value,
  error: code,
  onChange,
  disabled,
  language,
}: Props) {
  const { t } = useTranslation();
  const { data: profile } = useUserProfile();
  const labelId = useId();
  const { type, required } = question;

  const id = inputId(question.field_id);
  const label = inLanguage(question.label, language);
  const description = inLanguage(question.help, language) || undefined;
  const error = code ? t(`od-forms:error.${code}`) : undefined;
  const text = typeof value === "string" ? value : "";
  const common = { label, description, error, disabled };
  // An empty field keeps the direction of the page, so that its cursor stands where the text will begin.
  const typed = { ...common, id, required, value: text, dir: text ? "auto" : undefined };

  switch (type) {
    case "text":
      return (
        <InputField
          {...typed}
          size="lg"
          orientation="vertical"
          type="text"
          maxLength={255}
          onChange={(event) => onChange(event.target.value)}
        />
      );
    case "long_text":
      return (
        <TextAreaField
          {...typed}
          size="lg"
          rows={4}
          autoResize
          maxRows={14}
          maxLength={10_000}
          onChange={(event) => onChange(event.target.value)}
        />
      );
    case "number":
      return (
        <InputField
          {...typed}
          size="lg"
          orientation="vertical"
          type="text"
          inputMode="decimal"
          onChange={(event) => onChange(event.target.value)}
        />
      );
    case "dropdown":
      return (
        <SelectField
          {...common}
          id={id}
          size="lg"
          required={required}
          placeholder={t("od-forms:choose")}
          value={text || null}
          onValueChange={onChange}
          options={[
            // The only way back to "no answer".
            ...(required || !text ? [] : [{ value: "", label: t("od-forms:no_answer") }]),
            ...question.options.map((option) => ({ value: option.id, label: inLanguage(option.label, language) })),
          ]}
        />
      );
    case "checkbox":
      return (
        // The box brings 8 px of its own, which the other fields and its error do not have.
        <div className="[&_[data-slot=field-item]]:-ms-2">
          <CheckboxField
            {...common}
            id={id}
            size="lg"
            label={required ? `${label} *` : label}
            aria-required={required}
            checked={value === true}
            onCheckedChange={(checked) => onChange(checked)}
          />
        </div>
      );
    case "date":
      return (
        <div
          role="group"
          id={id}
          tabIndex={-1}
          aria-labelledby={labelId}
          aria-describedby={`${labelId}-text`}
          className="flex flex-col gap-1.5 outline-none"
        >
          <span id={labelId} className="text-body-xs-medium text-primary">
            {label}
            {required && <span className="text-danger-primary"> *</span>}
          </span>
          {description && <span className="text-caption-md-regular text-tertiary">{description}</span>}
          <DateSelect
            value={getDate(text) ?? null}
            onChange={(date) => onChange(renderFormattedPayloadDate(date) ?? null)}
            placeholder={t("od-forms:choose_date")}
            icon={<CalendarOutline />}
            weekStartsOn={profile?.start_of_the_week}
            variant="select-lg"
            className="w-full"
            disabled={disabled}
            clearable={!required}
            clearLabel={t("common.clear")}
          />
          {error && (
            <span id={`${labelId}-text`} className="text-caption-md-regular text-danger-primary">
              {error}
            </span>
          )}
        </div>
      );
  }
});
