/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

export const units = ["day", "working day", "week", "month", "year"] as const;
export type PickerValue = {
  anchor: string;
  n: number;
  unit: (typeof units)[number];
  direction: "before" | "after";
  dayOff: "keep" | "next" | "previous";
};

export const startRule: PickerValue = { anchor: "START", n: 0, unit: "day", direction: "after", dayOff: "keep" };

export function toRule({ anchor, n, unit, direction, dayOff }: PickerValue) {
  const inner =
    n === 0
      ? anchor
      : anchor + " " + (direction === "before" ? "-" : "+") + " " + n + " " + unit + (n === 1 ? "" : "s");
  return dayOff === "keep" ? inner : "ONWORKDAY(" + inner + ', "' + dayOff + '")';
}

/** Only the editable subset. The server checks and evaluates every rule, including the rest of the dialect. */
export function fromRule(text: string): PickerValue | null {
  const wrapped = /^ONWORKDAY\(([^()]+), "(next|previous)"\)$/.exec(text);
  const inside = wrapped?.[1] ?? text;
  const match =
    /^(START|TODAY|\{\{(?:[a-z][a-z0-9_]{0,29}|#[1-9]\d*\.(?:start|due)|cycle[1-9]\d*\.(?:start|end))\}\})(?: ([-+]) ([1-9]\d{0,5})(?: (working day|day|week|month|year)(s?))?)?$/.exec(
      inside
    );
  if (!match || (match[4] && (Number(match[3]) === 1) === Boolean(match[5]))) return null;
  return {
    anchor: match[1],
    direction: match[2] === "-" ? "before" : "after",
    n: Number(match[3] ?? 0),
    unit: (match[4] ?? "day") as PickerValue["unit"],
    dayOff: (wrapped?.[2] ?? "keep") as PickerValue["dayOff"],
  };
}

export function dayCount(input: string) {
  const value = input.trim().replace(/[٠-٩۰-۹]/g, (digit) => String(digit.charCodeAt(0) % 16));
  return /^\d{1,6}$/.test(value) ? Number(value) : null;
}
