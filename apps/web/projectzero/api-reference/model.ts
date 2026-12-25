// SPDX-License-Identifier: AGPL-3.0-only

import { groupBy, partition, sortBy } from "lodash-es";
import type { TDocument, TLanguage, TMethod, TOperation, TParameter } from "./types";

export const BASE = "/api/v1";
const JSON_TYPE = "application/json";
const METHODS = ["get", "post", "put", "patch", "delete"] as const;

const last = (ref: string) => ref.slice(ref.lastIndexOf("/") + 1);

/** Every address with every method, in the order of the document. */
export function operationsOf({ paths, components }: TDocument): TOperation[] {
  return Object.entries(paths).flatMap(([path, methods]) =>
    METHODS.flatMap((method) => {
      const raw = methods[method];
      if (!raw) return [];
      const { parameters = [], requestBody, responses, ...rest } = raw;
      const [type, content] = Object.entries(requestBody?.content ?? {})[0] ?? [];
      return [
        {
          ...rest,
          id: raw.operationId,
          method: method.toUpperCase() as TMethod,
          path,
          parameters: parameters.map(
            (each): TParameter => ("$ref" in each ? components.parameters[last(each.$ref)] : each)
          ),
          body: content && {
            type: type!,
            isRequired: !!requestBody!.required,
            schema: content.schema ?? {},
            example: content.example,
          },
          answers: Object.entries(responses).flatMap(([status, answer]) => {
            if ("$ref" in answer) return [];
            const [kind, said] = Object.entries(answer.content ?? {})[0] ?? [];
            return [{ status, type: kind, schema: said?.schema }];
          }),
        },
      ];
    })
  );
}

export const isJson = (type: string | undefined) => type === JSON_TYPE;

/** Whether a call changes something. Some of those that send a body only read. */
export const changes = ({ method, "x-areas": areas }: TOperation): boolean =>
  method !== "GET" && Object.values(areas).includes("write");

export const summaryOf = (operation: TOperation, language: TLanguage): string =>
  language === "ar" ? operation["x-summary-ar"] : operation.summary;

export const aboutOf = (
  item: { description?: string; "x-description-ar"?: string },
  language: TLanguage
): string | undefined => (language === "ar" ? item["x-description-ar"] : undefined) ?? item.description;

/** The names of the areas, which are the names of the groups too. */
export const areaNames = ({ tags }: TDocument, language: TLanguage): Record<string, string> =>
  Object.fromEntries(tags.map((tag) => [tag.name, language === "ar" ? tag["x-name-ar"] : tag["x-name"]]));

const NAMED = /\{[^}]+\}/g;
/** Below these, the second part of a path says what it is about. */
const WIDE = new Set(["projects", "me", "settings"]);

/** The beginning of a path that addresses about the same thing share. */
function subjectOf(path: string): string {
  const parts = path.split("/").slice(1);
  if (!WIDE.has(parts[0])) return `/${parts[0]}`;
  const end = parts.findIndex((part, at) => at > 0 && !part.startsWith("{"));
  return `/${parts.slice(0, end < 0 ? 1 : end + 1).join("/")}`;
}

/** `subject` is empty for the operations that stand alone. */
export type TSection = { subject: string; operations: TOperation[] };
/** `area` is empty for what every token may do. */
export type TGroup = { area: string; count: number; sections: TSection[] };

/** What is about the same thing together, the largest first, because that is what the area is mostly used for. */
function sectionsOf(operations: TOperation[]): TSection[] {
  const sections = Object.entries(groupBy(operations, ({ path }) => subjectOf(path))).map(([subject, inside]) => ({
    subject,
    operations: inside,
  }));
  const [several, single] = partition(sections, ({ operations: { length } }) => length > 1);
  const alone = { subject: "", operations: single.flatMap((each) => each.operations) };
  return [...sortBy(several, ({ operations: { length } }) => -length), ...(single.length ? [alone] : [])];
}

/** The operations by the area that they need first, and within it by what they are about. */
export function groupsOf({ tags }: TDocument, operations: TOperation[]): TGroup[] {
  const byArea = groupBy(operations, ({ tags: [first = ""] }) => first);
  return ["", ...tags.map(({ name }) => name)]
    .filter((area) => byArea[area])
    .map((area) => ({ area, count: byArea[area].length, sections: sectionsOf(byArea[area]) }));
}

/** The path as somebody wrote it down, without the server in front of it and what was asked behind it. */
const bare = (address: string) =>
  address
    .replace(/^https?:\/\/[^/]+/, "")
    .replace(BASE, "")
    .replace(/[?#].*$/, "")
    .replace(/(.)\/$/, "$1");

const escaped = (text: string) => text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const patterns = new Map<string, RegExp>();
function patternOf(path: string): RegExp {
  let pattern = patterns.get(path);
  if (!pattern) {
    pattern = new RegExp(`^${path.split(NAMED).map(escaped).join("[^/]+")}$`);
    patterns.set(path, pattern);
  }
  return pattern;
}

/** The operations behind an address that has real IDs in it, or the names from the reference. */
export function atAddress(operations: TOperation[], address: string): TOperation[] {
  const path = bare(address);
  // An address without an ID in the place of one, such as `/files/check`, comes before `/files/{file_id}`.
  const exact = operations.filter((each) => each.path === path);
  return exact.length ? exact : operations.filter((each) => patternOf(each.path).test(path));
}

/** What a text such as `GET /projects` means. */
export function mentioned(operations: TOperation[], text: string): TOperation | undefined {
  const [, method, address] = /^(GET|POST|PUT|PATCH|DELETE) (\/\S+)$/.exec(text.trim()) ?? [];
  return address ? atAddress(operations, address).find((each) => each.method === method) : undefined;
}

/** The list in which the value of a part of the path is found. */
export function listFor(operations: TOperation[], path: string, name: string): TOperation | undefined {
  const [before, ...behind] = path.split(`/{${name}}`);
  return behind.length ? operations.find((each) => each.method === "GET" && each.path === before) : undefined;
}

/** What can go wrong with this call, the likeliest reasons to look into first. */
export function refusalsOf(operation: TOperation): string[] {
  const { parameters, body, path, "x-areas": areas, "x-limited": isLimited } = operation;
  return [
    (body || parameters.some((each) => each.in !== "path")) && "wrong",
    Object.keys(areas).length > 0 && "area_not_given",
    !isLimited && "closed_to_limited",
    path.includes("{") && "not_found",
    changes(operation) && "conflict",
    body && !isJson(body.type) && "too_large",
    "token",
    "too_many",
  ].filter((each): each is string => !!each);
}
