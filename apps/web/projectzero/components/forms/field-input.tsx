// SPDX-License-Identifier: AGPL-3.0-only

import { useId } from "react";
import { Checkbox } from "@makeplane/propel/components/checkbox";
import { CheckboxField } from "@makeplane/propel/components/checkbox-field";
import { SelectField } from "@makeplane/propel/components/select-field";
import { TextAreaField } from "@makeplane/propel/components/text-area-field";
import { Swatch } from "@makeplane/propel/elements/swatch";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { offeredOptions } from "@/projectzero/fields/format";
import { DateInput } from "@/projectzero/fields/inputs/date-time";
import { DepartmentInput } from "@/projectzero/fields/inputs/department";
import { DropdownInput } from "@/projectzero/fields/inputs/dropdown";
import { FileInput } from "@/projectzero/fields/inputs/file";
import { FieldFrame, useFieldError } from "@/projectzero/fields/inputs/frame";
import type { TCompact, TInputProps } from "@/projectzero/fields/inputs/frame";
import { LabelsInput } from "@/projectzero/fields/inputs/labels";
import { LinkInput } from "@/projectzero/fields/inputs/link";
import { MoneyInput } from "@/projectzero/fields/inputs/money";
import { PersonInput } from "@/projectzero/fields/inputs/person";
import { ProgressInput } from "@/projectzero/fields/inputs/progress";
import { RatingInput } from "@/projectzero/fields/inputs/rating";
import { RelationInput } from "@/projectzero/fields/inputs/relation";
import { TypedInput } from "@/projectzero/fields/inputs/typed";
import { UploadInput } from "@/projectzero/fields/inputs/upload";
import { FieldValueChip } from "@/projectzero/fields/value-chip";
import { asQuestion } from "@/projectzero/fields/types";
import type { TField } from "@/projectzero/fields/types";
import { label as inLanguage } from "@/projectzero/i18n/label";
import type { TFormQuestion } from "./types";

type Props = Pick<TInputProps, "value" | "onChange" | "disabled" | "projectId" | "itemId"> & {
  /** A code of `pz-fields:error`. */
  error?: string;
  /**
   * Without the name, in the look of Plane's property rows, or with "cell" of the cells of its table. `onChange` then
   * comes once a value is complete, so that it can be saved at once.
   */
  compact?: TCompact;
  /** Of the labels. Without it, the language of the person. */
  language?: string;
} & ({ question: TFormQuestion; field?: undefined } | { field: TField; question?: undefined });

/** What a form says in other words than a field of a work item. */
const ERRORS_OF_FORMS = new Set(["required", "too_long", "too_many_values", "unknown_file", "unsupported_type"]);

/** Where to move the focus for a question. */
export const inputId = (fieldId: string) => `pz-field-${fieldId}`;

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
  const error = code && (props.question && ERRORS_OF_FORMS.has(code) ? t(`pz-forms:error.${code}`) : fieldError(code));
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
    case "formula":
      return (
        <FieldFrame compact={compact} id={id} label={label} description={description}>
          <div className={cn("flex min-h-8 items-center text-body-xs-regular text-primary", compact && "px-2")}>
            {props.field && value != null ? <FieldValueChip field={props.field} value={value} /> : "–"}
          </div>
        </FieldFrame>
      );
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
          placeholder={t("pz-forms:choose")}
          value={text || null}
          onValueChange={onChange}
          options={[
            // The only way back to "no answer".
            ...(required || !text ? [] : [{ value: "", label: t("pz-forms:no_answer") }]),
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
    case "people":
      return <PersonInput {...input} />;
    case "rating":
      return <RatingInput {...input} />;
    case "progress":
      return <ProgressInput {...input} />;
    case "link":
      return <LinkInput {...input} />;
    case "department":
      return <DepartmentInput {...input} />;
    case "email":
      return <TypedInput {...input} inputMode="email" maxLength={255} />;
    case "phone":
      return <TypedInput {...input} inputMode="tel" maxLength={50} />;
    case "file":
    case "files":
      return props.question ? <UploadInput {...input} /> : <FileInput {...input} />;
    case "relation":
      return <RelationInput {...input} />;
  }
}
