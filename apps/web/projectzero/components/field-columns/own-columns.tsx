// SPDX-License-Identifier: AGPL-3.0-only

import { ClockOutline, GroupOutline, HourglassOutline } from "@makeplane/propel/icons";
import { EFFORT_COLUMN, LOGGED_COLUMN, TEAM_COLUMN } from "./keys";
import type { TFieldKey } from "./keys";

/** The name and the icon of the columns that we added and that are no custom fields. */
export const OWN: Record<TFieldKey, { label: string; icon: typeof ClockOutline }> = {
  [TEAM_COLUMN]: { label: "pz-team-work:team", icon: GroupOutline },
  [EFFORT_COLUMN]: { label: "pz-effort:estimate", icon: HourglassOutline },
  [LOGGED_COLUMN]: { label: "pz-effort:logged", icon: ClockOutline },
};
