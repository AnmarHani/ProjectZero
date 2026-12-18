// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useId, useMemo, useState } from "react";
import useSWR from "swr";
import { Input } from "@makeplane/propel/components/input";
import { useTranslation } from "@plane/i18n";
import { renderFormattedDate, renderFormattedPayloadDate } from "@plane/utils";
import useDebounce from "@/hooks/use-debounce";
import { templateService } from "@/orgdesk/services/template.service";
import type { TPayload, TRuleAsk } from "@/orgdesk/services/template.service";
import { itemsOf } from "../draft";

type Props = {
  label: string;
  value: string;
  onChange: (value: string) => void;
  /** What the rule may name. Without it, as in a schedule, only TODAY and START. */
  doc?: TPayload;
  disabled?: boolean;
  /** The start the date is worked out for: today when not given. */
  start?: string;
  placeholder?: string;
  /** In place of "if it is used today", what the worked-out date is. */
  resultText?: (date: string) => string;
  /** Said when the rule is empty. */
  emptyText?: string;
  error?: string;
};

const NO_NAMES: Pick<TRuleAsk, "variables" | "items" | "cycles"> = { variables: [], items: [], cycles: [] };

/** What a rule may name: the variables, the work items by number and the cycles (design 11.14, "A date"). */
export function namesOf(doc: TPayload): Pick<TRuleAsk, "variables" | "items" | "cycles"> {
  return {
    variables: doc.variables.map(({ key, type, name }) => ({
      key,
      type,
      name: { en: name.en ?? "", ar: name.ar ?? "" },
    })),
    items: itemsOf(doc).map(({ n }) => n),
    cycles: ((doc.cycles ?? []) as { n?: number; name?: string }[])
      .filter((cycle): cycle is { n: number; name?: string } => typeof cycle.n === "number")
      .map(({ n, name }) => ({ n, name: name ?? "" })),
  };
}

/**
 * A date as a rule typed by hand, with what it says in words and the date it gives when the template is used today.
 * Checked 300 ms after typing stops, as in the formula editor (8.17).
 */
export function RuleInput(props: Props) {
  const { label, value, onChange, doc, disabled, start, placeholder, resultText, emptyText, error } = props;
  const { t } = useTranslation();
  const id = useId();
  const [text, setText] = useState(value);
  // A rule changed elsewhere, as by taking back a version, is shown as it is now.
  useEffect(() => setText(value), [value]);
  const names = useMemo(() => JSON.stringify(doc ? namesOf(doc) : NO_NAMES), [doc]);
  const asked = useDebounce(text.trim(), 300);
  const sampleStart = start || renderFormattedPayloadDate(new Date()) || undefined;
  const { data } = useSWR(asked ? ["od-template-rule", asked, names, sampleStart ?? ""] : null, () =>
    templateService.checkRule({
      rule: asked,
      ...(JSON.parse(names) as ReturnType<typeof namesOf>),
      sample: { start: sampleStart },
    })
  );
  const isCurrent = asked === text.trim();

  const said = () => {
    if (error) return <span className="text-danger-primary">{error}</span>;
    if (!text.trim()) return <span className="text-tertiary">{emptyText ?? t("od-templates:editor.no_date")}</span>;
    if (!data || !isCurrent) return null;
    if (!data.ok)
      return (
        <span className="text-danger-primary">{data.errors[0]?.message ?? t("od-templates:editor.rule_wrong")}</span>
      );
    return (
      <span className="text-secondary">
        {data.sentence}
        {data.result &&
          ` · ${resultText ? resultText(renderFormattedDate(data.result) ?? "") : t("od-templates:editor.used_today", { date: renderFormattedDate(data.result) ?? "" })}`}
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
          placeholder ?? t("od-templates:editor.rule_placeholder", { example: "{{first_day}} - 5 working days" })
        }
        aria-describedby={`${id}-said`}
        onChange={(event) => {
          setText(event.target.value);
          onChange(event.target.value);
        }}
      />
      <p id={`${id}-said`} className="min-h-4 text-body-xs-regular" aria-live="polite">
        {said()}
      </p>
    </div>
  );
}
