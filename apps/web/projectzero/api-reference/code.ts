// SPDX-License-Identifier: AGPL-3.0-only

import { BASE, isJson } from "./model";
import type { TOperation } from "./types";

export const CODES = ["curl", "python", "javascript"] as const;
export type TCode = (typeof CODES)[number];

/** Where a program finds its token. Code that is copied never has the token itself in it. */
const VARIABLE = "PROJECTZERO_TOKEN";

/** What somebody typed. A field that is empty is left out of the call. */
export type TTyped = Record<string, string>;

const missing = (name: string) => `<${name}>`;

/** The path with what was typed in the place of each name. */
export const pathOf = ({ path }: TOperation, typed: TTyped, blank = missing): string =>
  path.replace(/\{([^}]+)\}/g, (_, name: string) => (typed[name] ? encodeURIComponent(typed[name]) : blank(name)));

type TPair = [name: string, value: string];

/** Those of the parameters at one place that are sent, with a sign in place of one that has to be and is empty. */
export const sent = ({ parameters }: TOperation, place: "query" | "header", typed: TTyped): TPair[] =>
  parameters
    .filter((each) => each.in === place && (typed[each.name] || each.required))
    .map(({ name }) => [name, typed[name] || missing(name)]);

export function addressOf(operation: TOperation, typed: TTyped, server: string): string {
  const query = sent(operation, "query", typed).map((pair) => pair.map(encodeURIComponent).join("="));
  return `${server}${BASE}${pathOf(operation, typed)}${query.length ? `?${query.join("&")}` : ""}`;
}

/** The parts of a form with files: a file by its name, anything else as it was typed. */
export function formOf({ body }: TOperation, typed: TTyped): { name: string; isFile: boolean; value: string }[] {
  const { properties = {}, required = [] } = body?.schema ?? {};
  return Object.entries(properties).flatMap(([name, { format }]) => {
    const isFile = format === "binary";
    if (!typed[name] && !required.includes(name)) return [];
    return [{ name, isFile, value: typed[name] || (isFile ? "file" : missing(name)) }];
  });
}

