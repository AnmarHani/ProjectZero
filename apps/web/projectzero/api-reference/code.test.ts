// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { test } from "node:test";
import { briefOf } from "./brief";
import { codeOf, CODES, python } from "./code";
import type { TCode } from "./code";
import { piecesOf } from "./color";
import { SAMPLE, sampleOf } from "./tests/sample";

const server = "https://pz.example.com";
const code = (kind: TCode, id: string, typed = {}, body?: unknown) =>
  codeOf(kind, { operation: sampleOf(id), typed, body, server });

test("what was typed stands in the address, masked, and what is missing is seen", () => {
  assert.equal(
    code("curl", "get_work_items", { project_id: "a/b", order_by: "-updated_at", limit: "" }),
    [
      "curl 'https://pz.example.com/api/v1/projects/a%2Fb/work-items?order_by=-updated_at' \\",
      '  -H "Authorization: Bearer $PROJECTZERO_TOKEN"',
    ].join("\n")
  );
  assert.match(code("curl", "get_work_items"), /projects\/<project_id>\/work-items'/);
});

test("a quote in the body does not end the command", () => {
  const made = code("curl", "post_work_items", { project_id: "1" }, { name: "Sara's $(laptop)" });
  assert.ok(made.includes(String.raw`-d '{` + "\n" + String.raw`  "name": "Sara'\''s $(laptop)"`));
});

test("Python has its own words for values", () => {
  assert.equal(
    python({ a: true, b: null, c: [1, "x"], d: {} }),
    '{\n    "a": True,\n    "b": None,\n    "c": [\n        1,\n        "x",\n    ],\n    "d": {},\n}'
  );
  const made = code("python", "post_work_items", { project_id: "1" }, { name: "A" });
  assert.ok(made.includes('requests.post(\n    "https://pz.example.com/api/v1/projects/1/work-items",'));
  assert.ok(made.includes('    json={\n        "name": "A",\n    },'));
});

test("a file is sent as a form, and a link to a file is opened without the token", () => {
  assert.ok(code("curl", "post_import", { file: "tasks.csv" }).includes("-F 'file=@tasks.csv'"));
  assert.ok(code("python", "post_import", { file: "tasks.csv" }).includes('files={"file": open("tasks.csv", "rb")}'));
  assert.ok(code("javascript", "post_import").includes('form.append("file", await openAsBlob("file"), "file");'));
  assert.ok(code("curl", "get_file").endsWith('curl -o answer "$link"'));
  assert.ok(code("python", "get_file").includes("allow_redirects=False"));
  assert.ok(code("javascript", "get_file").includes('redirect: "manual"'));
});

test("every color of the code together is the code again", () => {
  for (const kind of CODES) {
    const text = code(kind, "post_work_items", {}, { name: 'Two #1 "laptops"', open: true });
    const pieces = piecesOf(text, kind);
    assert.equal(pieces.map((piece) => piece.text).join(""), text);
    assert.ok(pieces.some(({ color }) => color === "string"));
  }
  const pieces = piecesOf('{"a": "x: 1", "b": -1.5, "c": null}', "json");
  assert.deepEqual(
    pieces.filter(({ color }) => color === "value").map(({ text }) => text),
    ["-1.5", "null"]
  );
});

test("the text for an assistant has every shape that it names", () => {
  const brief = briefOf(sampleOf("get_work_items"), SAMPLE.components.schemas, server);
  assert.ok(brief.includes("`GET https://pz.example.com/api/v1/projects/{project_id}/work-items`"));
  assert.ok(brief.includes("- `limit` (query, optional): integer"));
  assert.ok(brief.includes("results?: Task[]"));
  assert.ok(brief.includes("\nTask = {id: uuid, name: string"));
  assert.ok(brief.includes("parent: Person|null"));
  assert.ok(brief.includes("\nPerson = {id: uuid, display_name?: string}"));
});
