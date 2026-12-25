// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useId } from "react";
import { RadioGroupField, RadioGroupFieldOption } from "@makeplane/propel/components/radio-group-field";
import { useTranslation } from "@plane/i18n";
import { FieldInput } from "@/projectzero/components/forms/field-input";
import type { TFormQuestion } from "@/projectzero/components/forms/types";
import type { TInputProps } from "@/projectzero/fields/inputs/frame";
import { useFields } from "@/projectzero/fields/use-fields";
import type { TVariable } from "@/projectzero/services/template.service";
import { label } from "@/projectzero/i18n/label";

type Props = {
  question: TFormQuestion;
  variable?: TVariable;
  value: unknown;
  projectId?: string;
  onChange: (value: unknown) => void;
  disabled?: boolean;
};

/** An unanswered question is different from an explicit No, including for required yes/no questions. */
export function VariableInput({ variable, question, value, onChange, projectId, disabled }: Props) {
  const { t, currentLocale } = useTranslation();
  const name = useId();
  const source = variable?.options_from;
  const id = typeof source === "object" ? source.field : null;
  const { byId, error, isLoading } = useFields(projectId && id ? { project: projectId } : null);
  if (id) {
    const field = byId[id];
    const available = !error && field?.type === "dropdown";
    return (
      <>
        <FieldInput
          question={{
            ...question,
            type: "dropdown",
            options: available ? field.options.filter((option) => !option.archived) : [],
          }}
          value={available && typeof value === "string" ? value : null}
          onChange={onChange}
          projectId={projectId}
          disabled={disabled || !available}
        />
        {!available && !isLoading && (
          <p className="text-body-xs-regular text-secondary">
            {t(projectId ? "pz-templates:fields.missing" : "pz-templates:fields.choose")}
          </p>
        )}
      </>
    );
  }
  if (question.type !== "checkbox")
    return (
      <FieldInput
        question={question}
        value={value as TInputProps["value"]}
        onChange={onChange}
        projectId={projectId}
        disabled={disabled}
      />
    );
  const title = label(question.label, currentLocale);
  return (
    <RadioGroupField<string>
      name={name}
      size="lg"
      density="compact"
      orientation="horizontal"
      label={question.required ? title + " *" : title}
      description={label(question.help, currentLocale) || undefined}
      value={typeof value === "boolean" ? String(value) : ""}
      disabled={disabled}
      onValueChange={(answer) => onChange(answer === "" ? null : answer === "true")}
    >
      <RadioGroupFieldOption value="true" label={t("common.yes")} />
      <RadioGroupFieldOption value="false" label={t("common.no")} />
      {!question.required && <RadioGroupFieldOption value="" label={t("pz-forms:no_answer")} />}
    </RadioGroupField>
  );
}
