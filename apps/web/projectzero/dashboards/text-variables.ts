// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { label } from "@/projectzero/i18n/label";
import { LONGEST_TEXT } from "./editor/spec";
import { formatValue, NONE } from "./series";
import type { TCard, TCardResult, TDashboard, TFilterTree } from "./types";

const UUID = String.raw`[\da-fA-F]{8}(?:-[\da-fA-F]{4}){3}-[\da-fA-F]{12}`;
const VARIABLE = new RegExp(
  String.raw`(?<!\{)\{\{(dashboard|today|viewer|widget:${UUID}|doc:${UUID}:${UUID})\}\}(?!\})`,
  "g"
);
const PAGE_PATH = new RegExp(`^/([^/]+)/projects/(${UUID})/pages/(${UUID})/?$`);

export type TDocumentReference = { projectId: string; pageId: string };

export function documentVariable(input: string, origin: string, workspaceSlug: string) {
  try {
    const url = new URL(input.trim(), origin);
    const matched = PAGE_PATH.exec(url.pathname);
    if (url.origin !== origin || url.username || url.password || !matched || matched[1] !== workspaceSlug) return null;
    return `doc:${matched[2]}:${matched[3]}`.toLowerCase();
  } catch {
    return null;
  }
}

export type TWidgetReference = {
  dashboardId: string;
  card: TCard;
  savedFilters: TFilterTree;
  visitFilters?: TFilterTree;
};

type TTextPart = string | { value: string } | TWidgetReference | TDocumentReference;

type TContext = {
  dashboard: Pick<TDashboard, "id" | "cards" | "filters" | "name">;
  cardId: string;
  visitFilters?: TFilterTree;
  viewer?: string;
  today: Date;
  timeZone?: string;
  locale: string;
};

export function insertVariable(text: string, name: string, start: number, end: number) {
  const token = `{{${name}}}`;
  const next = text.slice(0, start) + token + text.slice(end);
  return next.length > LONGEST_TEXT ? null : { text: next, caret: start + token.length };
}

export function dataWidgets(cards: TCard[], cardId: string) {
  // A data widget being changed into text must not offer its own previous value.
  return cards.filter(
    ({ id, kind }) =>
      id !== cardId && kind !== "text" && kind !== "group" && kind !== "calendar" && kind !== "task_list"
  );
}

/** Only the saved template is scanned. Names and other substituted text cannot introduce references. */
export function textParts(text: string, context: TContext): TTextPart[] {
  const { dashboard, cardId, visitFilters, viewer, today, timeZone, locale } = context;
  const cards = dataWidgets(dashboard.cards, cardId);
  const parts: TTextPart[] = [];
  let start = 0;
  for (const match of text.matchAll(VARIABLE)) {
    if (match.index > start) parts.push(text.slice(start, match.index));
    start = match.index + match[0].length;
    const key = match[1];
    if (key === "dashboard") parts.push({ value: label(dashboard.name, locale) || NONE });
    else if (key === "viewer") parts.push({ value: viewer || NONE });
    else if (key === "today") {
      const date = new Intl.DateTimeFormat(locale, {
        day: "numeric",
        month: "short",
        year: "numeric",
        numberingSystem: "latn",
        calendar: "gregory",
        timeZone,
      });
      parts.push({ value: date.format(today) });
    } else if (key.startsWith("doc:")) {
      const [, projectId, pageId] = key.toLowerCase().split(":");
      parts.push({ projectId, pageId });
    } else {
      const widgetId = key.slice("widget:".length).toLowerCase();
      const card = cards.find(({ id }) => id === widgetId);
      parts.push(card ? { card, dashboardId: dashboard.id, savedFilters: dashboard.filters, visitFilters } : NONE);
    }
  }
  if (start < text.length) parts.push(text.slice(start));
  return parts;
}

export function widgetTotal(result: TCardResult | undefined, locale: string): string {
  if (!result || result.error) return NONE;
  if (result.combined) return formatValue(result.total.combined, result.combined.unit, locale);
  return formatValue(result.total.values[0], result.measures[0]?.unit ?? null, locale);
}
