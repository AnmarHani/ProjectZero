// SPDX-License-Identifier: AGPL-3.0-only

import type { TProjectRow } from "@/projectzero/services/projects-overview.service";

/** From what needs somebody most to what needs nobody. `none` is a project that nothing is known of yet. */
export const HEALTHS = ["late", "at_risk", "on_track", "none"] as const;
export type THealthKey = (typeof HEALTHS)[number];
export const SORTS = ["health", "name", "progress", "ends", "budget", "manager"] as const;
export type TSort = (typeof SORTS)[number];

/** What the page shows. It stands in the address, so a view is an address that was given a name. */
export type TQuery = {
  words: string;
  health: THealthKey[];
  manager: string;
  client: string;
  sort: TSort;
  isReversed: boolean;
};

export const NO_QUERY: TQuery = { words: "", health: [], manager: "", client: "", sort: "health", isReversed: false };

export function readQuery(params: URLSearchParams): TQuery {
  const sort = params.get("sort") ?? "";
  const health = (params.get("health") ?? "").split(",");
  return {
    words: (params.get("q") ?? "").slice(0, 200),
    health: HEALTHS.filter((each) => health.includes(each)),
    manager: params.get("manager") ?? "",
    client: params.get("client") ?? "",
    sort: SORTS.find((each) => each === sort.replace("-", "")) ?? "health",
    isReversed: sort.startsWith("-"),
  };
}

/** Only what differs from the page as it opens, always in the same order, so that two views can be compared. */
export function writeQuery({ words, health, manager, client, sort, isReversed }: TQuery): string {
  const params = new URLSearchParams();
  if (words) params.set("q", words);
  if (health.length) params.set("health", HEALTHS.filter((each) => health.includes(each)).join(","));
  if (manager) params.set("manager", manager);
  if (client) params.set("client", client);
  if (sort !== "health" || isReversed) params.set("sort", (isReversed ? "-" : "") + sort);
  return params.toString();
}

export const healthOf = (row: TProjectRow): THealthKey => row.health.status ?? "none";

export function matches(row: TProjectRow, { words, manager, client }: TQuery): boolean {
  const wanted = words.trim().toLocaleLowerCase();
  if (wanted && !`${row.identifier} ${row.name}`.toLocaleLowerCase().includes(wanted)) return false;
  if (manager && row.manager?.id !== manager) return false;
  return !client || row.clients.some(({ id }) => id === client);
}

const share = (row: TProjectRow) => (row.total ? row.done / row.total : null);
const VALUES: Record<TSort, (row: TProjectRow) => string | number | null> = {
  health: (row) => HEALTHS.indexOf(healthOf(row)),
  name: (row) => row.name,
  progress: share,
  ends: (row) => row.ends,
  budget: (row) => row.money?.share ?? null,
  manager: (row) => row.manager?.name ?? null,
};

/** The rows of the page in their order. One without the value stands last, whichever way the others go. */
export function shownRows(rows: TProjectRow[], query: TQuery, locale: string): TProjectRow[] {
  const words = new Intl.Collator(locale, { numeric: true, sensitivity: "base" });
  const value = VALUES[query.sort];
  const way = query.isReversed ? -1 : 1;
  const shown = rows.filter(
    (row) => matches(row, query) && (!query.health.length || query.health.includes(healthOf(row)))
  );
  shown.sort((first, second) => {
    const [a, b] = [value(first), value(second)];
    if (a === null || b === null) return a === b ? words.compare(first.name, second.name) : a === null ? 1 : -1;
    const order = typeof a === "number" && typeof b === "number" ? a - b : words.compare(String(a), String(b));
    return order * way || words.compare(first.name, second.name);
  });
  return shown;
}

/** Everybody who manages one of the projects, or every client of one, by name. */
export function choicesOf(rows: TProjectRow[], kind: "manager" | "clients", locale: string) {
  const byId = new Map<string, string>();
  for (const row of rows)
    for (const each of kind === "manager" ? [row.manager] : row.clients) if (each) byId.set(each.id, each.name);
  const choices = Array.from(byId, ([id, name]) => ({ id, name }));
  choices.sort((first, second) => first.name.localeCompare(second.name, locale));
  return choices;
}
