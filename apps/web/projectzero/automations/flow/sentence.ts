// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

// What a step says about itself, with its real settings: "Assign to Omar and 2 more".

import { parseCondition } from "../../components/condition-builder/operators";
import { childrenOf, isGroup } from "../../components/condition-builder/tree";
import type { TConditionTree } from "../../components/condition-builder/types";
import ENGLISH from "../../i18n/en/flow.json";
import type { Field, Graph, Kind, Step } from "../model";
import { isShown, valueOf, type Kinds } from "./graph";
import { hasValue, isRole, onlyValue, partsOf, sourceOf, type Path, type Value } from "./values";

export type Translate = (key: string, values?: Record<string, unknown>) => string;
/** The names of what settings point at. Each gives nothing for what the reader may not see or what is gone. */
export type Names = {
  person: (id: string) => string | undefined;
  project: (id: string) => string | undefined;
  /** A project, folder or department. */
  place: (id: string) => string | undefined;
  /** An ID, or `group:<group>`. */
  status: (id: string) => string | undefined;
  field: (key: string) => string | undefined;
  type: (id: string) => string | undefined;
  /** An option of a custom field. */
  option: (key: string, id: string) => string | undefined;
  connection: (id: string) => string | undefined;
};
export type Speaker = { graph: Graph; kinds: Kinds; names: Names; t: Translate; locale: string };

/** A value stands out from the words. A gap is a setting that is still missing. */
export type Piece = { type: "word" | "value" | "gap"; text: string };

const MARK = "\u2063";
const LONGEST = 80;
const PREFIX = "customproperty_";
const PRIORITIES = new Set(["urgent", "high", "medium", "low", "none"]);

type Said = Record<string, unknown>;
const isRecord = (value: unknown): value is Said => !!value && typeof value === "object" && !Array.isArray(value);
const isEmpty = (value: unknown) =>
  value === null ||
  value === undefined ||
  (typeof value === "string" && !value.trim()) ||
  (Array.isArray(value) && !value.length) ||
  (isRecord(value) && !Object.keys(value).length);
const shortened = (text: string) => {
  const line = text.replace(/\s+/g, " ").trim();
  return line.length > LONGEST ? line.slice(0, LONGEST - 1).trimEnd() + "…" : line;
};

/** The name of a part of some data, such as `due_date`. What nobody named keeps its own name. */
export const partName = (key: string, { t, names }: Pick<Speaker, "t" | "names">) =>
  Object.hasOwn(ENGLISH.value, key)
    ? t(`pz-flow:value.${key}`)
    : (names.field(PREFIX + key) ?? (/^[0-9a-f-]{36}$/.test(key) ? t("pz-flow:missing") : key.replaceAll("_", " ")));

/** "Task › Title" for `trigger.task.title`. */
export function valueName({ path, raw }: Pick<Value, "path" | "raw">, step: Step, speaker: Speaker): string {
  if (!path) return raw.slice(2, -2).trim();
  const { step: source, rest } = sourceOf(speaker.graph, speaker.kinds, step.id, path);
  const inputs = source?.params.inputs;
  const asked = Array.isArray(inputs) ? (inputs as { key: string; label?: string }[]) : [];
  const words = rest.flatMap((part, i) => {
    if (typeof part === "number") return [String(part + 1)];
    // The person filled in "First day", and this is all a reader needs to know.
    if (part === "inputs" && rest.length > 1) return [];
    if (rest[i - 1] === "inputs") return [asked.find(({ key }) => key === part)?.label || part];
    return [partName(part, speaker)];
  });
  if (!words.length) return source ? stepName(source, speaker.kinds) : speaker.t("pz-flow:value.item");
  return words.slice(-2).join(" › ");
}

export const stepName = (step: Step, kinds: Kinds) => step.name || kinds.get(step.kind)?.label || step.kind;
/** What tells a step from others of its kind: its own name, or all that it does. */
export const titleOf = (step: Step, speaker: Speaker) =>
  step.name || plain(sentence(step, speaker.kinds.get(step.kind), speaker));

