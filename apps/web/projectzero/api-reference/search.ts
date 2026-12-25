// SPDX-License-Identifier: AGPL-3.0-only

import { sortBy } from "lodash-es";
import { atAddress } from "./model";
import type { TOperation } from "./types";

/** What people say for something that has another name in a path. */
const ALSO: [RegExp, string][] = [
  [/work-items/, "task tasks issue issues due overdue مهمة مهام متأخر"],
  [/docs/, "page pages document صفحة صفحات"],
  [/members|people|\/me/, "user users مستخدم مستخدمين"],
  [/states|status/, "status statuses workflow"],
];

const plain = (text: string) =>
  text
    .toLowerCase()
    .replace(/[\u064B-\u0652\u0640]/g, "")
    .replace(/[أإآ]/g, "ا")
    .replace(/ى/g, "ي")
    .replace(/ة/g, "ه");

/** Where words are looked for: in the address, in what it does, in its area and in what else is written about it. */
type TEntry = { operation: TOperation; places: string[] };

/** `names` has the names of the areas in every language in which somebody may look for them. */
export function indexOf(operations: TOperation[], names: Record<string, string>[]): TEntry[] {
  return operations.map((operation) => {
    const { method, path, id, summary, description = "", tags, parameters, body } = operation;
    const fields = [...parameters.map(({ name }) => name), ...Object.keys(body?.schema.properties ?? {})];
    return {
      operation,
      places: [
        [method, path],
        [summary, operation["x-summary-ar"]],
        names.flatMap((each) => tags.map((tag) => each[tag])).concat(tags),
        [
          description,
          operation["x-description-ar"] ?? "",
          id,
          ...fields,
          ...ALSO.filter(([pattern]) => pattern.test(path)).map(([, words]) => words),
        ],
      ].map((texts) => plain(texts.join(" "))),
    };
  });
}

/** What has all the words, whatever is closest to them first, and what is about the thing itself before its details. An
 *  address with real IDs in it finds its operations. */
export function search(entries: TEntry[], typed: string): TOperation[] {
  const words = plain(typed).split(/\s+/).filter(Boolean);
  if (words.length === 0) return [];
  const ranked = entries.flatMap(({ operation, places }) => {
    const found = words.map((word) => places.findIndex((text) => text.includes(word)));
    return found.includes(-1) ? [] : [{ operation, at: Math.max(...found) }];
  });
  if (ranked.length)
    return sortBy(ranked, [({ at }) => at, ({ operation: { path } }) => path.split("/").length]).map(
      ({ operation }) => operation
    );
  const address = typed.split(/\s+/).find((word) => word.includes("/"));
  return address
    ? atAddress(
        entries.map(({ operation }) => operation),
        address
      )
    : [];
}
