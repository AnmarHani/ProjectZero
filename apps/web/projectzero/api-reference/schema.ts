// SPDX-License-Identifier: AGPL-3.0-only

import { sortBy } from "lodash-es";
import type { TSchema } from "./types";

export type TShapes = Record<string, TSchema>;

const nameIn = (ref: string) => ref.slice(ref.lastIndexOf("/") + 1);

/** The shape itself instead of its name, and whether it can be null. */
export function resolved(schema: TSchema, shapes: TShapes): { schema: TSchema; canBeNull: boolean; name?: string } {
  if (schema.$ref) return { ...resolved(shapes[nameIn(schema.$ref)] ?? {}, shapes), name: nameIn(schema.$ref) };
  if (schema.anyOf) {
    const others = schema.anyOf.filter(({ type }) => type !== "null");
    const one = others.length === 1 ? resolved(others[0], shapes) : { schema: {} };
    return { ...one, canBeNull: others.length < schema.anyOf.length };
  }
  if (!Array.isArray(schema.type)) return { schema, canBeNull: false };
  const types = schema.type.filter((type) => type !== "null");
  return {
    schema: { ...schema, type: types.length === 1 ? types[0] : undefined },
    canBeNull: types.length < schema.type.length,
  };
}

/** The word for what a value looks like. `any` can be everything. */
export function kindOf({ type, format, enum: options }: TSchema): string {
  if (type === "string") {
    if (options && options.length > 1) return "option";
    return ["uuid", "date", "date-time", "email", "binary"].includes(format ?? "") ? format! : "string";
  }
  return typeof type === "string" ? type : "any";
}

export type TField = {
  name: string;
  isRequired: boolean;
  canBeNull: boolean;
  /** What each row of a list looks like, if the field is one, or else the field itself. */
  value: TSchema;
  isList: boolean;
  /** Whether there is more inside. */
  hasFields: boolean;
};

const holds = ({ properties, additionalProperties }: TSchema) =>
  Object.keys(properties ?? {}).length > 0 || typeof additionalProperties === "object";

function fieldOf(name: string, isRequired: boolean, raw: TSchema, shapes: TShapes): TField {
  const outer = resolved(raw, shapes);
  const isList = outer.schema.type === "array";
  const value = isList ? resolved(outer.schema.items ?? {}, shapes).schema : outer.schema;
  return { name, isRequired, canBeNull: outer.canBeNull, value, isList, hasFields: holds(value) };
}

/** What stands in an object, the required things first. */
export function fieldsOf(schema: TSchema, shapes: TShapes): TField[] {
  const { properties = {}, required = [], additionalProperties } = resolved(schema, shapes).schema;
  const named = Object.entries(properties).map(([name, each]) => fieldOf(name, required.includes(name), each, shapes));
  const free = typeof additionalProperties === "object" ? [fieldOf("<key>", false, additionalProperties, shapes)] : [];
  return [...sortBy(named, ({ isRequired }) => !isRequired), ...free];
}

/** The rows of an answer that comes in pages. */
export function rowOf(schema: TSchema, shapes: TShapes): TSchema | undefined {
  const { properties } = resolved(schema, shapes).schema;
  return properties?.results?.items && properties.next_cursor && properties.total_count
    ? properties.results.items
    : undefined;
}

/** Stands in an example where a real ID has to come. */
export const PLACEHOLDER = /<(?:ID[^>]*|key|[a-z]+(?:_[a-z]+)*_id)>/;

/** Values that say more than "text" does. */
const USUAL: Record<string, unknown> = {
  name: "Website relaunch",
  title: "Laptop for a new colleague",
  label: "Design",
  description: "Three for the new team.",
  description_html: "<p>Three for the new team.</p>",
  comment_html: "<p>Ordered.</p>",
  display_name: "Sara",
  first_name: "Sara",
  last_name: "Khalil",
  color: "#3f76ff",
  group: "started",
  status: "open",
  state__group: "started",
  priority: "high",
  identifier: "WEB",
  timezone: "Asia/Riyadh",
  currency: "SAR",
  url: "https://example.com/plan",
  amount: "1250.50",
  locale: "en",
};
const BY_KIND: Record<string, unknown> = {
  date: "2026-05-31",
  "date-time": "2026-05-31T09:30:00Z",
  email: "sara@example.com",
  integer: 3,
  number: 1.5,
  boolean: true,
  object: {},
};
/** An ID that looks like one, and another for each name, so that nobody takes two of them for the same thing. */
const idFor = (name: string) => {
  const sum = [...name].reduce((total, letter) => (total * 31 + letter.charCodeAt(0)) % 0xffffffff, 7);
  return `${sum.toString(16).padStart(8, "0")}-4d0a-4f6e-9b3c-2a5d7e9f1c04`;
};
/** Deep enough to show how things hang together, and still to be read at a glance. */
const DEEPEST = 5;

