// SPDX-License-Identifier: AGPL-3.0-only

import type { IIssueDisplayProperties } from "@plane/types";
import type { TField } from "@/projectzero/fields/types";

const PREFIX = "customproperty_";

export type TFieldKey = `customproperty_${string}`;

/** Whether a display property of Plane's stands for a custom field. */
export const isFieldKey = (key: string): key is TFieldKey => key.startsWith(PREFIX);

export const fieldIdOf = (key: TFieldKey): string => key.slice(PREFIX.length);

export const fieldKeyOf = (fieldId: string): TFieldKey => `${PREFIX}${fieldId}`;

// Display preferences only. Real field IDs are UUIDs. Filters and grouping use the server's own keys, such as "team".
export const TEAM_COLUMN = fieldKeyOf("team");
export const EFFORT_COLUMN = fieldKeyOf("effort");
export const LOGGED_COLUMN = fieldKeyOf("logged");
/** What we added to a work item that is no custom field. */
export const OWN_COLUMNS = [TEAM_COLUMN, EFFORT_COLUMN, LOGGED_COLUMN];

/**
 * The custom fields that are switched on, in the order of the field list. A field that is not in the list, because it
 * is gone or the person may not see it, is never drawn, even when a saved view has it switched on.
 */
export const shownFieldKeys = (
  displayProperties: IIssueDisplayProperties | undefined,
  fields: Pick<TField, "id">[]
): TFieldKey[] =>
  [...OWN_COLUMNS, ...fields.map(({ id }) => fieldKeyOf(id))].filter((key) => displayProperties?.[key] === true);
