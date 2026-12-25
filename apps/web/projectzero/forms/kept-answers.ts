// SPDX-License-Identifier: AGPL-3.0-only

import { isGiven } from "./rules";
import type { TItem, TOption, TValue, TValues } from "./types";

/* A form that is half filled in, kept in the browser until it is sent. That of an anonymous form is kept by its tab
   alone, so that nobody finds it who uses the same computer later. */

export type TKept = { version: number; at: number; values: TValues; names: Record<string, string> };

const DAY = 24 * 60 * 60 * 1000;
const placeOf = (isAnonymous: boolean) => (isAnonymous ? window.sessionStorage : window.localStorage);
const nameOf = (key: string) => `pz-form-${key}`;

const isOf = (options: TOption[] | undefined, ids: string[]) =>
  ids.every((id) => options?.some((one) => one.id === id));

/** Whether an answer from before still fits a question that may have been changed since. */
function fits(item: TItem, value: TValue): boolean {
  switch (item.type) {
    case "choice":
    case "dropdown":
    case "choices": {
      const chosen = Array.isArray(value) ? value : [value];
      return chosen.every((one) => (typeof one === "string" ? isOf(item.options, [one]) : !!item.other));
    }
    case "ranking":
      return Array.isArray(value) && isOf(item.options, value as string[]);
    case "table":
      return Object.entries(value).every(
        ([row, chosen]) =>
          isOf(item.rows, [row]) && isOf(item.columns, [chosen].flat()) && Array.isArray(chosen) === !!item.several
      );
    case "yes_no":
      return typeof value === "boolean";
    case "number":
    case "scale":
    case "stars":
      return typeof value === "number";
    case "file":
      return Array.isArray(value);
    default:
      return typeof value === "string";
  }
}

export const fitting = (items: TItem[], values: TValues): TValues =>
  Object.fromEntries(
    items.flatMap((item) => {
      const value = values[item.id];
      return isGiven(value) && fits(item, value) ? [[item.id, value]] : [];
    })
  );

export function readKept(key: string, isAnonymous: boolean, items: TItem[]): TKept | undefined {
  try {
    const kept = JSON.parse(placeOf(isAnonymous).getItem(nameOf(key)) ?? "null") as TKept | null;
    if (!kept) return undefined;
    // The server lets go of files that were never sent.
    const isOld = Date.now() - kept.at > DAY / 2;
    const values = fitting(isOld ? items.filter(({ type }) => type !== "file") : items, kept.values);
    return Object.keys(values).length ? { ...kept, values } : undefined;
  } catch {
    return undefined;
  }
}

export function keep(key: string, isAnonymous: boolean, kept: Omit<TKept, "at"> | null) {
  try {
    if (kept && Object.values(kept.values).some(isGiven))
      placeOf(isAnonymous).setItem(nameOf(key), JSON.stringify({ ...kept, at: Date.now() }));
    else placeOf(isAnonymous).removeItem(nameOf(key));
  } catch {
    // A browser that keeps nothing still lets one answer.
  }
}
