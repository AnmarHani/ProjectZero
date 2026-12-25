// SPDX-License-Identifier: AGPL-3.0-only

import type {
  TReportGroup,
  TReportKind,
  TReportOptions,
  TReportSection,
  TReportStart,
} from "@/projectzero/services/reports.service";

export const KINDS = ["plan", "progress"] as const satisfies readonly TReportKind[];
export const SECTIONS: Record<TReportKind, readonly TReportSection[]> = {
  plan: ["summary", "milestones", "timeline", "tasks"],
  progress: ["status", "done", "next", "risks", "milestones", "cards", "budget"],
};
export const COLUMNS = ["status", "priority", "start", "due"] as const;
export const GROUPS: readonly TReportGroup[] = ["module", "cycle", "status", "none"];
export const FIELD_PREFIX = "customproperty_";
export const MOST_COLUMNS = 8;
export const MOST_CARDS = 12;
const DAY = 86_400_000;

const shifted = (day: string, days: number) => new Date(Date.parse(day) + days * DAY).toISOString().slice(0, 10);

export type TPeriod = "two_weeks" | "this_month" | "last_month";
export const PERIODS: readonly TPeriod[] = ["two_weeks", "this_month", "last_month"];

/** The first and the last day. A period that is still running ends today. */
export function periodOf(period: TPeriod, today: string): { from: string; to: string } {
  const month = today.slice(0, 8);
  if (period === "two_weeks") return { from: shifted(today, -13), to: today };
  if (period === "this_month") return { from: `${month}01`, to: today };
  const to = shifted(`${month}01`, -1);
  return { from: `${to.slice(0, 8)}01`, to };
}

/** A progress report goes on where the last one ended, if that was before today. */
const nextPeriod = (last: TReportOptions | undefined, today: string) =>
  last?.to && last.to < today ? { from: shifted(last.to, 1), to: today } : periodOf("this_month", today);

/**
 * What the window opens with: how the last report of this kind was made, with new days and without its words, because
 * they were about another day. Without a last one, everything that says something without being chosen first.
 */
export function startWith(kind: TReportKind, start: TReportStart, title: string, locale: string) {
  const { today } = start;
  const last = start.last[kind];
  const days = kind === "progress" ? nextPeriod(last, today) : { from: null, to: null };
  const first: TReportOptions = {
    kind,
    title,
    locale: locale === "ar" ? "ar" : "en",
    size: "A4",
    orientation: "portrait",
    ...days,
    client: start.clients.length === 1 ? start.clients[0].id : null,
    sections: SECTIONS[kind].filter((section) => section !== "cards" && section !== "budget"),
    columns: ["status", "start", "due"],
    group: start.phases.module ? "module" : start.phases.cycle ? "cycle" : "none",
    cards: [],
    status_text: "",
    risks_text: "",
    people: false,
    money: false,
    estimates: false,
  };
  if (!last) return first;
  const client = start.clients.some(({ id }) => id === last.client) ? last.client : null;
  return { ...first, ...last, ...days, client, status_text: "", risks_text: "" };
}

/** The sections in the order of the report, then those that are left out in their usual order. */
export const inOrder = ({ kind, sections }: Pick<TReportOptions, "kind" | "sections">): TReportSection[] => [
  ...sections,
  ...SECTIONS[kind].filter((section) => !sections.includes(section)),
];

/** Switched on again, a section goes back to its usual place among the others. */
export function toggled({ kind, sections }: Pick<TReportOptions, "kind" | "sections">, section: TReportSection) {
  if (sections.includes(section)) return sections.filter((each) => each !== section);
  const usual = SECTIONS[kind];
  const after = sections.findIndex((each) => usual.indexOf(each) > usual.indexOf(section));
  return after < 0 ? [...sections, section] : [...sections.slice(0, after), section, ...sections.slice(after)];
}

export type TProblem = "title" | "sections" | "days" | "cards";

/** The first thing that keeps the report from being made. */
export function problemOf(options: TReportOptions): TProblem | null {
  if (!options.title.trim()) return "title";
  if (options.sections.length === 0) return "sections";
  if (options.from && options.to && options.from > options.to) return "days";
  if (options.sections.length === 1 && options.sections[0] === "cards" && options.cards.length === 0) return "cards";
  return null;
}