const inQuotes = (text: string) => `'${text.replaceAll("'", `'\\''`)}'`;
const indented = (text: string, by: number) => text.replaceAll("\n", `\n${" ".repeat(by)}`);

/** A value as Python writes it. */
export function python(value: unknown, by = 0): string {
  if (value === null || value === undefined) return "None";
  if (typeof value === "boolean") return value ? "True" : "False";
  if (typeof value !== "object") return JSON.stringify(value);
  const rows = Array.isArray(value)
    ? value.map((each) => python(each, by + 4))
    : Object.entries(value).map(([name, each]) => `${JSON.stringify(name)}: ${python(each, by + 4)}`);
  const [open, close] = Array.isArray(value) ? "[]" : "{}";
  if (rows.length === 0) return open + close;
  const space = " ".repeat(by);
  return `${open}\n${rows.map((row) => `${space}    ${row},\n`).join("")}${space}${close}`;
}

export type TCall = {
  operation: TOperation;
  typed: TTyped;
  /** The body, unless it is a form with files. */
  body?: unknown;
  server: string;
};

const answerOf = ({ answers }: TOperation) => {
  if (answers.some(({ status }) => status === "302")) return "link";
  const [{ type } = { type: undefined }] = answers;
  if (!type) return "nothing";
  return isJson(type) ? "json" : "file";
};

function asCurl({ operation, typed, body, server }: TCall): string {
  const { method } = operation;
  const answer = answerOf(operation);
  const lines = [
    `-H "Authorization: Bearer $${VARIABLE}"`,
    ...sent(operation, "header", typed).map((pair) => `-H ${inQuotes(pair.join(": "))}`),
  ];
  if (body !== undefined)
    lines.push(`-H 'Content-Type: application/json'`, `-d ${inQuotes(JSON.stringify(body, null, 2))}`);
  if (operation.body && !isJson(operation.body.type))
    lines.push(
      ...formOf(operation, typed).map(
        ({ name, isFile, value }) => `-F ${inQuotes(`${name}=${isFile ? "@" : ""}${value}`)}`
      )
    );
  if (answer === "file") lines.push("-o answer");
  if (answer === "nothing") lines.push(String.raw`-w '%{http_code}\n'`);
  const address = inQuotes(addressOf(operation, typed, server));
  const call = (start: string) => [`${start} ${address}`, ...lines].join(" \\\n  ");
  if (answer !== "link") return call(method === "GET" ? "curl" : `curl -X ${method}`);
  // The storage takes a link only without the token.
  return `link=$(${call("curl -s -o /dev/null -w '%{redirect_url}'")})\ncurl -o answer "$link"`;
}

function asPython({ operation, typed, body, server }: TCall): string {
  const query = sent(operation, "query", typed);
  const form = operation.body && !isJson(operation.body.type) ? formOf(operation, typed) : [];
  const texts = form.filter(({ isFile }) => !isFile).map(({ name, value }) => [name, value]);
  const files = form
    .filter(({ isFile }) => isFile)
    .map(({ name, value }) => `${JSON.stringify(name)}: open(${JSON.stringify(value)}, "rb")`);
  const headers = [
    `"Authorization": f"Bearer {os.environ['${VARIABLE}']}"`,
    ...sent(operation, "header", typed).map(([name, value]) => `${JSON.stringify(name)}: ${JSON.stringify(value)}`),
  ];
  const answer = answerOf(operation);
  const given = [
    JSON.stringify(`${server}${BASE}${pathOf(operation, typed)}`),
    query.length && `params=${python(Object.fromEntries(query), 4)}`,
    headers.length > 1 ? `headers={\n        ${headers.join(",\n        ")},\n    }` : `headers={${headers[0]}}`,
    body !== undefined && `json=${python(body, 4)}`,
    texts.length && `data=${python(Object.fromEntries(texts), 4)}`,
    files.length && `files={${files.join(", ")}}`,
    answer === "link" && "allow_redirects=False",
    "timeout=30",
  ].filter(Boolean);
  const then = {
    json: ["print(response.json())"],
    nothing: ["print(response.status_code)"],
    file: ['with open("answer", "wb") as file:', "    file.write(response.content)"],
    link: [
      "# The storage takes a link only without the token.",
      'file = requests.get(response.headers["Location"], timeout=30)',
      'with open("answer", "wb") as target:',
      "    target.write(file.content)",
    ],
  }[answer];
  return [
    "import os",
    "",
    "import requests",
    "",
    `response = requests.${operation.method.toLowerCase()}(`,
    ...given.map((line) => `    ${line},`),
    ")",
    "response.raise_for_status()",
    ...then,
  ].join("\n");
}

function asJavaScript({ operation, typed, body, server }: TCall): string {
  const { method } = operation;
  const answer = answerOf(operation);
  const form = operation.body && !isJson(operation.body.type) ? formOf(operation, typed) : [];
  const headers = [
    `Authorization: \`Bearer \${process.env.${VARIABLE}}\``,
    body !== undefined && '"Content-Type": "application/json"',
    ...sent(operation, "header", typed).map(([name, value]) => `${JSON.stringify(name)}: ${JSON.stringify(value)}`),
  ].filter(Boolean);
  const options = [
    method !== "GET" && `method: ${JSON.stringify(method)}`,
    headers.length > 1 ? `headers: {\n    ${headers.join(",\n    ")},\n  }` : `headers: { ${headers[0]} }`,
    body !== undefined && `body: JSON.stringify(${indented(JSON.stringify(body, null, 2), 2)})`,
    form.length > 0 && "body: form",
    answer === "link" && 'redirect: "manual"',
  ].filter(Boolean);
  const isFile = answer === "file" || answer === "link";
  const imports = [form.some((each) => each.isFile) && "openAsBlob", isFile && "writeFileSync"].filter(Boolean);
  const fields = form.map(({ name, isFile: isIt, value }) => {
    const text = JSON.stringify(value);
    return `form.append(${JSON.stringify(name)}, ${isIt ? `await openAsBlob(${text}), ${text}` : text});`;
  });
  const then = {
    json: ["console.log(await response.json());"],
    nothing: ["console.log(response.status);"],
    file: ['writeFileSync("answer", Buffer.from(await response.arrayBuffer()));'],
    link: [
      "// The storage takes a link only without the token.",
      'const file = await fetch(response.headers.get("location"));',
      'writeFileSync("answer", Buffer.from(await file.arrayBuffer()));',
    ],
  }[answer];
  return [
    ...(imports.length ? [`import { ${imports.join(", ")} } from "node:fs";`, ""] : []),
    ...(form.length ? ["const form = new FormData();", ...fields, ""] : []),
    `const response = await fetch(${JSON.stringify(addressOf(operation, typed, server))}, {`,
    ...options.map((line) => `  ${line},`),
    "});",
    answer === "link"
      ? "if (response.status >= 400) throw new Error(await response.text());"
      : "if (!response.ok) throw new Error(await response.text());",
    ...then,
  ].join("\n");
}

const WRITERS: Record<TCode, (call: TCall) => string> = { curl: asCurl, python: asPython, javascript: asJavaScript };

/** A call as code that can be run as it is, once the token stands in the environment. */
export const codeOf = (code: TCode, call: TCall): string => WRITERS[code](call);
