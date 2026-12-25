// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { TIssuePriorities } from "@plane/types";
import type { TDraft, TTimeGoal } from "../types";

/** Empty clears one target. An invalid value leaves all the saved targets alone. */
export function workingMinutes(text: string): number | null | undefined {
  const digits = text.trim().replace(/[٠-٩۰-۹]/g, (digit) => String(digit.charCodeAt(0) & 15));
  if (!digits) return null;
  if (!/^\d+$/.test(digits)) return undefined;
  const minutes = Number(digits);
  return minutes >= 1 && minutes <= 525600 ? minutes : undefined;
}

export function withGoal(draft: TDraft, priority: TIssuePriorities, goal: TTimeGoal, minutes: number | null): TDraft {
  const targets = { ...draft.targets };
  const row = { ...targets[priority] };
  if (minutes === null) delete row[goal];
  else row[goal] = minutes;
  if (Object.keys(row).length) targets[priority] = row;
  else delete targets[priority];
  return { ...draft, targets };
}
