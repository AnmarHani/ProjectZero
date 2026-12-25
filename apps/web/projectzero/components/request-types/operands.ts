// SPDX-License-Identifier: AGPL-3.0-only

import { useTranslation } from "@plane/i18n";
import { useMember } from "@/hooks/store/use-member";
import { parseCondition } from "@/projectzero/components/condition-builder/operators";
import { childrenOf, isEmptyTree, isGroup, notChildOf } from "@/projectzero/components/condition-builder/tree";
import type {
  TConditionKind,
  TConditionProperty,
  TConditionTree,
} from "@/projectzero/components/condition-builder/types";
import { FIELD_KIND } from "@/projectzero/components/condition-builder/use-item-properties";
import { FIELD_ICONS } from "@/projectzero/fields/icons";
import { useKnownDepartments } from "@/projectzero/fields/use-known-departments";
import { label as inLanguage } from "@/projectzero/i18n/label";
import { DEPARTMENT_OPERAND } from "./conditions";
import type { TQuestion, TQuestionType } from "./types";

type TTranslate = (key: string, values?: Record<string, unknown>) => string;

/** A person is chosen by name here, as an option is, because "me" would be whoever writes the condition. */
const KINDS: Partial<Record<TQuestionType, TConditionKind>> = { person: "option", people: "options" };
export const kindOf = (type: TQuestionType): TConditionKind => KINDS[type] ?? FIELD_KIND[type];

/** What a condition can ask about: questions, and what is known of the requester. Read it inside an observer. */
export function useOperands() {
  const { t } = useTranslation();
  const {
    getUserDetails,
    workspace: { workspaceMemberIds },
  } = useMember();
  const { data: departments = [] } = useKnownDepartments();

  const people = (workspaceMemberIds ?? []).flatMap((id) => {
    const person = getUserDetails(id);
    return person ? [{ id, label: person.display_name }] : [];
  });
  const optionsOf = ({ type, options }: TQuestion, language: string) => {
    if (type === "person" || type === "people") return people;
    if (type === "department") return departments;
    return options.map(({ key, label }) => ({
      id: key,
      label: inLanguage(label, language) || t("pz-conditions:unnamed_option"),
    }));
  };

  return (questions: TQuestion[], language: string): TConditionProperty[] => [
    ...questions.map((question) => ({
      key: question.key,
      label: inLanguage(question.label, language) || t("pz-request-types:form.question_without_text"),
      icon: FIELD_ICONS[question.type],
      kind: kindOf(question.type),
      currency: question.config?.currency,
      options: optionsOf(question, language),
    })),
    {
      key: DEPARTMENT_OPERAND,
      label: t("pz-conditions:requester_department"),
      icon: FIELD_ICONS.department,
      kind: "option",
      options: departments,
    },
  ];
}

const conditionsOf = (tree: TConditionTree): TConditionTree[] => {
  const inner = notChildOf(tree);
  if (inner) return conditionsOf(inner);
  return isGroup(tree) ? childrenOf(tree).flatMap(conditionsOf) : [tree];
};

/**
 * What can be chosen, with everything that the condition already names: a question that moved below or is gone, an
 * option that was removed, a department that the person does not know. So nothing falls out of it without a word.
 */
export function withNamed(
  tree: TConditionTree | null | undefined,
  offered: TConditionProperty[],
  all: TConditionProperty[],
  t: TTranslate
): TConditionProperty[] {
  if (!tree || isEmptyTree(tree)) return offered;
  const found = new Map(offered.map((property) => [property.key, property]));
  for (const condition of conditionsOf(tree)) {
    const parsed = parseCondition(condition);
    if (!parsed) continue;
    const { propertyKey: key, value } = parsed;
    const property = found.get(key) ??
      all.find((one) => one.key === key) ?? { key, label: t("pz-conditions:gone_question"), kind: "text" as const };
    const known = new Set(property.options?.map(({ id }) => id));
    const unknown =
      property.options && Array.isArray(value)
        ? value.filter((id) => !known.has(id)).map((id) => ({ id, label: t("pz-conditions:unknown_value") }))
        : [];
    found.set(key, unknown.length > 0 ? { ...property, options: [...(property.options ?? []), ...unknown] } : property);
  }
  return [...found.values()];
}
