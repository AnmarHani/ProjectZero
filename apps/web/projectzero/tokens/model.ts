// SPDX-License-Identifier: AGPL-3.0-only

import { getDate, renderFormattedPayloadDate } from "@plane/utils";
import type { TNode, TTree } from "@/projectzero/services/place.service";
import type { TAccountAccess, TArea, TAreas, TLevel, TNamedPlace, TToken, TTokenPlace } from "./types";

const DAY = 24 * 60 * 60 * 1000;
const DAYS = [7, 30, 90, 365];
const USUAL = 90;

/** A number of days, a day of one's own choice, or no end. */
export type TEndChoice = `${number}` | "day" | "never";

/** With a longest lifetime in the organization, that one is offered and nothing beyond it. */
export function endChoices(longest: number | null): TEndChoice[] {
  const days = longest ? [...DAYS.filter((each) => each < longest), longest] : DAYS;
  return [...days.map((each): TEndChoice => `${each}`), "day", ...(longest ? [] : ["never" as const])];
}

export const usualEnd = (longest: number | null): TEndChoice => `${longest ? Math.min(longest, USUAL) : USUAL}`;

const later = (days: number, now: Date) => new Date(now.getTime() + days * DAY);

/** The first and the last day that can be chosen, as `2026-01-31`. */
export const endDays = (longest: number | null, now = new Date()) => ({
  min: renderFormattedPayloadDate(later(1, now)),
  max: longest ? renderFormattedPayloadDate(later(longest, now)) : undefined,
});

/** When a token stops: null for never, and undefined while no day is chosen. A chosen day ends at the present time of
 *  day, so that the last one offered is not longer than what is allowed. */
export function endOf(choice: TEndChoice, day: string, now = new Date()): string | null | undefined {
  if (choice === "never") return null;
  if (choice !== "day") return later(Number(choice), now).toISOString();
  const chosen = getDate(day);
  chosen?.setHours(now.getHours(), now.getMinutes(), now.getSeconds());
  return chosen?.toISOString();
}

/** One more area, another level, or the area away. */
export function withLevel(areas: TAreas, area: string, level: TLevel | undefined): TAreas {
  const { [area]: _, ...others } = areas;
  return level ? { ...others, [area]: level } : others;
}

const highest = ({ levels }: TArea, level: TLevel) => (levels.includes(level) ? level : "read");

/** Every area with this level, as far as it has it. */
export const allAreas = (offered: TArea[], level: TLevel): TAreas =>
  Object.fromEntries(offered.map((each) => [each.area, highest(each, level)]));

export const hasAll = (areas: TAreas, offered: TArea[], level: TLevel): boolean =>
  offered.length > 0 &&
  offered.every((each) => areas[each.area] === highest(each, level) || areas[each.area] === "write");

/** A service account has no personal tasks, notices or preferences. */
export const areasFor = (offered: TArea[], isServiceAccount: boolean | undefined): TArea[] =>
  isServiceAccount ? offered.filter(({ area }) => area !== "personal") : offered;

/** `about` is the department that a project is in. */
export type TPlaceChoice = { key: string; label: string; kind: "project" | "department"; about?: string };

export const keyOfPlace = (place: TTokenPlace | TNamedPlace): string => {
  if ("kind" in place) return `${place.kind}:${place.id}`;
  const [[kind, id]] = Object.entries(place);
  return `${kind}:${id}`;
};
export const placeOfKey = (key: string): TTokenPlace => {
  const [kind, id] = key.split(":");
  return { [kind]: id } as TTokenPlace;
};

/** Departments, projects and lists that a token can be limited to, in the order of the sidebar. For a service account,
 *  `access` leaves those in which it has a role. */
export function placeChoices(tree: TTree, access?: TAccountAccess[]): TPlaceChoice[] {
  const given = access && new Set(access.map(({ place }) => `${place.kind}:${place.id ?? ""}`));
  const has = (kind: string, id: string) => !given || given.has(`${kind}:${id}`);
  const isEverywhere = has("organization", "");
  const projectsIn = (nodes: TNode[], isInside: boolean, about?: string): TPlaceChoice[] =>
    nodes.flatMap(({ kind, id, label, children }) => {
      if (kind === "type") return [];
      // To the server, a list is a project.
      const isOpen = isInside || has(kind === "list" ? "project" : kind, id);
      if (kind === "folder") return projectsIn(children ?? [], isOpen, about);
      return isOpen ? [{ key: `project:${id}`, label, kind: "project" as const, about }] : [];
    });
  const inDepartments = tree.departments.flatMap(({ id, label, children }): TPlaceChoice[] => {
    const isOpen = isEverywhere || has("department", id);
    const projects = projectsIn(children, isOpen, label);
    return isOpen ? [{ key: `department:${id}`, label, kind: "department" }, ...projects] : projects;
  });
  return [...inDepartments, ...projectsIn(tree.projects, isEverywhere)];
}

const UNUSED_DAYS = 90;
export const WHOSE = ["all", "people", "accounts"] as const;
export const STATES = ["all", "live", "paused", "ended", "endless", "unused"] as const;
export type TTokenFilter = { query: string; whose: (typeof WHOSE)[number]; state: (typeof STATES)[number] };

/** Not used for a long time, and old enough that it could have been. */
const isUnused = ({ last_used_at, made_at }: TToken, now: Date) =>
  now.getTime() - new Date(last_used_at ?? made_at).getTime() > UNUSED_DAYS * DAY;

export function filtered(tokens: TToken[], { query, whose, state }: TTokenFilter, now = new Date()): TToken[] {
  const text = query.trim().toLowerCase();
  const fits = (token: TToken) => {
    if (state === "all") return true;
    if (state === "endless") return token.expires_at === null;
    return state === "unused" ? isUnused(token, now) : token.state === state;
  };
  return tokens.filter(
    (token) =>
      (whose === "all" || !!token.service_account === (whose === "accounts")) &&
      fits(token) &&
      `${token.name} ${token.person.display_name}`.toLowerCase().includes(text)
  );
}

/** Whether the token stops within a week. */
export const isEndingSoon = ({ expires_at, state }: TToken, now = new Date()): boolean =>
  state !== "ended" && !!expires_at && new Date(expires_at).getTime() - now.getTime() < 7 * DAY;
