/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import type { TMeeting, meetingsService } from "../services/meetings.service";
import type { TPzError } from "../services/pz-api.service";
import { clockText, dayText, momentText } from "./times";

type TItem = { workspaceSlug: string; projectId: string; issueId: string };

/** The details include personal data. Never reuse them or an edit draft across accounts. */
export function panelKey(userId: string, { workspaceSlug, projectId, issueId }: TItem) {
  return `pz-meeting:${userId}:${workspaceSlug}:${projectId}:${issueId}`;
}

/** Saving the first meeting updates the rows before the cached metadata is refreshed. */
export function detailKey(scope: string, inUse: boolean | undefined, hasMeetings: boolean) {
  return inUse || hasMeetings ? scope : null;
}

export function canEditMeeting(meeting: TMeeting | null | undefined, disabled: boolean) {
  return !!meeting?.can_edit && !disabled && !meeting.set_in_calendly;
}

export async function readMeeting(issueId: string, read: typeof meetingsService.read) {
  try {
    return (await read([issueId])).meetings[issueId] ?? null;
  } catch (error) {
    const { code } = error as TPzError;
    if (code === "not_found" || code === "forbidden") return null;
    throw error;
  }
}

export function meetingEnd(meeting: Pick<TMeeting, "starts_at" | "ends_at">, locale: string, zone: string) {
  const { starts_at, ends_at } = meeting;
  return dayText(starts_at, locale, zone) === dayText(ends_at, locale, zone)
    ? clockText(ends_at, locale, zone)
    : momentText(ends_at, locale, zone);
}
