// SPDX-License-Identifier: AGPL-3.0-only

import type { TPoint } from "./series";
import type { TCardItemsQuery, TCardResult, TCardSpec, TDrillItem, TFilterTree } from "./types";

const NO_FILTERS: TFilterTree = {};

/** Turns a clicked figure, bar, point, slice or table cell into the `…/items/` request payload. */
export function drillQuery(
  point: Pick<TPoint, "key" | "isOther"> | undefined,
  empty: boolean | undefined,
  visitFilters: TFilterTree | undefined
): Omit<TCardItemsQuery, "cursor" | "per_page"> {
  const group = point && !point.isOther ? point.key : undefined;
  return {
    filters: visitFilters ?? NO_FILTERS,
    ...(group !== undefined && { group }),
    ...(empty && { empty: true }),
  };
}

/** The count already known from the card's result, before the item list answers with its own total. */
export function drillExpectedCount(
  result: TCardResult | undefined,
  point: Pick<TPoint, "key" | "isOther"> | undefined,
  empty: boolean | undefined
): number | undefined {
  if (!result) return undefined;
  if (result.comparison && (point?.key === "previous" || point?.key === "current")) {
    const total = point.key === "previous" ? result.comparison.previous.total : result.total;
    return empty ? total.empty_count : total.count;
  }
  if (empty) {
    if (point && !point.isOther) {
      return result.groups.find((group) => group.key === point.key)?.empty_count;
    }
    return result.total.empty_count;
  }
  if (point && !point.isOther) {
    if (result.kind === "calendar") return result.days?.[point.key];
    const group = result.groups.find((each) => each.key === point.key);
    if (group && result.measures[0]?.fn === "count" && typeof group.values[0] === "number") {
      return group.values[0];
    }
    return undefined;
  }
  return result.total.count;
}

/** The item's visible code, such as `IT-142` or `WEB-12`. */
export function drillItemCode(item: TDrillItem, projectIdentifier?: string | null): string {
  if (item.pz?.number) return item.pz.number;
  if (item.code) return item.code;
  const prefix = item.project_identifier ?? projectIdentifier;
  if (prefix && item.sequence_id !== undefined) return `${prefix}-${item.sequence_id}`;
  if (item.sequence_id !== undefined) return `#${item.sequence_id}`;
  return "";
}

/** Non-empty when the item is a request that opens in `ProjectZeroRequestPanel`. */
export function drillRequestNumber(item: TDrillItem, source?: TCardSpec["source"]): string | undefined {
  if (item.pz?.number) return item.pz.number;
  if (item.kind === "request" || source === "requests" || source === "pending_approvals") return item.code || undefined;
  return undefined;
}

/** Elapsed time since the approval step started, including nights and weekends. */
export function approvalWaitMinutes(since: string, now = Date.now()) {
  return Math.max(0, Math.floor((now - Date.parse(since)) / 60_000));
}
