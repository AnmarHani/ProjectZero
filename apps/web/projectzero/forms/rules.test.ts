// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { shownItems } from "./rules";
import type { TItem, TOp, TOperand, TRule, TValues } from "./types";

type TWritten = [string, TOp, TOperand][];
type TCase = {
  about: string;
  items: { id: string; type: TItem["type"]; match?: TRule["match"]; show_if?: TWritten; end_if?: TWritten }[];
  values: TValues;
  shown: string[];
};
// The server is tested with the same cases.
const file = new URL("../../../api/projectzero/tests/form_rules.json", import.meta.url);
const CASES = JSON.parse(readFileSync(file, "utf-8")) as TCase[];

for (const { about, items, values, shown } of CASES)
  test(about, () => {
    const read = items.map(({ id, type, match = "all", show_if, end_if }): TItem => {
      const rule = (written?: TWritten): TRule | null =>
        written ? { match, conditions: written.map(([question, op, value]) => ({ question, op, value })) } : null;
      return { id, type, title: "", help: "", show_if: rule(show_if), end_if: rule(end_if) };
    });
    assert.deepEqual(
      shownItems(read, values).map(({ id }) => id),
      shown
    );
  });
