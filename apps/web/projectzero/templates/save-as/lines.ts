// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { TSavePreview, TTemplateKind } from "@/projectzero/services/template.service";

type Text = (key: string, values?: { count: number }) => string;
export function lines(kind: TTemplateKind, preview: TSavePreview, t: Text) {
  const { items = 0, cycles = 0, modules = 0, links = 0 } = preview.counts;
  const copied: string[] = [];
  const add = (what: string, count: number) => {
    if (count > 0) copied.push(t("pz-templates:save.copied." + what, { count }));
  };
  if (kind !== "work_item") copied.push(t("pz-templates:save.copied." + kind));
  add("work_item", items);
  add("cycles", cycles);
  add("modules", modules);
  add("links", links);
  if (items || cycles || modules) copied.push(t("pz-templates:save.dates"));
  // Keep every exclusion the server returns, including newer or project-only reasons.
  const omitted = preview.left_out
    .filter((row) => row.count > 0)
    .map(({ what, count, label }) =>
      what === "assignees" || what === "restricted_values" ? t("pz-templates:save.omitted." + what, { count }) : label
    );
  if (preview.never_saved) omitted.push(preview.never_saved);
  return { copied, omitted };
}