/** `known` has values that are to stand under the same name, such as those of the body in the answer. */
type TKnown = Record<string, unknown>;

const isOf = (value: unknown, { type }: TSchema) =>
  Array.isArray(value) ? type === "array" : type === (Number.isInteger(value) ? "integer" : typeof value);

function valueOf(name: string, raw: TSchema, shapes: TShapes, known: TKnown, depth: number): unknown {
  const { schema, canBeNull } = resolved(raw, shapes);
  const kind = kindOf(schema);
  if (name in known && isOf(known[name], schema)) return known[name];
  if (schema.enum) return schema.enum[0];
  if (kind === "array") {
    if (depth >= DEEPEST) return [];
    const single = valueOf(name.replace(/s$/, ""), schema.items ?? {}, shapes, {}, depth + 1);
    return [single];
  }
  if (holds(schema)) {
    if (depth >= DEEPEST) return {};
    return Object.fromEntries(
      fieldsOf(schema, shapes).map((field) => [
        field.name,
        valueOf(field.name, schema.properties?.[field.name] ?? field.value, shapes, {}, depth + 1),
      ])
    );
  }
  // What most things are not, or not yet.
  if (canBeNull && /^(archived|closed|completed|deleted|edited|ended|hidden|resolved)_at$/.test(name)) return null;
  if (kind === "uuid") return idFor(name);
  if (kind === "string") {
    if (name.endsWith("_date")) return BY_KIND.date;
    if (name.endsWith("_at")) return BY_KIND["date-time"];
    return USUAL[name] ?? (canBeNull ? null : "text");
  }
  return BY_KIND[kind] ?? USUAL[name] ?? null;
}

/** An answer as it could look. What the body of the call says comes back in it, but no place that is to be filled in. */
export function answerExample(schema: TSchema, shapes: TShapes, body?: unknown): unknown {
  const row = rowOf(schema, shapes);
  if (row) return { results: [valueOf("", row, shapes, {}, 1)], next_cursor: null, total_count: 1 };
  const { schema: own } = resolved(schema, shapes);
  if (!holds(own)) return valueOf("", own, shapes, {}, 0);
  const known = Object.fromEntries(
    Object.entries(body ?? {}).filter(([, value]) => !PLACEHOLDER.test(JSON.stringify(value) ?? ""))
  );
  return Object.fromEntries(
    fieldsOf(own, shapes).map((field) => [
      field.name,
      valueOf(field.name, own.properties?.[field.name] ?? field.value, shapes, known, 1),
    ])
  );
}

/** The names that an example of a body has: what is required, or else one, to show how it is written. */
function asked({ properties = {}, required = [] }: TSchema): string[] {
  const names = Object.keys(properties);
  if (required.length) return names.filter((name) => required.includes(name));
  // A name in two languages is one thing.
  return names.includes("en") && names.includes("ar") ? ["en", "ar"] : names.slice(0, 1);
}

/** A body for an address that comes without an example, with a place to fill in for each ID. */
export function bodyExample(schema: TSchema, shapes: TShapes): Record<string, unknown> {
  const { schema: own } = resolved(schema, shapes);
  return Object.fromEntries(asked(own).map((name) => [name, askedValue(name, own.properties![name], shapes, 1)]));
}

function askedValue(name: string, raw: TSchema, shapes: TShapes, depth: number): unknown {
  const { schema } = resolved(raw, shapes);
  const kind = kindOf(schema);
  if (schema.default) return schema.default;
  if (kind === "uuid") return "<ID>";
  if (kind === "array")
    return depth < DEEPEST ? [askedValue(name.replace(/s$/, ""), schema.items ?? {}, shapes, depth + 1)] : [];
  if (kind === "object" && depth < DEEPEST && schema.properties)
    return Object.fromEntries(
      asked(schema).map((key) => [key, askedValue(key, schema.properties![key], shapes, depth + 1)])
    );
  return valueOf(name, schema, shapes, {}, depth) ?? "text";
}