/** A text as it reads with the names of the inserted values. */
export const textWithNames = (text: string, step: Step, speaker: Speaker) =>
  partsOf(text)
    .map((part) => (part.type === "text" ? part.text : valueName(part, step, speaker)))
    .join("");

/** What a branch is for, as a person reads it: "High", where the step looks at a priority. */
export const caseName = (is: string, step: Step, t: Speaker["t"]) =>
  PRIORITIES.has(is) && /\bpriority\b/.test(String(step.params.value)) ? t(`pz-filters:priority.${is}`) : is;

export function listed(names: string[], { t, locale }: Pick<Speaker, "t" | "locale">) {
  if (names.length > 2) return t("pz-flow:and_more", { first: names[0], n: names.length - 1 });
  return new Intl.ListFormat(locale, { type: "conjunction" }).format(names);
}

const day = (value: string, locale: string) =>
  /^\d{4}-\d{2}-\d{2}/.test(value)
    ? new Intl.DateTimeFormat(locale, {
        day: "numeric",
        month: "short",
        year: "numeric",
        numberingSystem: "latn",
      }).format(new Date(`${value.slice(0, 10)}T00:00:00`))
    : value;

/** "3 days after Task › Due date" */
function dateName(value: unknown, step: Step, speaker: Speaker): string {
  const { t, locale } = speaker;
  if (isRecord(value)) {
    const relative = String(value.relative ?? "");
    const days = Number(/^in:(\d+):d$/.exec(relative)?.[1] ?? 0);
    return t("pz-flow:date.later", { n: days });
  }
  const only = onlyValue(value);
  if (!only) return day(String(value), locale);
  const shift = readShift(only);
  if (!shift) return valueName(only, step, speaker);
  if (only.path?.[0] === "today")
    return t(`pz-flow:date.${shift.workdays ? "later_workdays" : "later"}`, { n: shift.n });
  const n = Math.abs(shift.n);
  const about = { n, value: valueName(only, step, speaker) };
  const side = shift.n < 0 ? "before" : "after";
  return t(`pz-flow:date.${side}${shift.workdays ? "_workdays" : ""}`, about);
}

/** `| add_days: 3` as numbers. Null when other changes follow the value too. */
export function readShift({ filters }: Pick<Value, "filters">) {
  const found = /^\|\s*add_(workdays|days)\s*:\s*(-?\d+)$/.exec(filters);
  return found && { n: Number(found[2]), workdays: found[1] === "workdays" };
}

function peopleNames(value: unknown, field: Pick<Field, "key">, step: Step, speaker: Speaker) {
  const entries = Array.isArray(value) ? value : [value];
  return entries.map((entry) => {
    if (isRecord(entry)) return speaker.names.person(String(entry.person)) ?? speaker.t("pz-flow:missing");
    const text = String(entry);
    if (isRole(text)) return speaker.t(`pz-flow:people.${text}`);
    return hasValue(text) ? textWithNames(text, step, speaker) : text;
  });
}

const statusName = (value: string, { names, t }: Speaker) => names.status(value) ?? t("pz-flow:missing");

export const fieldName = (key: string, field: Field | undefined, { names, t }: Pick<Speaker, "names" | "t">) =>
  field?.options.find(({ value }) => value === key)?.label ?? names.field(key) ?? t("pz-flow:missing");

