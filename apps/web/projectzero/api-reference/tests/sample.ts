// SPDX-License-Identifier: AGPL-3.0-only

import { operationsOf } from "../model";
import type { TDocument, TRawOperation, TSchema } from "../types";

const uuid: TSchema = { type: "string", format: "uuid" };
const inPath = (name: string) => ({ name, in: "path" as const, required: true, schema: uuid });
const refused = { default: { $ref: "#/components/responses/Refusal" } };

const operation = (
  operationId: string,
  tags: string[],
  summary: string,
  more: Partial<TRawOperation> = {}
): TRawOperation => ({
  operationId,
  summary,
  "x-summary-ar": "",
  tags,
  "x-areas": Object.fromEntries(tags.map((tag) => [tag, operationId.startsWith("get") ? "read" : "write"])),
  "x-limited": true,
  responses: { "204": {}, ...refused },
  ...more,
});

const json = (schema: TSchema) => ({ content: { "application/json": { schema } } });
const page = (row: TSchema): TSchema => ({
  type: "object",
  properties: {
    results: { type: "array", items: row },
    next_cursor: { type: ["string", "null"] },
    total_count: { type: ["integer", "null"] },
  },
});
const TASK: TSchema = { $ref: "#/components/schemas/Task" };

/** A small reference with one of each kind of thing that the real one has. Only for tests. */
export const SAMPLE: TDocument = {
  info: { description: "", "x-description-ar": "" },
  tags: [
    { name: "work", "x-name": "Work items and projects", "x-name-ar": "عناصر العمل والمشاريع" },
    { name: "files", "x-name": "Files", "x-name-ar": "الملفات" },
  ],
  paths: {
    "/me": { get: operation("get_me", [], "Reads who the token works for.") },
    "/projects": { get: operation("get_projects", ["work"], "Lists the projects.", { "x-limited": false }) },
    "/projects/{project_id}/work-items": {
      get: operation("get_work_items", ["work"], "Lists the work items of a project.", {
        "x-summary-ar": "قائمة عناصر العمل في المشروع.",
        parameters: [
          inPath("project_id"),
          { name: "order_by", in: "query", schema: { type: "string" } },
          { $ref: "#/components/parameters/limit" },
        ],
        responses: { "200": json(page(TASK)), ...refused },
      }),
      post: operation("post_work_items", ["work"], "Makes a work item in a project.", {
        description: "Without `assignee_ids`, the usual assignee gets it.",
        parameters: [inPath("project_id")],
        requestBody: {
          required: true,
          content: {
            "application/json": {
              schema: {
                type: "object",
                properties: {
                  state_id: { type: ["string", "null"], format: "uuid" },
                  priority: { type: "string", enum: ["urgent", "high", "none"] },
                  name: { type: "string", maxLength: 255 },
                },
                required: ["name"],
              },
              example: { name: "Order laptops", state_id: "<ID>", priority: "high" },
            },
          },
        },
        responses: { "201": json(TASK), ...refused },
      }),
    },
    "/projects/{project_id}/work-items/{work_item_id}": {
      delete: operation("delete_work_item", ["work"], "Deletes a work item.", {
        parameters: [inPath("project_id"), inPath("work_item_id")],
      }),
    },
    "/work-items/{project_identifier}-{number}": {
      get: operation("get_by_number", ["work"], "Reads one work item by its number.", {
        parameters: [
          { ...inPath("project_identifier"), schema: { type: "string" } },
          { ...inPath("number"), schema: { type: "integer" } },
        ],
        responses: { "200": json(TASK), ...refused },
      }),
    },
    "/files/{file_id}": {
      get: operation("get_file", ["files", "work"], "Opens a file.", {
        parameters: [inPath("file_id")],
        responses: { "302": { content: { "text/html": {} } }, ...refused },
      }),
    },
    "/files/import": {
      post: operation("post_import", ["files"], "Reads a file.", {
        "x-areas": { files: "read" },
        requestBody: {
          required: true,
          content: {
            "multipart/form-data": {
              schema: {
                type: "object",
                properties: { file: { type: "string", format: "binary" }, title: { type: "string" } },
                required: ["file"],
              },
            },
          },
        },
      }),
    },
  },
  components: {
    parameters: { limit: { name: "limit", in: "query", schema: { type: "integer", minimum: 1, maximum: 100 } } },
    schemas: {
      Person: { type: "object", properties: { id: uuid, display_name: { type: "string" } }, required: ["id"] },
      Task: {
        type: "object",
        properties: {
          id: uuid,
          name: { type: "string" },
          priority: { type: "string" },
          state_id: uuid,
          parent: { anyOf: [{ $ref: "#/components/schemas/Person" }, { type: "null" }] },
          people: { type: "array", items: { $ref: "#/components/schemas/Person" } },
          values: { type: "object", additionalProperties: { type: "number" } },
        },
        required: ["id", "name", "priority", "state_id", "parent"],
      },
    },
  },
};

export const OPERATIONS = operationsOf(SAMPLE);
export const sampleOf = (id: string) => OPERATIONS.find((each) => each.id === id)!;
