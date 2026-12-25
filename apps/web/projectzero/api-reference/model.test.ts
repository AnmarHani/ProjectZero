// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { test } from "node:test";
import { codeOf, CODES } from "./code";
import { areaNames, atAddress, changes, groupsOf, listFor, mentioned, operationsOf, refusalsOf } from "./model";
import { OPERATIONS, SAMPLE, sampleOf } from "./tests/sample";
import { answerExample, bodyExample } from "./schema";
import type { TDocument } from "./types";

const ids = (found: { id: string }[]) => found.map(({ id }) => id);

test("references are put in their place, and only answers that worked are listed", () => {
  const { parameters, answers, method } = sampleOf("get_work_items");
  assert.deepEqual(
    parameters.map(({ name }) => name),
    ["project_id", "order_by", "limit"]
  );
  assert.deepEqual(
    answers.map(({ status }) => status),
    ["200"]
  );
  assert.equal(method, "GET");
});

test("groups follow the areas, and what every token may do comes first", () => {
  const groups = groupsOf(SAMPLE, OPERATIONS);
  assert.deepEqual(
    groups.map(({ area, count }) => [area, count]),
    [
      ["", 1],
      ["work", 5],
      ["files", 2],
    ]
  );
  assert.deepEqual(
    groups[1].sections.map(({ subject, operations }) => [subject, ids(operations)]),
    [
      ["/projects/{project_id}/work-items", ["get_work_items", "post_work_items", "delete_work_item"]],
      ["", ["get_projects", "get_by_number"]],
    ]
  );
  assert.equal(areaNames(SAMPLE, "ar").files, "الملفات");
});

test("an address with real IDs leads to its operations", () => {
  const item = "https://pz.example.com/api/v1/projects/8f1c/work-items/2a5d/?expand=1";
  assert.deepEqual(ids(atAddress(OPERATIONS, item)), ["delete_work_item"]);
  assert.deepEqual(ids(atAddress(OPERATIONS, "/files/import")), ["post_import"]);
  assert.equal(mentioned(OPERATIONS, "GET /work-items/WEB-12")?.id, "get_by_number");
  assert.equal(mentioned(OPERATIONS, "PATCH /projects"), undefined);
  assert.equal(mentioned(OPERATIONS, "in_progress"), undefined);
});

test("a part of a path says in which list its value is found", () => {
  const { path } = sampleOf("delete_work_item");
  assert.equal(listFor(OPERATIONS, path, "project_id")?.id, "get_projects");
  assert.equal(listFor(OPERATIONS, path, "work_item_id")?.id, "get_work_items");
  assert.equal(listFor(OPERATIONS, sampleOf("get_file").path, "file_id"), undefined);
  assert.equal(listFor(OPERATIONS, path, "elsewhere"), undefined);
});

test("only what can happen to a call is listed as going wrong", () => {
  assert.deepEqual(refusalsOf(sampleOf("get_me")), ["token", "too_many"]);
  assert.deepEqual(refusalsOf(sampleOf("get_projects")), ["area_not_given", "closed_to_limited", "token", "too_many"]);
  assert.deepEqual(refusalsOf(sampleOf("post_import")), ["wrong", "area_not_given", "too_large", "token", "too_many"]);
  assert.equal(changes(sampleOf("post_import")), false);
  assert.equal(changes(sampleOf("delete_work_item")), true);
});

const REAL = new URL("../../../api/projectzero/api/reference/openapi.json", import.meta.url);

test("the reference of the server can be shown as a whole", { skip: !existsSync(REAL) }, () => {
  const real = JSON.parse(readFileSync(REAL, "utf8")) as TDocument;
  const operations = operationsOf(real);
  const shapes = real.components.schemas;
  assert.equal(new Set(ids(operations)).size, operations.length);
  assert.equal(
    groupsOf(real, operations).reduce((sum, { count }) => sum + count, 0),
    operations.length
  );
  for (const operation of operations) {
    const { body, answers } = operation;
    const example = body && (body.example ?? bodyExample(body.schema, shapes));
    for (const { schema } of answers) if (schema) assert.notEqual(answerExample(schema, shapes, example), undefined);
    for (const code of CODES) assert.ok(codeOf(code, { operation, typed: {}, body: example, server: "" }));
  }
});
