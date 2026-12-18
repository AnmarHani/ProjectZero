// SPDX-License-Identifier: AGPL-3.0-only

import type { TName } from "@/orgdesk/services/me.service";

/** The filter tree of the filter bar. Only the server reads it. */
export type TFilterTree = Record<string, unknown>;

export type TCardKind = "number" | "bar" | "line" | "pie" | "table" | "progress" | "text";

export type TMeasure = { fn: "count" } | { fn: "sum" | "avg" | "median" | "min" | "max"; key: string };

export type TCardSpec = {
  source?: "work_items" | "requests";
  measures?: TMeasure[];
  combine?: null | "divide" | "subtract" | "add" | "multiply";
  group_by?: null | { key: string; bucket: null | "day" | "week" | "month" | "quarter" | "year" };
  filters?: TFilterTree;
  sort?: "value_desc" | "value_asc" | "label";
  target?: number | null;
  /** Of a text card only: plain text, never HTML. */
  text?: string;
};

export type TCardLayout = { x: number; y: number; w: number; h: number };

export type TCard = {
  id: string;
  kind: TCardKind;
  title: string;
  spec: TCardSpec;
  layout: TCardLayout;
  /** Grows with every change of `kind` or `spec`. */
  version: number;
};

type TEntry = { kind: "person" | "team" | "department" | "everyone"; id: string | null; label: string };

/** A dashboard as the list has it. */
export type TDashboardRow = {
  id: string;
  name: TName;
  owner: { id: string; display_name: string } | null;
  /** Filled only for who can change the dashboard. */
  sharing: { view: TEntry[]; edit: TEntry[] };
  is_mine: boolean;
  can_edit: boolean;
  is_shared: boolean;
  owner_gone: boolean;
  updated_at: string;
  version: number;
  card_count: number;
};

export type TDashboard = Omit<TDashboardRow, "card_count"> & { filters: TFilterTree; cards: TCard[] };

/** A count is a whole number. Every other value is a decimal as text, or null for "no value". */
export type TValue = number | string | null;

/** Hours and days, or the code of a currency. */
export type TUnit = null | "hours" | "days" | (string & {});

export type TResultGroup = {
  key: string;
  label: string;
  color: string | null;
  values: TValue[];
  combined: TValue;
  empty_count: number;
};

/** What the server computed for a card, for the viewer alone. */
export type TCardResult = {
  computed_at: string;
  kind: TCardKind;
  measures: { label: string; fn: TMeasure["fn"]; unit: TUnit }[];
  combined: null | { op: NonNullable<TCardSpec["combine"]>; unit: TUnit };
  groups: TResultGroup[];
  total: { values: TValue[]; combined: TValue; empty_count: number; count: number };
  truncated: boolean;
  /** Whether items the viewer cannot open may be left out. Decided without the data. */
  scope_notice: boolean;
  /** The keys of conditions that were left out, because their field is not available. */
  ignored: string[];
  /** A problem of the card, such as a field that is gone. Then there are no numbers. */
  error: null | { code: string; message: string };
};
