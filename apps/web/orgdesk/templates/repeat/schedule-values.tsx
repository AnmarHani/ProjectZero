// SPDX-License-Identifier: AGPL-3.0-only

import { useMemo } from "react";
import { useTranslation } from "@plane/i18n";
import { FieldInput } from "@/orgdesk/components/forms/field-input";
import type { TInputProps } from "@/orgdesk/fields/inputs/frame";
import { label as inLanguage } from "@/orgdesk/i18n/label";
import type { TVariable } from "@/orgdesk/services/template.service";
import { RuleInput } from "../editor/rule-input";
import { dateRuleOf, questionOf } from "../variables";
import type { TScheduleAnswers } from "./answers";

const VALUE_ERRORS = new Set(["required", "invalid", "invalid_rule", "rule_for_dates_only", "unknown_variable"]);

type Props = {
  variables: TVariable[];
  answers: TScheduleAnswers;
  onChange: (answers: TScheduleAnswers) => void;
  projectId?: string | null;
  /** The start of the first one, for which each rule's date is shown. */
  start?: string;
  /** What the server found wrong, by variable. */
  errors: Record<string, string>;
  disabled?: boolean;
};

/**
 * What each one is filled in with (design 11.14, "Repeating"): a fixed value for a variable, and for a date a rule
 * counted from each one's start, as "START + 2 weeks". A date left empty is worked out as the template says.
 */
export function ScheduleValues({ variables, answers, onChange, projectId, start, errors, disabled }: Props) {
  const { t, currentLocale } = useTranslation();
  const questions = useMemo(
    () => variables.map((variable) => ({ variable, question: questionOf(variable, (key) => t(key)) })),
    [variables, t]
  );
  if (questions.length === 0) return null;

  const nameOf = (variable: TVariable) => inLanguage(variable.name, currentLocale) || variable.key;
  const errorText = (key: string) => {
    const code = errors[key];
    if (!code) return undefined;
    return t(`od-templates:repeat.value_error.${VALUE_ERRORS.has(code) ? code : "invalid"}`);
  };

  return (
    <fieldset className="flex flex-col gap-4" disabled={disabled}>
      <legend className="pb-1 text-body-sm-medium text-primary">{t("od-templates:repeat.values")}</legend>
      {questions.map(({ variable, question }) => {
        const error = errorText(variable.key);
        if (variable.type === "date") {
          const own = dateRuleOf(variable);
          return (
            <RuleInput
              key={variable.key}
              label={nameOf(variable)}
              value={answers.rules[variable.key] ?? ""}
              onChange={(rule) => onChange({ ...answers, rules: { ...answers.rules, [variable.key]: rule } })}
              start={start}
              disabled={disabled}
              placeholder={t("od-templates:repeat.rule_placeholder", { example: "START + 2 weeks" })}
              emptyText={t(own ? "od-templates:repeat.rule_own" : "od-templates:repeat.rule_none")}
              resultText={(date) => t("od-templates:repeat.rule_first", { date })}
              error={error}
            />
          );
        }
        return (
          <div key={variable.key} className="flex flex-col gap-1">
            <FieldInput
              question={question}
              projectId={projectId ?? undefined}
              disabled={disabled}
              value={answers.values[variable.key] as TInputProps["value"]}
              onChange={(value: unknown) =>
                onChange({ ...answers, values: { ...answers.values, [variable.key]: value } })
              }
            />
            {error && (
              <p className="text-body-xs-regular text-danger-primary" role="alert">
                {error}
              </p>
            )}
          </div>
        );
      })}
    </fieldset>
  );
}