/** What a task's field is set to, or compared with. */
function fieldValue(key: string, value: unknown, step: Step, speaker: Speaker): string {
  const { t, names, locale } = speaker;
  if (isEmpty(value)) return t("pz-flow:nothing");
  if (isRecord(value) || key === "start_date" || key === "target_date") return dateName(value, step, speaker);
  if (hasValue(value)) return textWithNames(value, step, speaker);
  if (typeof value === "boolean") return t(value ? "pz-filters:yes" : "pz-filters:no");
  if (Array.isArray(value))
    return listed(
      value.map((each) => fieldValue(key, each, step, speaker)),
      speaker
    );
  const text = String(value);
  if (key === "priority" && PRIORITIES.has(text)) return t(`pz-filters:priority.${text}`);
  const known = names.option(key, text) ?? names.person(text) ?? names.status(text);
  if (known) return known;
  if (/^[0-9a-f]{8}-[0-9a-f-]{27}$/.test(text)) return t("pz-flow:missing");
  return day(text, locale);
}

function conditionsText(tree: TConditionTree, step: Step, speaker: Speaker): string {
  const { t, names } = speaker;
  const leaves = (node: TConditionTree): TConditionTree[] =>
    isGroup(node) ? childrenOf(node).flatMap(leaves) : [node];
  const all = leaves(tree);
  const read = all.map((leaf) => {
    const condition = parseCondition(leaf);
    if (!condition) return t("pz-flow:condition");
    const { propertyKey: key, operatorId, value } = condition;
    const property =
      names.field(key) ?? (Object.hasOwn(ENGLISH.value, key) ? t(`pz-flow:value.${key}`) : t("pz-flow:missing"));
    const operator = t(`pz-filters:operators.${operatorId}`);
    const isUnary = value === undefined || value === null || value === true || operatorId.startsWith("rel_");
    return [property, operator, isUnary ? "" : fieldValue(key, value, step, speaker)].filter(Boolean).join(" ");
  });
  return all.length > 1 ? t("pz-flow:and_more_conditions", { first: read[0], n: all.length - 1 }) : (read[0] ?? "");
}

function compareText(value: Said, step: Step, speaker: Speaker): string {
  const { t } = speaker;
  const rows = Object.values(value).find(Array.isArray) as
    | { left?: unknown; op?: string; right?: unknown }[]
    | undefined;
  const [first] = rows ?? [];
  if (!first || isEmpty(first.left)) return "";
  const side = (part: unknown) =>
    Array.isArray(part)
      ? listed(part.map(String), speaker)
      : shortened(textWithNames(String(part ?? ""), step, speaker));
  const text = [side(first.left), t(`pz-flow:op.${first.op ?? "is"}`), side(first.right)].filter(Boolean).join(" ");
  return rows!.length > 1 ? t("pz-flow:and_more_conditions", { first: text, n: rows!.length - 1 }) : text;
}

export function repeatText(value: unknown, { t, locale }: Pick<Speaker, "t" | "locale">): string {
  if (!isRecord(value)) return "";
  const { every, step: n = 1, time = "", weekdays, day: date, workdays_only: workdays } = value;
  const days = (Array.isArray(weekdays) ? weekdays : []).map((each) =>
    // Monday, 1 January 2024, is day 0.
    new Intl.DateTimeFormat(locale, { weekday: "long" }).format(new Date(2024, 0, 1 + Number(each)))
  );
  const text = t(`pz-flow:repeat.${String(every)}`, {
    n: Number(n),
    time: clock(String(time), locale),
    days: days.length ? new Intl.ListFormat(locale, { type: "conjunction" }).format(days) : "",
    day: Number(date) === 31 ? "last" : String(date ?? 1),
  });
  return workdays ? t("pz-flow:repeat.workdays", { repeat: text }) : text;
}

export function clock(time: string, locale: string) {
  const [hours, minutes] = time.split(":").map(Number);
  if (!Number.isFinite(hours) || !Number.isFinite(minutes)) return time;
  return new Intl.DateTimeFormat(locale, { hour: "numeric", minute: "2-digit", numberingSystem: "latn" }).format(
    new Date(2024, 0, 1, hours, minutes)
  );
}

