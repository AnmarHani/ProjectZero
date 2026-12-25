// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { parseCondition } from "@/projectzero/components/condition-builder/operators";
import type { TConditionDraftValue, TOperatorId } from "@/projectzero/components/condition-builder/operators";
import {
  childrenOf,
  DEFAULT_MAX_DEPTH,
  groupKeyOf,
  isEmptyTree,
  isGroup,
  isNot,
  notChildOf,
  isLeaf,
} from "@/projectzero/components/condition-builder/tree";
import type { TConditionProperty, TConditionTree } from "@/projectzero/components/condition-builder/types";
import arDash from "@/projectzero/i18n/ar/dashboards.json";
import arFilters from "@/projectzero/i18n/ar/filters.json";
import enDash from "@/projectzero/i18n/en/dashboards.json";
import enFilters from "@/projectzero/i18n/en/filters.json";
import { LONGEST_TREE } from "./editor/spec";
import type { TFilterTree } from "./types";

/** Query parameter storing a viewer's dashboard filters for the visit so the link can be shared. */
export const VISIT_FILTER_PARAM = "f";

// Shared links can contain arbitrary JSON. Only accept the condition builder's tree shape.
function isVisitTree(value: unknown, depth = 0): value is TConditionTree {
  if (!value || typeof value !== "object" || Array.isArray(value)) return false;
  const node = value as TConditionTree;
  if (isGroup(node)) {
    return depth < DEFAULT_MAX_DEPTH && childrenOf(node).every((child) => isVisitTree(child, depth + 1));
  }
  if (isNot(node)) {
    const child = notChildOf(node);
    return !!child && isLeaf(child) && isVisitTree(child, depth);
  }
  return isLeaf(node) && Object.values(node).every((item) => typeof item === "string" || typeof item === "boolean");
}

/** Serializes a filter tree for `?f=`, or `null` when empty. */
export function encodeVisitFilters(tree: TFilterTree | null | undefined): string | null {
  if (!tree || isEmptyTree(tree as TConditionTree)) return null;
  const raw = JSON.stringify(tree);
  return raw.length > LONGEST_TREE ? null : raw;
}

/** Parses `?f=` back into a safe filter object, returning `{}` when missing, malformed, or oversized. */
export function decodeVisitFilters(raw: string | null | undefined): TFilterTree {
  if (!raw || raw.length > LONGEST_TREE) return {};
  try {
    const parsed: unknown = JSON.parse(raw);
    if (!isVisitTree(parsed)) return {};
    return parsed;
  } catch {
    return {};
  }
}

/** Combines non-empty filter trees with `and`, flattening top-level `and` groups. */
export function mergeFilterTrees(...trees: (TFilterTree | null | undefined)[]): TFilterTree {
  const parts: TFilterTree[] = [];
  for (const tree of trees) {
    if (!tree || isEmptyTree(tree as TConditionTree)) continue;
    const op = groupKeyOf(tree as TConditionTree);
    if (op === "and") {
      for (const child of childrenOf(tree as TConditionTree)) {
        if (!isEmptyTree(child)) parts.push(child as TFilterTree);
      }
    } else {
      parts.push(tree);
    }
  }
  if (parts.length === 0) return {};
  if (parts.length === 1) return parts[0];
  return { and: parts };
}

export type TFilterChip = {
  id: string;
  label: string;
  /** Index inside the root `and` group, or `null` when the tree cannot be removed chip-by-chip (e.g. root `or`). */
  rootIndex: number | null;
};

const fill = (template: string, vars: Record<string, string>) =>
  template.replace(/\{(\w+)\}/g, (match, name: string) => vars[name] ?? match);

function formatValue(
  property: TConditionProperty | undefined,
  operatorId: TOperatorId,
  value: TConditionDraftValue,
  locale: string
): string {
  const dash = locale === "ar" ? arDash : enDash;
  const flt = locale === "ar" ? arFilters : enFilters;

  if (value === null || value === undefined) return "";
  if (typeof value === "boolean") return value ? flt.yes : flt.no;
  if (Array.isArray(value)) {
    if (operatorId === "between" && value.length === 2) {
      return fill(dash.filters.range, { from: String(value[0] ?? ""), to: String(value[1] ?? "") });
    }
    const labels = value.map((item) => {
      if (item === "@me") return flt.me;
      if (item === "@my_department") return flt.my_department;
      const option = property?.options?.find((opt) => opt.id === item);
      return option ? option.label : String(item);
    });
    return labels.join(dash.filters.list_join);
  }
  if (typeof value === "object") {
    const units = { d: "day", w: "week", m: "month" };
    return new Intl.NumberFormat(locale, {
      style: "unit",
      unit: units[value.unit],
      unitDisplay: "long",
      numberingSystem: "latn",
    }).format(value.count);
  }
  if (value === "@me") return flt.me;
  if (value === "@my_department") return flt.my_department;
  const option = property?.options?.find((opt) => opt.id === value);
  return option ? option.label : String(value);
}

function formatNode(node: TConditionTree, properties: readonly TConditionProperty[], locale: string): string {
  const dash = locale === "ar" ? arDash : enDash;
  const flt = locale === "ar" ? arFilters : enFilters;
  const operators = flt.operators as Record<string, string>;

  if (isGroup(node)) {
    const op = groupKeyOf(node);
    const joiner = op === "or" ? dash.filters.or_join : dash.filters.and_join;
    return childrenOf(node)
      .map((child) => formatNode(child, properties, locale))
      .filter(Boolean)
      .join(joiner);
  }

  const parsed = parseCondition(node);
  if (!parsed) {
    if (isNot(node)) {
      const inner = notChildOf(node);
      return inner ? fill(dash.filters.not_prefix, { condition: formatNode(inner, properties, locale) }) : "";
    }
    return dash.filters.unavailable_field;
  }

  const property = properties.find((item) => item.key === parsed.propertyKey);
  if (!property) return dash.filters.unavailable_field;

  const opText = operators[parsed.operatorId] ?? parsed.operatorId;
  const valText = formatValue(property, parsed.operatorId, parsed.value, locale);
  return valText ? `${property.label} ${opText} ${valText}` : `${property.label} ${opText}`;
}

/** Turns a filter tree into display chips. Top-level `and` items become separate removable chips. */
export function conditionChips(
  tree: TFilterTree | null | undefined,
  properties: readonly TConditionProperty[],
  locale = "en"
): TFilterChip[] {
  if (!tree || isEmptyTree(tree as TConditionTree)) return [];
  const root = tree as TConditionTree;
  if (isGroup(root) && groupKeyOf(root) === "and") {
    return childrenOf(root)
      .map((child, index) => ({
        id: `chip-${index}`,
        label: formatNode(child, properties, locale),
        rootIndex: index,
      }))
      .filter((chip) => Boolean(chip.label));
  }
  const label = formatNode(root, properties, locale);
  return label ? [{ id: "chip-0", label, rootIndex: null }] : [];
}

/** Human-readable single-line summary of a filter tree (for the "Filtered" chip tooltip). */
export function describeFilters(
  tree: TFilterTree | null | undefined,
  properties: readonly TConditionProperty[],
  locale = "en"
): string {
  const dash = locale === "ar" ? arDash : enDash;
  return conditionChips(tree, properties, locale)
    .map((chip) => chip.label)
    .join(dash.filters.and_join);
}
