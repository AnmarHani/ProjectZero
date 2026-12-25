/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { TPayload } from "@/projectzero/services/template.service";
import { itemsOf } from "../draft";

export function anchorsOf(doc: TPayload | undefined, n?: number, locale = "en") {
  const anchors = [
    { value: "TODAY", part: "today", name: "" },
    { value: "START", part: "plan", name: "" },
  ];
  if (!doc) return anchors;
  for (const v of doc.variables)
    if (v.type === "date")
      anchors.push({
        value: "{{" + v.key + "}}",
        part: "variable",
        name: (locale === "ar" ? v.name.ar || v.name.en : v.name.en || v.name.ar) || v.key,
      });
  for (const item of itemsOf(doc))
    if (item.n !== n) {
      for (const part of ["start", "due"])
        anchors.push({
          value: "{{#" + item.n + "." + part + "}}",
          part,
          name: item.n + " · " + item.title,
        });
    }
  for (const cycle of doc.cycles ?? []) {
    for (const part of ["start", "end"])
      anchors.push({
        value: "{{cycle" + cycle.n + "." + part + "}}",
        part: "cycle_" + part,
        name: cycle.name || String(cycle.n),
      });
  }
  return anchors;
}
