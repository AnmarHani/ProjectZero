// SPDX-License-Identifier: AGPL-3.0-only

import { useId } from "react";
import { Checkbox } from "@makeplane/propel/components/checkbox";
import { CheckboxField } from "@makeplane/propel/components/checkbox-field";
import { SelectField } from "@makeplane/propel/components/select-field";
import { TextAreaField } from "@makeplane/propel/components/text-area-field";
import { Swatch } from "@makeplane/propel/elements/swatch";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { offeredOptions } from "@/orgdesk/fields/format";
import { DateInput } from "@/orgdesk/fields/inputs/date-time";
import { DropdownInput } from "@/orgdesk/fields/inputs/dropdown";
import { FileInput } from "@/orgdesk/fields/inputs/file";
import { FieldFrame, useFieldError } from "@/orgdesk/fields/inputs/frame";
import type { TCompact, TInputProps } from "@/orgdesk/fields/inputs/frame";
import { LabelsInput } from "@/orgdesk/fields/inputs/labels";
import { LinkInput } from "@/orgdesk/fields/inputs/link";
import { MoneyInput } from "@/orgdesk/fields/inputs/money";
import { PersonInput } from "@/orgdesk/fields/inputs/person";
import { ProgressInput } from "@/orgdesk/fields/inputs/progress";
import { RatingInput } from "@/orgdesk/fields/inputs/rating";
import { RelationInput } from "@/orgdesk/fields/inputs/relation";
import { TypedInput } from "@/orgdesk/fields/inputs/typed";
import { asQuestion } from "@/orgdesk/fields/types";
import type { TField } from "@/orgdesk/fields/types";
import { label as inLanguage } from "@/orgdesk/i18n/label";
import type { TFormQuestion } from "./types";

type Props = Pick<TInputProps, "value" | "onChange" | "disabled" | "projectId" | "itemId"> & {
  /** A code of `od-forms:error` for a question and of `od-fields:error` for a field. */
  error?: string;
  /**
   * Without the name, in the look of Plane's property rows, or with "cell" of the cells of its table. `onChange` then
   * comes once a value is complete, so that it can be saved at once.
   */
  compact?: TCompact;
  /** Of the labels. Without it, the language of the person. */
  language?: string;
} & ({ question: TFormQuestion; field?: undefined } | { field: TField; question?: undefined });

/** Where to move the focus for a question. */
export const inputId = (fieldId: string) => `od-field-${fieldId}`;

/** One question or custom field with Plane's own input for its type, its help text and what is wrong with the answer. */
export function FieldInput({ error: code, compact = false, language: wanted, ...props }: Props) {
  const { t, currentLocale } = useTranslation();
  const language = wanted ?? currentLocale;
  const question = props.question ?? asQuestion(props.field);
  const fieldError = useFieldError(question);
  const { value, onChange, disabled, projectId, itemId } = props;
  const { type, required } = question;

  // In a table the same field is there once in every row.
  const ownId = useId();
  const id = compact ? ownId : inputId(question.field_id);
  const label = inLanguage(question.label, language);
  const description = inLanguage(question.help, language) || undefined;
  const error = code && (props.question ? t(`od-forms:error.${code}`) : fieldError(code));
  const text = typeof value === "string" ? value : "";
  const common = { label, description, error, disabled };
  // An empty field keeps the direction of the page, so that its cursor stands where the text will begin.
  const typed = { ...common, id, required, value: text, dir: text ? "auto" : undefined };
  const input: TInputProps = {
    ...common,
    field: question,
    value,
    onChange,
    compact,
    id,
    language,
    projectId,
    itemId,
  };

  switch (type) {
    case "text":
      return <TypedInput {...input} maxLength={255} />;
    case "long_text":
      if (compact) return <TypedInput {...input} maxLength={10_000} />;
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
      return <TypedInput {...input} inputMode="decimal" />;
    case "dropdown":
      if (compact) return <DropdownInput {...input} />;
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
            ...offeredOptions(question.options, value).map((option) => ({
              value: option.id,
              label: inLanguage(option.label, language),
              icon: option.color ? <Swatch fill={option.color} /> : undefined,
            })),
          ]}
        />
      );
    case "checkbox":
      if (compact)
        return (
          <FieldFrame compact={compact} id={`${id}-row`} error={error}>
            <div className={cn("flex h-8 items-center px-2", compact === "cell" && "h-full px-page-x")}>
              <Checkbox
                id={id}
                aria-label={label}
                checked={value === true}
                disabled={disabled}
                onCheckedChange={(checked) => onChange(checked)}
              />
            </div>
          </FieldFrame>
        );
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
      return <DateInput {...input} />;
    case "datetime":
      return <DateInput {...input} withTime />;
    case "money":
      return <MoneyInput {...input} />;
    case "labels":
      return <LabelsInput {...input} />;
    case "person":
      return <PersonInput {...input} />;
    case "rating":
      return <RatingInput {...input} />;
    case "progress":
      return <ProgressInput {...input} />;
    case "link":
      return <LinkInput {...input} />;
    case "file":
      return <FileInput {...input} />;
    case "relation":
      return <RelationInput {...input} />;
  }
}
