// SPDX-License-Identifier: AGPL-3.0-only

/** What a reader chose in the bar above a dashboard. It is in the address, so that a link opens the same view. */
export type TQuick = {
  /** One of `PERIODS`, two days as `2026-12-01..2026-12-31`, or empty for any time. */
  period: string;
  compare: boolean;
  projects: string[];
  /** Ids, and "@me" for whoever reads. */
  people: string[];
};

export const PERIODS = ["this_week", "this_month", "this_quarter", "last_30_days"] as const;
export const NO_QUICK: TQuick = { period: "", compare: false, projects: [], people: [] };

const KEYS = ["period", "compare", "project", "person"] as const;
const DAY = /^\d{4}-\d{2}-\d{2}$/;
const ID = /^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i;
const MOST = 50;

/** The two days of a period that was typed in, or null for a named one. */
export function ownDays(period: string): [string, string] | null {
  const [from, to, ...rest] = period.split("..");
  return !rest.length && DAY.test(from) && DAY.test(to ?? "") && from <= to ? [from, to] : null;
}

const isPeriod = (period: string) => PERIODS.some((known) => known === period) || !!ownDays(period);
const ids = (raw: string | null, isKnown: (id: string) => boolean) =>
  [...new Set((raw ?? "").split(",").filter(isKnown))].slice(0, MOST);

/** A link can hold anything. What is not one of our choices is left out. */
export function readQuick(params: URLSearchParams): TQuick {
  const period = params.get("period") ?? "";
  const known = isPeriod(period) ? period : "";
  return {
    period: known,
    compare: !!known && params.get("compare") === "1",
    projects: ids(params.get("project"), (id) => ID.test(id)),
    people: ids(params.get("person"), (id) => id === "@me" || ID.test(id)),
  };
}

/** The same choices as parameters: for the address of the page, and for every request about its widgets. */
export function quickParams({ period, compare, projects, people }: TQuick): Record<string, string> {
  return {
    ...(period && { period }),
    ...(period && compare && { compare: "1" }),
    ...(projects.length > 0 && { project: projects.join(",") }),
    ...(people.length > 0 && { person: people.join(",") }),
  };
}

export function writeQuick(params: URLSearchParams, quick: TQuick): URLSearchParams {
  const next = new URLSearchParams(params);
  for (const key of KEYS) next.delete(key);
  for (const [key, value] of Object.entries(quickParams(quick))) next.set(key, value);
  return next;
}

/** How many choices are active, for the button that holds them on a phone. */
export const quickCount = ({ period, projects, people }: TQuick) =>
  Number(!!period) + Number(projects.length > 0) + Number(people.length > 0);
