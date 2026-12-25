// SPDX-License-Identifier: AGPL-3.0-only

import { addressOf, formOf, sent } from "./code";
import type { TCall } from "./code";
import { isJson } from "./model";

/** What came back. `text` is only there for what a person can read. */
export type TSaid = { status: number; isOk: boolean; milliseconds: number; file: Blob; name: string; text?: string };
/** `link` is an answer that leads to a file, which a browser does not tell a page about. */
export type TOutcome = TSaid | "unreachable" | "link";

export const isToken = (typed: string): boolean => /^pz_[\w-]+$/.test(typed);

const ENDINGS: Record<string, string> = {
  "application/json": "json",
  "application/pdf": "pdf",
  "text/csv": "csv",
  "text/html": "html",
  "text/markdown": "md",
  "image/png": "png",
  "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": "xlsx",
};

function nameOf(header: string | null, type: string): string {
  const [, given] = /filename="?([^";]+)/.exec(header ?? "") ?? [];
  return given ?? `answer.${ENDINGS[type] ?? "bin"}`;
}

const readable = (text: string, type: string) => {
  if (!isJson(type)) return text;
  try {
    return JSON.stringify(JSON.parse(text), null, 2);
  } catch {
    return text;
  }
};

/** Sends the call as a program would: with the token and without the sign-in of the person who looks at the page. The
 *  token goes nowhere but into the header, and what a browser says about a header that it does not like is not read,
 *  because some of them repeat it. */
export async function send(
  { operation, typed, body, server }: TCall,
  token: string,
  files: Record<string, File>,
  signal?: AbortSignal
): Promise<TOutcome> {
  const start = performance.now();
  try {
    const headers = new Headers([["Authorization", `Bearer ${token}`], ...sent(operation, "header", typed)]);
    let content: BodyInit | undefined;
    if (operation.body && !isJson(operation.body.type)) {
      content = new FormData();
      for (const { name, isFile, value } of formOf(operation, typed))
        content.append(name, isFile ? files[name] : value);
    } else if (body !== undefined) {
      headers.set("Content-Type", "application/json");
      content = JSON.stringify(body);
    }
    const response = await fetch(addressOf(operation, typed, server), {
      method: operation.method,
      headers,
      body: content,
      credentials: "omit",
      redirect: "manual",
      cache: "no-store",
      referrerPolicy: "no-referrer",
      signal,
    });
    if (response.type === "opaqueredirect") return "link";
    const file = await response.blob();
    const [type] = (response.headers.get("Content-Type") ?? "").split(";");
    const isText = type.startsWith("text/") || type.endsWith("json");
    return {
      status: response.status,
      isOk: response.ok,
      milliseconds: Math.round(performance.now() - start),
      file,
      name: nameOf(response.headers.get("Content-Disposition"), type),
      text: isText ? readable(await file.text(), type) : undefined,
    };
  } catch {
    return "unreachable";
  }
}
