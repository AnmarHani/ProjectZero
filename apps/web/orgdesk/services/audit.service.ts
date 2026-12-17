// SPDX-License-Identifier: AGPL-3.0-only

import type { TPersonRef } from "./people.service";
import { OdApiService } from "./od-api.service";

/** An entry with a list has one text for each part of it. */
export type TAuditValue = { key: string; label: string; value: string | string[] | null };

type TAlwaysTold = {
  id: number;
  at: string;
  action: string;
  action_label: string;
  /** The label is null for a place whose name the reader may not know. */
  place: { kind: "department" | "project"; id: string; label: string | null } | null;
  /** The number of an item, like WEB-17. Empty when the entry is about something else. */
  target_ref: string;
};
/** An entry about an item that the reader cannot open has nothing else. */
export type THiddenEntry = TAlwaysTold & { redacted: true };
export type TShownEntry = TAlwaysTold & {
  redacted: false;
  /** Null when the server did it by itself. */
  actor: TPersonRef | null;
  sentence: string;
  ip: string | null;
  reason: string;
  before: TAuditValue[] | null;
  after: TAuditValue[] | null;
  ai_assisted: boolean;
  can_open: boolean;
};
export type TAuditEntry = THiddenEntry | TShownEntry;

/** As the server takes them. `to` is the first moment that is not asked for any more. */
export type TAuditFilters = Partial<
  Record<"actor" | "action" | "target" | "place" | "from" | "to" | "ip", string | undefined>
>;

export type TAuditPage = { results: TAuditEntry[]; next_cursor: string; next_page_results: boolean };

class AuditService extends OdApiService {
  list = (filters: TAuditFilters, cursor?: string) =>
    this.call<TAuditPage>("get", "/audit/", undefined, { params: { ...filters, cursor } });
  /** The same entries as a CSV file. */
  export = (filters: TAuditFilters) => this.call<string>("get", "/audit/export/", undefined, { params: filters });
  actions = () =>
    this.call<{ results: { name: string; label: string }[] }>("get", "/audit/actions/").then(({ results }) => results);
}

export const auditService = new AuditService();
