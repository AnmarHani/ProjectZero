// SPDX-License-Identifier: AGPL-3.0-only

import { isEqual, pickBy } from "lodash-es";
import { isEmptyValue, optionsOf } from "@/projectzero/fields/format";
import type { TField, TFieldValue, TItemValues } from "@/projectzero/fields/types";

/** Without what the server would refuse for a new item: one wrong value keeps all of them from being saved. */
const usable = ({ type, options }: TField, value: TFieldValue = null): TFieldValue => {
  const offered = () => optionsOf(options, value).filter(({ archived }) => !archived);
  switch (type) {
    case "dropdown":
      return offered()[0]?.id ?? null;
    case "labels":
      return offered().map(({ id }) => id);
    case "relation":
      return value && typeof value === "object" && "ref" in value ? value : null;
    // The files of an item are its own.
    case "file":
    case "files":
      return null;
    default:
      return value;
  }
};

/** What a new item starts with: the defaults of the fields, or the values of the item that it is a copy of. */
export const startValues = (fields: TField[], copied?: TItemValues): TItemValues =>
  Object.fromEntries(fields.map((field) => [field.id, usable(field, copied ? copied[field.id] : field.default)]));

/** For every field what the person gave, also in another project that has the same field, or else its start value. */
export const currentValues = (fields: TField[], start: TItemValues, given: TItemValues): TItemValues =>
  Object.fromEntries(fields.map(({ id }) => [id, (id in given ? given[id] : start[id]) ?? null]));

/** Those that the item does not have yet. */
export const changedValues = (values: TItemValues, saved: TItemValues = {}): TItemValues =>
  pickBy(values, (value, id) => !isEqual(value, saved[id]) && !(isEmptyValue(value) && isEmptyValue(saved[id])));
