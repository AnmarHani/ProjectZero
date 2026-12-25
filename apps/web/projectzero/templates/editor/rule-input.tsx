// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useId, useState } from "react";
import { Input } from "@makeplane/propel/components/input";
import { useTranslation } from "@plane/i18n";
import { renderFormattedDate } from "@plane/utils";
import type { TPayload, TRuleAsk } from "@/projectzero/services/template.service";
import { useRuleCheck } from "../dates/use-rule-check";
import type { RuleSentence } from "../dates/use-rule-check";

type Props = {
  label: string;
  wants?: TRuleAsk["wants"];
  value: string;
  onChange: (value: string) => void;
  /** What the rule may name. Without it, as in a schedule, only TODAY and START. */
  doc?: TPayload;
  disabled?: boolean;
  /** The start the date is worked out for: today when not given. */
  start?: string;
  sample?: TRuleAsk["sample"];
  onSentence?: (value: RuleSentence) => void;
  placeholder?: string;
  /** In place of "if it is used today", what the worked-out date is. */
  resultText?: (date: string) => string;
  /** Said when the rule is empty. */
  emptyText?: string;
  error?: string;
};

/**
 * A date as a rule typed by hand, with what it says in words and the date it gives when the template is used today.
 * Checked 300 ms after typing stops, as in the formula editor (8.17).
 */
export function RuleInput(props: Props) {
  const { label, value, onChange, doc, disabled, start, placeholder, resultText, emptyText, error } = props;
  const { t, currentLocale } = useTranslation();
  const id = useId();
  const [text, setText] = useState(value);
  // A rule changed elsewhere, as by taking back a version, is shown as it is now.
  useEffect(() => setText(value), [value]);
  const { data, isCurrent } = useRuleCheck(text, doc, props.sample, start, props.wants);
  const { onSentence } = props;
  const sentence = data?.ok && isCurrent ? data.sentence : null;
  useEffect(() => {
    if (onSentence && sentence) onSentence({ text, sentence, locale: currentLocale });
  }, [text, sentence, currentLocale, onSentence]);

  const offset = text.length - text.trimStart().length;
  const problem = isCurrent && data && !data.ok && data.errors[0];
  const from = problem ? offset + (problem.from ?? 0) : 0;
  const to = problem ? offset + (problem.to ?? 0) : 0;
  const said = () => {
    if (error) return <span className="text-danger-primary">{error}</span>;
    if (!text.trim()) return <span className="text-tertiary">{emptyText ?? t("pz-templates:editor.no_date")}</span>;
    if (!data || !isCurrent) return null;
    if (!data.ok)
      return (
        <span className="text-danger-primary">{data.errors[0]?.message ?? t("pz-templates:editor.rule_wrong")}</span>
      );
    return (
      <span className="text-secondary">
        {data.sentence}
        {data.result &&
          props.wants !== "any" &&
          ` · ${resultText ? resultText(renderFormattedDate(data.result) ?? "") : t("pz-templates:editor.used_today", { date: renderFormattedDate(data.result) ?? "" })}`}
      </span>
    );
  };

  return (
    <div className="flex min-w-0 flex-col gap-1">
      <label htmlFor={id} className="text-body-xs-medium text-secondary">
        {label}
      </label>
      <Input
        id={id}
        size="md"
        dir="ltr"
        value={text}
        disabled={disabled}
        placeholder={
          placeholder ?? t("pz-templates:editor.rule_placeholder", { example: "{{first_day}} - 5 working days" })
        }
        aria-invalid={Boolean(error || (isCurrent && data && !data.ok))}
        aria-describedby={`${id}-said`}
        onChange={(event) => {
          setText(event.target.value);
          onChange(event.target.value);
        }}
      />
      {to > from && (
        <bdi dir="ltr" className="text-body-xs-regular break-all text-secondary">
          {text.slice(0, from)}
          <span className="text-danger-primary underline decoration-wavy">{text.slice(from, to)}</span>
          {text.slice(to)}
        </bdi>
      )}
      <p id={`${id}-said`} className="min-h-4 text-body-xs-regular" aria-live="polite">
        {said()}
      </p>
    </div>
  );
}
