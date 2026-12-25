// SPDX-License-Identifier: AGPL-3.0-only

import { BASE, isJson } from "./model";
import type { TShapes } from "./schema";
import type { TOperation, TSchema } from "./types";

const FORMATS: Record<string, string> = { uuid: "uuid", date: "date", "date-time": "datetime", binary: "file" };

/** A shape in the short form that people know from TypeScript. The names of shared shapes are collected in `used`. */
export function written(schema: TSchema, used: Set<string>): string {
  if (schema.$ref) {
    const name = schema.$ref.slice(schema.$ref.lastIndexOf("/") + 1);
    used.add(name);
    return name;
  }
  if (schema.anyOf) return schema.anyOf.map((each) => written(each, used)).join("|");
  if (Array.isArray(schema.type)) return schema.type.map((type) => written({ ...schema, type }, used)).join("|");
  if (schema.enum) return schema.enum.map((each) => JSON.stringify(each)).join("|");
  if (schema.type === "array") {
    const row = written(schema.items ?? {}, used);
    return row.includes("|") && !row.endsWith("}") ? `(${row})[]` : `${row}[]`;
  }
  if (schema.type === "object") {
    const { properties = {}, required = [], additionalProperties } = schema;
    const fields = Object.entries(properties).map(
      ([name, each]) => `${name}${required.includes(name) ? "" : "?"}: ${written(each, used)}`
    );
    if (typeof additionalProperties === "object") fields.push(`[key]: ${written(additionalProperties, used)}`);
    return fields.length ? `{${fields.join(", ")}}` : "object";
  }
  if (schema.type === "null") return "null";
  return FORMATS[schema.format ?? ""] ?? schema.type ?? "any";
}

/** Everything about one operation as a text for an assistant that knows nothing else of the reference. It is in
 *  English, as the names in it are. */
export function briefOf(operation: TOperation, shapes: TShapes, server: string): string {
  const { method, path, summary, description, parameters, body, answers, "x-areas": areas } = operation;
  const used = new Set<string>();
  const needs = Object.entries(areas).map(([area, level]) => `${area} (${level})`);
  const lines = [
    `# ${method} ${path}`,
    "",
    summary,
    ...(description ? ["", description] : []),
    "",
    `- Address: \`${method} ${server}${BASE}${path}\``,
    "- Sign in: header `Authorization: Bearer <access token>`",
    `- Areas that the token needs: ${needs.join(", ") || "none"}`,
    `- Tokens that are limited to chosen places: ${operation["x-limited"] ? "work here too" : "do not work here"}`,
  ];
  if (parameters.length)
    lines.push(
      "",
      "## Parameters",
      "",
      ...parameters.map(({ name, in: place, required, description: about, schema }) => {
        const note = about ? `. ${about}` : "";
        return `- \`${name}\` (${place}, ${required ? "required" : "optional"}): ${written(schema, used)}${note}`;
      })
    );
  if (body) {
    lines.push("", `## Body (${body.type})`, "", "```ts", written(body.schema, used), "```");
    if (body.example !== undefined)
      lines.push("", "For example:", "", "```json", JSON.stringify(body.example, null, 2), "```");
  }
  lines.push("", "## Answer", "");
  for (const { status, type, schema } of answers)
    lines.push(
      isJson(type) && schema ? `- ${status}: \`${written(schema, used)}\`` : `- ${status}: ${type ?? "without a body"}`
    );
  lines.push(
    "- 400 and above: `{code: string, message: string, details: object}`. Decide by `code`. After 429, wait as many seconds as the header `Retry-After` says."
  );
  // A shape can name others, which join the set while it is read.
  const definitions: string[] = [];
  for (const name of used) definitions.push(`${name} = ${written(shapes[name] ?? {}, used)}`);
  if (definitions.length)
    lines.push(
      "",
      "## Shapes",
      "",
      "`?` after a name says that a field may be missing.",
      "",
      "```ts",
      ...definitions,
      "```"
    );
  return `${lines.join("\n")}\n`;
}
