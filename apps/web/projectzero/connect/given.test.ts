// SPDX-License-Identifier: AGPL-3.0-only

import assert from "node:assert/strict";
import { createRequire } from "node:module";
import { test } from "node:test";
import texts from "@/projectzero/i18n/en/connect.json";
import type { TArea } from "@/projectzero/tokens/types";
import { givenText } from "./given";

// Use the same ICU formatter that the app's translation package owns.
const ICU = createRequire(import.meta.resolve("@plane/i18n"))("i18next-icu").default;
const formatter = new ICU();
formatter.init();
const offered: TArea[] = [
  { area: "work", name: "Work items", about: "", levels: ["read", "write"] },
  { area: "docs", name: "Docs", about: "", levels: ["read", "write"] },
  { area: "requests", name: "Requests", about: "", levels: ["read", "write"] },
  { area: "audit", name: "Audit log", about: "", levels: ["read"] },
];
const t = (key: string, values: Record<string, unknown> = {}): string => {
  if (key === "pz-tokens:comma") return ", ";
  const text = (texts.given as Record<string, string>)[key.replace("pz-connect:given.", "")]!;
  return formatter.parse(text, values, "en", "connect", key);
};
const said = (areas: Record<string, "read" | "write">, more: object = {}) =>
  givenText({ areas, places: null, until: "Jan 23, 2027", ...more }, offered, t);
const reading = { work: "read", docs: "read", requests: "read", audit: "read" } as const;

test("the line says what may be read and what may be changed", () => {
  assert.equal(said(reading), "Reads everything, everywhere, until Jan 23, 2027.");
  assert.equal(said({ ...reading, docs: "write" }), "Reads everything, changes Docs, everywhere, until Jan 23, 2027.");
  assert.equal(said({ docs: "write" }), "Reads and changes Docs, everywhere, until Jan 23, 2027.");
  assert.equal(
    said({ work: "write", docs: "write", requests: "write", audit: "read" }),
    "Reads and changes everything, everywhere, until Jan 23, 2027."
  );
  assert.equal(said({ work: "read", docs: "read", audit: "read" }), "Reads 3 areas, everywhere, until Jan 23, 2027.");
});

test("the line says where and until when", () => {
  const places = [{ project: "a" }, { department: "b" }];
  assert.equal(said({ docs: "read" }, { places }), "Reads Docs, in 2 chosen places, until Jan 23, 2027.");
  assert.equal(said({ docs: "read" }, { until: null }), "Reads Docs, everywhere, without an end.");
});
