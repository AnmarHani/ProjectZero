// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { TField, TFieldType, TFieldValue } from "../../fields/types";
import type { TPayload, TVariable, TVariableType } from "../../services/template.service";
import { changeItem, itemsOf, keyFor } from "../draft";

type Kind = TFieldType | "email" | "phone";
type Currency = { field?: string; variable?: string };
export type TBinding = { var: string } | { value: TFieldValue } | { rule: string };
export type TStored = TBinding | TFieldValue;

/** Same matches as proj/tpl/planner.py FIELD_FITS. Rating and progress are numbers. */
const kinds: Partial<Record<Kind, TVariableType>> = {
  text: "text",
  link: "text",
  email: "text",
  phone: "text",
  long_text: "long_text",
  number: "number",
  rating: "number",
  progress: "number",
  money: "money",
  date: "date",
  datetime: "date",
  person: "person",
  dropdown: "choice",
  checkbox: "yes_no",
};

export function fits(variableType: TVariableType, fieldType: Kind, currency?: Currency) {
  return (
    kinds[fieldType] === variableType &&
    (fieldType !== "money" || !currency || (!!currency.field && currency.field === currency.variable))
  );
}

export const variableTypeFor = (field: TField) => kinds[field.type];

/** Previously saved templates may contain bare values. Keep false and zero. */
export function bindingOf(stored: TStored | undefined): TBinding | undefined {
  if (stored == null) return;
  if (typeof stored === "object" && ("value" in stored || "var" in stored || "rule" in stored)) return stored;
  return { value: stored };
}

export function bind(doc: TPayload, n: number, id: string, binding?: TBinding): TPayload {
  const fields = { ...itemsOf(doc).find((one) => one.n === n)?.fields };
  if (binding) fields[id] = binding;
  else delete fields[id];
  return changeItem(doc, n, { fields: Object.keys(fields).length ? fields : undefined });
}

export function makeVariable(doc: TPayload, n: number, field: TField): TPayload {
  const type = variableTypeFor(field);
  if (!field.can_edit || !type || !itemsOf(doc).some((one) => one.n === n)) return doc;
  const { en, ar } = field.name;
  const key = keyFor(
    en || ar,
    doc.variables.map((one) => one.key)
  );
  const variable: TVariable = { key, name: { en, ar }, type, required: field.required };
  if (type === "money") variable.currency = field.config.currency;
  if (type === "choice") variable.options_from = { field: field.id };
  const next = bind(doc, n, field.id, { var: key });
  return { ...next, variables: [...doc.variables, variable] };
}
