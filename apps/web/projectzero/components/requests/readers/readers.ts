// SPDX-License-Identifier: AGPL-3.0-only

import type { TReader, TRequestReaders } from "../types";

type TKind = TRequestReaders["groups"][number]["kind"];

/** One of the reasons why somebody can read a request. */
export type TReason = Pick<TReader, "steps" | "begun" | "as" | "until"> & { kind: TKind };

/** A person, or a team or department with the number of people in it. */
export type TReaderLine = { key: string; id?: string; name: string; count: number | null; reasons: TReason[] };

/** Everybody once, with all their reasons, in the order in which the server names them. */
export const linesOf = ({ groups }: TRequestReaders): TReaderLine[] => {
  const lines = new Map<string, TReaderLine>();
  for (const { kind, items } of groups) {
    for (const { label: name, count, id, steps, begun, as, until } of items) {
      const key = id ?? `${count === null ? "role" : "group"}:${name}`;
      const line = lines.get(key) ?? { key, id, name, count, reasons: [] };
      line.reasons.push({ kind, steps, begun, as, until });
      lines.set(key, line);
    }
  }
  return [...lines.values()];
};
