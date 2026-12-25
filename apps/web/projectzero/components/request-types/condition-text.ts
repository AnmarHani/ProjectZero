// SPDX-License-Identifier: AGPL-3.0-only

import { parseCondition } from "@/projectzero/components/condition-builder/operators";
import { childrenOf, groupKeyOf, notChildOf } from "@/projectzero/components/condition-builder/tree";
import type { TConditionProperty, TConditionTree } from "@/projectzero/components/condition-builder/types";
import { displayValue } from "@/projectzero/fields/format";
import type { TFieldValue } from "@/projectzero/fields/types";
import { isolated } from "@/projectzero/i18n/label";

type TSpeaker = { t: (key: string, values?: Record<string, unknown>) => string; locale: string };

/** Conditions as a sentence: "Estimated price is above $1,500.00 and Kind is Laptop or Phone". */
export function conditionText(tree: TConditionTree, properties: TConditionProperty[], { t, locale }: TSpeaker): string {
  const joined = (type: "conjunction" | "disjunction", texts: string[]) =>
    new Intl.ListFormat(locale, { type }).format(texts);

  const shown = ({ kind, currency, options }: TConditionProperty, value: unknown): string => {
    if (Array.isArray(value)) {
      const names = new Map(options?.map(({ id, label }) => [id, label]));
      return joined(
        "disjunction",
        value.map((id) => isolated(names.get(id) ?? t("pz-conditions:unknown_value")))
      );
    }
    if (kind === "text" || kind === "long_text") return `“${isolated(String(value))}”`;
    const type = kind === "money" ? "money" : kind === "number" ? "number" : "date";
    return isolated(displayValue({ type, config: { currency }, options: [] }, value as TFieldValue, locale, "UTC"));
  };

  const leaf = (node: TConditionTree, isMet: boolean): string => {
    const parsed = parseCondition(node);
    const property = properties.find(({ key }) => key === parsed?.propertyKey);
    if (!parsed || !property) return t("pz-conditions:gone_question");
    const { operatorId: operator, value } = parsed;
    const say = (key: string, isTrue: boolean, values = {}) =>
      t(`pz-conditions:${isTrue ? "met" : "not_met"}.${key}`, { name: isolated(property.label), ...values });

    if (operator === "is_empty" || operator === "is_not_empty")
      return say(property.key.startsWith("@") ? "set" : "answered", (operator === "is_not_empty") === isMet);
    if (typeof value === "boolean") return say("ticked", value === isMet);
    if (value === null) return say(operator, isMet);
    if (operator === "between") {
      const [from, to] = (value as string[]).map((each) => shown(property, each));
      return say(operator, isMet, { from, to });
    }
    if (typeof value === "object" && "unit" in value)
      return say(operator, isMet, { span: t(`pz-conditions:span.${value.unit}`, { count: value.count }) });
    const key = operator === "is_any_of" ? (property.kind === "options" ? "includes" : "is") : operator;
    return say(key, isMet, { value: shown(property, value) });
  };

  const say = (node: TConditionTree, isMet: boolean): string => {
    const inner = notChildOf(node);
    if (inner) return say(inner, !isMet);
    const group = groupKeyOf(node);
    if (!group) return leaf(node, isMet);
    const texts = childrenOf(node).map((child) =>
      childrenOf(child).length > 1 ? `(${say(child, isMet)})` : say(child, isMet)
    );
    // "Not all of them" is "one of them is not".
    return joined((group === "and") === isMet ? "conjunction" : "disjunction", texts);
  };

  return say(tree, true);
}
