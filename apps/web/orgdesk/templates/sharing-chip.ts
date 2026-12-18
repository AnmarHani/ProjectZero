// SPDX-License-Identifier: AGPL-3.0-only

import type { TTemplate } from "@/orgdesk/services/template.service";

/** The sharing chip of a template's row (design 8.24): which text, and the count it takes. */
export function sharingChip(sharing: TTemplate["sharing"]): { key: string; count?: number } {
  const { state, reach } = sharing;
  if (state === "private") return { key: "private" };
  if (!reach) return { key: "shared" };
  if (reach.everyone) return { key: "everyone" };
  if (reach.people > 0) return { key: "people", count: reach.people };
  if (reach.places > 0) return { key: "places", count: reach.places };
  return { key: "shared" };
}
