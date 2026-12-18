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
  doc: TPayload;
  disabled?: boolean;
};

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
export function RuleInput({ label, value, onChange, doc, disabled }: Props) {
  const { t } = useTranslation();
  const id = useId();
  const [text, setText] = useState(value);
  // A rule changed elsewhere, as by taking back a version, is shown as it is now.
  useEffect(() => setText(value), [value]);
  const names = useMemo(() => JSON.stringify(namesOf(doc)), [doc]);
  const asked = useDebounce(text.trim(), 300);
  const { data } = useSWR(asked ? ["od-template-rule", asked, names] : null, () =>
    templateService.checkRule({
      rule: asked,
      ...(JSON.parse(names) as ReturnType<typeof namesOf>),
      sample: { start: renderFormattedPayloadDate(new Date()) ?? undefined },
    })
  );
  const isCurrent = asked === text.trim();

  const said = () => {
    if (!text.trim()) return <span className="text-tertiary">{t("od-templates:editor.no_date")}</span>;
    if (!data || !isCurrent) return null;
    if (!data.ok)
      return (
        <span className="text-danger-primary">{data.errors[0]?.message ?? t("od-templates:editor.rule_wrong")}</span>
      );
    return (
      <span className="text-secondary">
        {data.sentence}
        {data.result && ` · ${t("od-templates:editor.used_today", { date: renderFormattedDate(data.result) ?? "" })}`}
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
        placeholder={t("od-templates:editor.rule_placeholder", { example: "{{first_day}} - 5 working days" })}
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
