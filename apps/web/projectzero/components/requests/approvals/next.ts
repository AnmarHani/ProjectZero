// SPDX-License-Identifier: AGPL-3.0-only

type TRow = { id: string };

/**
 * The request to open after the decision on `id`: the next one in the list, or the first one when that was the last.
 * `rows` is the list as the person saw it, `waiting` is what is left of it now.
 */
export const nextAfter = <T extends TRow>(rows: T[], id: string, waiting: T[] = rows): T | undefined => {
  const after = rows.slice(rows.findIndex((row) => row.id === id) + 1);
  const left = waiting.filter((row) => row.id !== id);
  return left.find((row) => after.some((other) => other.id === row.id)) ?? left[0];
};
