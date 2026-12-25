/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { TLibraryOrder, TTemplate, TTemplateKind, TTemplateOrigin } from "../services/template.service";

export const groups = ["none", "kind", "source", "owner"] as const;
export const orders = ["recent", "name", "uses"] as const;
export type TGroup = (typeof groups)[number];
export type TDisplay = {
  group: TGroup;
  order: TLibraryOrder;
  kind: TTemplateKind | "";
  origin: TTemplateOrigin | "orphans";
};
export const defaults: TDisplay = { group: "none", order: "recent", kind: "", origin: "" };
type TSection = { key: string; label: string; rows: TTemplate[]; rank: number };

/** Use only the audience labels supplied to this reader. Never resolve the source project by ID. */
export function sections(rows: TTemplate[], group: TGroup, t: (key: string) => string, locale: string) {
  const result = new Map<string, TSection>();
  const identity = (row: TTemplate): [string, string, number] => {
    if (group === "kind") return [row.kind, t("pz-templates:kind." + row.kind), 0];
    if (group === "none") return ["all", "", 0];
    if (row.example) return ["examples", t("pz-templates:origin.examples"), 6];
    if (group === "owner")
      return [
        row.owner?.id ?? "former",
        row.mine ? t("pz-templates:you") : (row.owner?.display_name ?? t("pz-templates:left")),
        row.mine ? 0 : 1,
      ];
    const places = ["project", "folder", "department", "organization"] as const;
    for (const [rank, kind] of places.entries()) {
      const place = row.sharing.places.find((p) => p.kind === kind && p.label);
      if (place) return [kind + "/" + place.id, place.label, rank];
    }
    return row.mine ? ["mine", t("pz-templates:origin.mine"), 5] : ["shared", t("pz-templates:origin.shared"), 4];
  };
  for (const row of rows) {
    const [key, label, rank] = identity(row);
    const section = result.get(key) ?? { key, label, rank, rows: [] as TTemplate[] };
    section.rows.push(row);
    result.set(key, section);
  }
  const ordered = Array.from(result.values());
  ordered.sort((a, b) => a.rank - b.rank || a.label.localeCompare(b.label, locale));
  return ordered;
}

export function recipientLabel(sharing: TTemplate["sharing"]) {
  if (!sharing.reach || sharing.reach.everyone || sharing.state === "private") return null;
  const entries = [...sharing.places, ...sharing.audience].filter((item) => !!item.label);
  return entries.length ? { name: entries[0].label, others: entries.length - 1 } : null;
}
