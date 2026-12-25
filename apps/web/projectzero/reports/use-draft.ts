// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import type { TReportKind, TReportOptions, TReportStart } from "@/projectzero/services/reports.service";
import { UNSENT } from "@/projectzero/unsent";
import { startWith } from "./options";

type TDrafts = Partial<Record<TReportKind, TReportOptions>>;

const read = (place: string): TDrafts => {
  try {
    return JSON.parse(sessionStorage.getItem(place) ?? "{}") as TDrafts;
  } catch {
    return {};
  }
};

/**
 * A report being put together, one of each kind, kept in the tab until it is made. Changing the kind and leaving the
 * page lose nothing that was written.
 */
export function useDraft(
  place: string,
  start: TReportStart,
  first: TReportKind,
  titles: Record<TReportKind, string>,
  locale: string
) {
  const key = `${UNSENT}report:${place}`;
  const [kind, setKind] = useState(first);
  const [drafts, setDrafts] = useState(() => read(key));
  const options = drafts[kind] ?? startWith(kind, start, titles[kind], locale);
  const change = (part: Partial<TReportOptions>) => {
    const next = { ...drafts, [kind]: { ...options, ...part } };
    setDrafts(next);
    sessionStorage.setItem(key, JSON.stringify(next));
  };
  return { options, change, setKind, forget: () => sessionStorage.removeItem(key) };
}
