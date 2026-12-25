// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import assert from "node:assert/strict";
import { test } from "node:test";
import { encode, namedFields, toIds, toNames } from "./names";

const fields = [
  { id: "a", name: "Price", scope: "IT" },
  { id: "b", name: "Price", scope: "Shared" },
  { id: "c", name: "التكلفة", scope: "IT" },
  { id: "d", name: "Tax }", scope: "IT" },
  { id: "due_date", name: "تاريخ الاستحقاق", scope: "Built-in" },
];

test("scope disambiguates names, even when the scoped name is itself a field", () => {
  assert.equal(toIds("{Price (IT)} + {price (shared)}", fields), "{#a} + {#b}");
  assert.equal(toIds("{Price}", fields), "{Price}");
  const more = fields.concat({ id: "e", name: "Price (IT)", scope: "IT" });
  assert.equal(new Set(namedFields(more).map((field) => field.name)).size, more.length);
  assert.equal(toIds(toNames("{#a} + {#e}", more), more), "{#a} + {#e}");
});

test("translated built-ins, Arabic, braces and quotes round-trip without rewriting literals", () => {
  const source = 'IF({#due_date} > TODAY(), "{#a} ""{#b}""", {#c} & {#d})';
  const text = 'IF({تاريخ الاستحقاق} > TODAY(), "{#a} ""{#b}""", {التكلفة} & {Tax }}})';
  assert.equal(toNames(source, fields), text);
  assert.equal(toIds(text, fields), source);
  assert.equal(toIds("“{Price (IT)}”", fields), "“{Price (IT)}”");
});

test("renames follow IDs and deleted or unknown fields remain for the server to explain", () => {
  const renamed = [{ ...fields[0], name: "Budget" }];
  assert.equal(toNames("{#a} + {#b}", renamed), "{Budget} + {#b}");
  assert.equal(toIds("{Unknown} + {#b}", renamed), "{Unknown} + {#b}");
});

test("map server code points to textarea selections across names and astral characters", () => {
  const text = '"🚀" & {التكلفة} + {Tax }}}';
  const { source, selection } = encode(text, fields);
  assert.equal(source, '"🚀" & {#c} + {#d}');
  assert.equal(text.slice(...selection({ from: 6, to: 10 })), "{التكلفة}");
  assert.equal(text.slice(...selection({ from: 11, to: 12 })), "+");
  assert.equal(text.slice(...selection({ from: 13, to: 17 })), "{Tax }}}");
});
