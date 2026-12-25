/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { TFillPair, TSide } from "@/projectzero/ai/fill";
import type { TPayload, TVariable } from "@/projectzero/services/template.service";
import { changeVariable } from "../draft";

const sides = (value?: TVariable["name"]) => ({ en: value?.en ?? "", ar: value?.ar ?? "" });
export const variablePairs = (rows: TVariable[]): TFillPair[] =>
  rows.flatMap(({ key, name, help, options }) => [
    { key: key + ".name", about: "field" as const, ...sides(name) },
    { key: key + ".help", about: "help" as const, context: name, max: 500, ...sides(help) },
    ...(options ?? []).map((option) =>
      Object.assign({ key: key + `.option.` + option.key, about: `option` as const, context: name }, sides(option.name))
    ),
  ]);

export function putTranslation(doc: TPayload, address: string, side: TSide, text: string): TPayload {
  const [key, kind, ...rest] = address.split(".");
  const row = doc.variables.find((v) => v.key === key);
  if (!row) return doc;
  if (kind === "name" || kind === "help")
    return changeVariable(doc, key, { [kind]: { ...sides(row[kind]), [side]: text } });
  if (kind !== "option" || !row.options) return doc;
  const optionKey = rest.join(".");
  return changeVariable(doc, key, {
    options: row.options.map((option) =>
      option.key === optionKey ? { key: option.key, name: { ...option.name, [side]: text } } : option
    ),
  });
}