/** A setting in a few words, or nothing while it is empty. */
export function said(value: unknown, field: Field, step: Step, speaker: Speaker): string {
  if (isEmpty(value)) return "";
  const { t, names, locale } = speaker;
  const only = field.type === "date" ? null : onlyValue(value);
  if (only) return valueName(only, step, speaker);
  switch (field.type) {
    case "text":
    case "long_text":
    case "url":
      return shortened(textWithNames(String(value), step, speaker));
    case "number":
      return new Intl.NumberFormat(locale, { numberingSystem: "latn" }).format(Number(value));
    case "switch":
      return t(value ? "pz-filters:yes" : "pz-filters:no");
    case "choice":
    case "choices": {
      const label = (each: unknown) =>
        field.options.find((option) => option.value === each)?.label ??
        (field.source === "types" ? names.type(String(each)) : undefined) ??
        t("pz-flow:missing");
      return Array.isArray(value) ? listed(value.map(label), speaker) : label(value);
    }
    case "people":
      return listed(peopleNames(value, field, step, speaker), speaker);
    case "project":
      return names.project(String(value)) ?? t("pz-flow:missing");
    case "where": {
      const ids = isRecord(value) ? Object.values(value).flatMap((each) => (Array.isArray(each) ? each : [])) : [];
      return listed(
        ids.map((id) => names.place(String(id)) ?? t("pz-flow:missing")),
        speaker
      );
    }
    case "status":
      return statusName(String(value), speaker);
    case "statuses":
      return listed(
        (value as unknown[]).map((each) => statusName(String(each), speaker)),
        speaker
      );
    case "field":
      return fieldName(String(value), field, speaker);
    case "changes": {
      const rows = (value as { key?: string }[]).filter(({ key }) => key);
      return listed(
        rows.map(({ key }) => fieldName(key!, field, speaker)),
        speaker
      );
    }
    case "labels":
      return listed(
        (Array.isArray(value) ? value : [value]).map((each) => textWithNames(String(each), step, speaker)),
        speaker
      );
    case "conditions":
      return conditionsText(value as TConditionTree, step, speaker);
    case "compare":
      return compareText(value as Said, step, speaker);
    case "rows":
      return listed(
        (value as Said[]).flatMap((row) => (isEmpty(row.name) ? [] : [String(row.name)])),
        speaker
      );
    case "inputs":
      return listed(
        (value as Said[]).flatMap(({ label }) => (isEmpty(label) ? [] : [String(label)])),
        speaker
      );
    case "answers":
      return t("pz-flow:answers.count", { n: Object.keys(value as Said).length });
    case "codes":
    case "cases":
      return listed(
        (value as Said[]).flatMap(({ is }) =>
          isEmpty(is) ? [] : [textWithNames(caseName(String(is), step, t), step, speaker)]
        ),
        speaker
      );
    case "repeat":
      return repeatText(value, speaker);
    case "duration": {
      const { amount, unit } = value as { amount?: unknown; unit?: string };
      if (isEmpty(amount)) return "";
      if (hasValue(amount)) return `${textWithNames(amount, step, speaker)} ${t(`pz-flow:unit.${unit}`, { n: 2 })}`;
      return t(`pz-flow:duration.${unit}`, { n: Number(amount) });
    }
    case "date":
      return dateName(value, step, speaker);
    case "time":
      return clock(String(value), locale);
    case "connection":
      return names.connection(String(value)) ?? t("pz-flow:missing");
    case "item":
      return textWithNames(String(isRecord(value) ? (value.code ?? "") : value), step, speaker);
    case "json":
    case "code":
      return shortened(typeof value === "string" ? textWithNames(value, step, speaker) : JSON.stringify(value));
    case "file":
      return isRecord(value) ? String(value.name ?? "") : textWithNames(String(value), step, speaker);
  }
}

