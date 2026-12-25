// SPDX-License-Identifier: AGPL-3.0-only

import type { IconGlyph } from "@makeplane/propel/components/icon";

export type TConditionLeaf = Record<string, string | boolean>;

export type TConditionTree =
  | { and: TConditionTree[] }
  | { or: TConditionTree[] }
  | { not: TConditionTree }
  | TConditionLeaf;

export type TConditionKind =
  | "option"
  | "options"
  | "person"
  | "number"
  | "money"
  | "text"
  | "long_text"
  | "date"
  | "datetime"
  | "checkbox"
  | "item"
  | "file";

export type TConditionOption = {
  id: string;
  label: string;
  color?: string;
};

export type TConditionProperty = {
  key: string;
  label: string;
  icon?: IconGlyph;
  kind: TConditionKind;
  allowEmpty?: boolean;
  options?: TConditionOption[];
  currency?: string;
};

export type TGroupOperator = "and" | "or";

/** Child indices leading through nested `and`/`or` groups (`[]` is the root). */
export type TConditionPath = number[];
