// SPDX-License-Identifier: AGPL-3.0-only

import type { IIssueDisplayProperties } from "@plane/types";

type TColumn = keyof IIssueDisplayProperties;

/** Not one of Plane's display properties: the column goes and comes with "Due date" (design-ui 8.24, Rows). */
export const MEETING_COLUMN = "od_meeting" as TColumn;

export const isMeetingColumn = (key: string): boolean => key === MEETING_COLUMN;

/** Puts the column right after "Due date" when that is shown and a project the reader can read has a Meeting. */
export const withMeetingColumn = (
  columns: TColumn[],
  displayProperties: IIssueDisplayProperties | undefined,
  hasMeetings: boolean
): TColumn[] => {
  const at = columns.indexOf("due_date");
  if (!hasMeetings || at < 0 || !displayProperties?.due_date) return columns;
  return [...columns.slice(0, at + 1), MEETING_COLUMN, ...columns.slice(at + 1)];
};