/** What a sentence needs beside the settings themselves. */
function extras(step: Step, kind: Kind, speaker: Speaker): { values: Said; parts: Record<string, string> } {
  const field = (key: string) => kind.fields.find((each) => each.key === key);
  const value = (key: string) => (field(key) ? valueOf(step, field(key)!) : undefined);
  const values: Said = {
    about: value("about") ?? "",
    mode: value("mode") ?? "",
    outcome: value("outcome") ?? "",
    need: value("need") ?? "",
    days_number: Math.abs(Number(value("days") ?? 0)),
    side: Number(value("days") ?? 0) === 0 ? "on" : Number(value("days")) < 0 ? "before" : "after",
  };
  const parts: Record<string, string> = {};
  if (typeof value("hour") === "number") parts.clock = clock(`${String(value("hour"))}:00`, speaker.locale);
  const changes = value("changes");
  if (Array.isArray(changes) && changes.length === 1 && (changes[0] as Said).key) {
    const { key, value: to } = changes[0] as { key: string; value: unknown };
    values.changes_number = "one";
    parts.change_key = fieldName(key, field("changes"), speaker);
    parts.change_value = shortened(fieldValue(key, to, step, speaker));
  } else values.changes_number = "more";
  return { values, parts };
}

/** The sentence of a step. `requiredOnly`: gaps show only for what must be there. */
export function sentence(step: Step, kind: Kind | undefined, speaker: Speaker): Piece[] {
  const { t } = speaker;
  if (!kind) return [{ type: "word", text: t("pz-flow:unknown_step") }];
  const fields = kind.fields.filter((field) => isShown(field, step.params, kind.fields));
  const parts = new Map<string, Piece>();
  const flags: Said = {};
  for (const field of kind.fields) {
    const text = fields.includes(field) ? said(valueOf(step, field), field, step, speaker) : "";
    flags[`has_${field.key}`] = text ? "yes" : "no";
    const gap = field.type === "people" ? t("pz-flow:whom") : (field.label ?? field.key);
    parts.set(field.key, text ? { type: "value", text } : { type: "gap", text: gap });
  }
  if (!Object.hasOwn(ENGLISH.say, step.kind)) {
    const first = fields.find((field) => field.required || flags[`has_${field.key}`] === "yes");
    const label: Piece = { type: "word", text: kind.label };
    return first ? [{ ...label, text: `${kind.label}: ` }, parts.get(first.key)!] : [label];
  }
  const more = extras(step, kind, speaker);
  for (const [key, text] of Object.entries(more.parts)) parts.set(key, { type: "value", text });
  const marks = Object.fromEntries([...parts.keys()].map((key) => [key, `${MARK}${key}${MARK}`]));
  return t(`pz-flow:say.${step.kind}`, { ...flags, ...marks, ...more.values })
    .split(MARK)
    .flatMap((piece, i): Piece[] => {
      if (i % 2) return [parts.get(piece) ?? { type: "word", text: piece }];
      return piece ? [{ type: "word", text: piece }] : [];
    });
}

export const plain = (pieces: Piece[]) => pieces.map(({ text }) => text).join("");

/** The task or request that a step is about, when it is not the one that the automation started with. */
export function aboutOther(step: Step, kind: Kind | undefined, speaker: Speaker): string {
  const field = kind?.fields.find(({ key, type }) => key === "item" && type === "item");
  if (!field || !isShown(field, step.params, kind!.fields)) return "";
  const path: Path | null | undefined = onlyValue(valueOf(step, field))?.path;
  const isUsual = path?.length === 3 && path[0] === "trigger" && path[2] === "id";
  if (isUsual) return "";
  if (path?.at(-1) === "id") {
    const { step: source } = sourceOf(speaker.graph, speaker.kinds, step.id, path);
    if (path[0] === "loop") return speaker.t("pz-flow:about_entry");
    if (source) return speaker.t("pz-flow:about_step", { step: stepName(source, speaker.kinds) });
  }
  const text = said(valueOf(step, field), field, step, speaker);
  return text && speaker.t("pz-flow:about", { item: text });
}
