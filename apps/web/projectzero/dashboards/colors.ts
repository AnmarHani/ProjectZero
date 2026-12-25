// SPDX-License-Identifier: AGPL-3.0-only

import { STATE_GROUP_COLORS } from "@plane/blocks/icons";

/** One measure without groups of its own colour, and everything that is drawn small. */
export const BRAND = "var(--bg-accent-primary)";
export const OTHER = "var(--chart-other)";
/** The eight validated colours, in their order. A ninth part is folded into "Other". */
export const palette = (index: number) => `var(--chart-${(index % 8) + 1})`;

const label = (name: string) => `var(--label-${name}-icon)`;

const PRIORITIES: Record<string, string> = Object.fromEntries(
  ["urgent", "high", "medium", "low", "none"].map((key) => [key, `var(--priority-${key})`])
);

/** The same colours as the chips of a request. */
const REQUESTS: Record<string, string> = {
  draft: label("grey"),
  waiting_for_approval: label("yellow"),
  changes_requested: label("orange"),
  open: label("indigo"),
  in_progress: label("indigo"),
  waiting_for_requester: label("orange"),
  resolved: label("emerald"),
  closed: label("grey"),
  cancelled: label("grey"),
  rejected: label("crimson"),
};

const TARGETS: Record<string, string> = {
  scheduled: label("indigo"),
  at_risk: label("yellow"),
  late: label("crimson"),
  missed: label("crimson"),
  met: label("emerald"),
  paused: label("grey"),
  unavailable: label("grey"),
};

const STEPS: Record<string, string> = {
  active: label("indigo"),
  complete: label("emerald"),
  sent_back: label("orange"),
  rejected: label("crimson"),
  cancelled: label("grey"),
};

const KNOWN: Record<string, Record<string, string>> = {
  state__group: STATE_GROUP_COLORS,
  priority: PRIORITIES,
  status: REQUESTS,
  target_state: TARGETS,
  approval_target_state: TARGETS,
  approval_state: STEPS,
};

/** The colour that a status, a priority or a label has everywhere in the app, or null for a group without one. */
export const groupColor = (groupedBy: string | undefined, key: string, given: string | null): string | null =>
  KNOWN[groupedBy ?? ""]?.[key] ?? given;
