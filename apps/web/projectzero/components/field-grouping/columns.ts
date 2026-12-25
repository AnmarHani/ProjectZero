/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { storedType } from "@/projectzero/fields/types";
import { displayValue } from "@/projectzero/fields/format";
import type { TField } from "@/projectzero/fields/types";
import { label } from "@/projectzero/i18n/label";
import { NONE, orderedGroups } from "../field-groups/groups";

type Column = { id: string; name: string; color?: string };

/** Empty choices stay available. Retired choices appear last and only while still in use. */
export function fieldGroupColumns(
  field: Pick<TField, "type" | "options" | "config">,
  keys: string[],
  locale: string,
  noneLabel: string,
  nameOf: (id: string) => string
): Column[] {
  const none = { id: NONE, name: noneLabel };
  if (field.type === "dropdown" || field.type === "labels") {
    const held = new Set(keys);
    const options = [
      ...field.options.filter((option) => !option.archived),
      ...field.options.filter((option) => option.archived && held.has(option.id)),
    ];
    return [...options.map(({ id, label: text, color }) => ({ id, name: label(text, locale), color })), none];
  }
  const type = storedType(field) ?? field.type;
  if (type === "checkbox") {
    return ["True", "False"].map((id) => ({ id, name: displayValue(field, id === "True", locale, "UTC") }));
  }
  return orderedGroups(keys, type, nameOf).map((id) => {
    if (id === NONE) return none;
    const value = field.type === "rating" ? Number(id) : id;
    return { id, name: displayValue(field, value, locale, "UTC", nameOf) };
  });
}
