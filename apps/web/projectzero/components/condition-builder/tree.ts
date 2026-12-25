// SPDX-License-Identifier: AGPL-3.0-only

import type { TConditionLeaf, TConditionPath, TConditionProperty, TConditionTree, TGroupOperator } from "./types";

export const DEFAULT_MAX_DEPTH = 3;

const SIMPLE_LOOKUPS = new Set(["exact", "in", "range"]);
const GROUP_KEYS = new Set(["and", "or"]);
const LOGICAL_KEYS = new Set(["and", "or", "not"]);

const isRecord = (value: unknown): value is Record<string, unknown> =>
  value !== null && typeof value === "object" && !Array.isArray(value);

const operatorKeyOf = (node: unknown): "and" | "or" | "not" | null => {
  if (!isRecord(node)) return null;
  const keys = Object.keys(node);
  if (keys.length !== 1) return null;
  const lower = keys[0].toLowerCase();
  return LOGICAL_KEYS.has(lower) ? (lower as "and" | "or" | "not") : null;
};

const rawValueAt = (node: TConditionTree, key: "and" | "or" | "not"): unknown => {
  const actual = Object.keys(node).find((k) => k.toLowerCase() === key);
  return actual ? (node as Record<string, unknown>)[actual] : undefined;
};

export function isGroup(node: TConditionTree): node is { and: TConditionTree[] } | { or: TConditionTree[] } {
  const op = operatorKeyOf(node);
  return op !== null && GROUP_KEYS.has(op) && Array.isArray(rawValueAt(node, op));
}

export function isNot(node: TConditionTree): node is { not: TConditionTree } {
  return operatorKeyOf(node) === "not" && isRecord(rawValueAt(node, "not"));
}

export function isLeaf(node: TConditionTree): node is TConditionLeaf {
  return isRecord(node) && operatorKeyOf(node) === null;
}

export function isEmptyTree(node: TConditionTree | undefined | null): boolean {
  return !node || !isRecord(node) || Object.keys(node).length === 0;
}

export function groupKeyOf(node: TConditionTree): TGroupOperator | null {
  const op = operatorKeyOf(node);
  return op === "and" || op === "or" ? op : null;
}

export function childrenOf(node: TConditionTree): TConditionTree[] {
  const op = groupKeyOf(node);
  if (!op) return [];
  const raw = rawValueAt(node, op);
  return Array.isArray(raw) ? (raw as TConditionTree[]) : [];
}

export function notChildOf(node: TConditionTree): TConditionTree | null {
  if (!isNot(node)) return null;
  return rawValueAt(node, "not") as TConditionTree;
}

export function propertyKeyOf(conditionKey: string): string {
  const splitAt = conditionKey.lastIndexOf("__");
  return splitAt > 0 && splitAt < conditionKey.length - 2 ? conditionKey.slice(0, splitAt) : conditionKey;
}

export function lookupOf(conditionKey: string): string {
  const splitAt = conditionKey.lastIndexOf("__");
  return splitAt > 0 && splitAt < conditionKey.length - 2 ? conditionKey.slice(splitAt + 2) : "exact";
}

export function makeGroup(op: TGroupOperator, children: TConditionTree[]): TConditionTree {
  return op === "and" ? { and: children } : { or: children };
}

/** Ensures the root is an `and`/`or` group for editing in the condition builder. */
export function asRootGroup(
  tree: TConditionTree | undefined | null
): { and: TConditionTree[] } | { or: TConditionTree[] } {
  if (!tree || isEmptyTree(tree)) return { and: [] };
  const op = groupKeyOf(tree);
  if (op) return makeGroup(op, childrenOf(tree)) as { and: TConditionTree[] } | { or: TConditionTree[] };
  return { and: [tree] };
}

const hasDynamicToken = (value: unknown): boolean => {
  if (typeof value !== "string") return false;
  return value.split(",").some((part) => part.trim().startsWith("@"));
};

const isSimpleLeaf = (node: TConditionTree): boolean => {
  if (!isLeaf(node)) return false;
  const entries = Object.entries(node);
  if (entries.length !== 1) return false;
  const [key, value] = entries[0];
  const splitAt = key.lastIndexOf("__");
  if (splitAt <= 0 || splitAt === key.length - 2) return false;
  const lookup = key.slice(splitAt + 2);
  if (!SIMPLE_LOOKUPS.has(lookup)) return false;
  return !hasDynamicToken(value);
};

/**
 * True when Plane's filter chips can draw the tree: empty, one simple leaf, or one lowercase `and`
 * group of simple leaves using only `exact`, `in`, or `range` and no `@` dynamic token.
 */
export function isSimple(tree: TConditionTree | undefined | null): boolean {
  if (!tree || isEmptyTree(tree)) return true;
  if (!isRecord(tree)) return false;
  const keys = Object.keys(tree);
  if (keys.length === 1 && keys[0] === "and") {
    const children = (tree as { and: unknown }).and;
    return (
      Array.isArray(children) && children.every((child) => isRecord(child) && isSimpleLeaf(child as TConditionTree))
    );
  }
  if (keys.length === 1 && LOGICAL_KEYS.has(keys[0].toLowerCase())) return false;
  return isSimpleLeaf(tree);
}

/** Total number of leaf conditions in the tree. */
export function count(tree: TConditionTree | undefined | null): number {
  if (!tree || isEmptyTree(tree)) return 0;
  if (isGroup(tree)) return childrenOf(tree).reduce((sum, child) => sum + count(child), 0);
  const inner = notChildOf(tree);
  if (inner) return count(inner);
  return isLeaf(tree) ? Object.keys(tree).length : 0;
}

/** Nesting depth of `and`/`or` groups (`0` for empty or leaf, `1` for root group, `3` for max panel depth). */
export function depth(tree: TConditionTree | undefined | null): number {
  if (!tree || isEmptyTree(tree)) return 0;
  if (isGroup(tree)) {
    const children = childrenOf(tree);
    return 1 + children.reduce((max, child) => Math.max(max, depth(child)), 0);
  }
  const inner = notChildOf(tree);
  if (inner) return depth(inner);
  return 0;
}

function addAt(current: TConditionTree, path: TConditionPath, node: TConditionTree): TConditionTree {
  if (path.length === 0) {
    if (isEmptyTree(current)) return isGroup(node) ? node : { and: [node] };
    const op = groupKeyOf(current);
    if (op) return makeGroup(op, [...childrenOf(current), node]);
    return { and: [current, node] };
  }
  const op = groupKeyOf(current);
  if (!op) return current;
  const [index, ...rest] = path;
  const children = childrenOf(current);
  if (index < 0 || index >= children.length) return current;
  return makeGroup(
    op,
    children.map((child, i) => (i === index ? addAt(child, rest, node) : child))
  );
}

/** Adds `node` into the group at `path`. Refuses edits that push group depth beyond `maxDepth`. */
export function add(
  tree: TConditionTree,
  path: TConditionPath,
  node: TConditionTree,
  maxDepth: number = DEFAULT_MAX_DEPTH
): TConditionTree {
  const next = addAt(tree, path, node);
  if (depth(next) > maxDepth && depth(next) > depth(tree)) return tree;
  return next;
}

function removeAt(current: TConditionTree, path: TConditionPath): TConditionTree | null {
  if (path.length === 0) return null;
  const op = groupKeyOf(current);
  if (!op) return current;
  const [index, ...rest] = path;
  const children = childrenOf(current);
  if (index < 0 || index >= children.length) return current;
  const nextChildren: TConditionTree[] = [];
  for (let i = 0; i < children.length; i++) {
    if (i !== index) {
      nextChildren.push(children[i]);
      continue;
    }
    if (rest.length === 0) continue;
    const updated = removeAt(children[i], rest);
    if (updated !== null) nextChildren.push(updated);
  }
  if (nextChildren.length === 0) return null;
  return makeGroup(op, nextChildren);
}

/** Removes the node at `path`, dropping any nested group left empty. */
export function remove(tree: TConditionTree, path: TConditionPath): TConditionTree {
  return removeAt(tree, path) ?? {};
}

function replaceAt(current: TConditionTree, path: TConditionPath, node: TConditionTree): TConditionTree {
  if (path.length === 0) return node;
  const op = groupKeyOf(current);
  if (!op) return current;
  const [index, ...rest] = path;
  const children = childrenOf(current);
  if (index < 0 || index >= children.length) return current;
  return makeGroup(
    op,
    children.map((child, i) => (i === index ? replaceAt(child, rest, node) : child))
  );
}

/** Replaces the node at `path`. Refuses edits that push group depth beyond `maxDepth`. */
export function replace(
  tree: TConditionTree,
  path: TConditionPath,
  node: TConditionTree,
  maxDepth: number = DEFAULT_MAX_DEPTH
): TConditionTree {
  const next = replaceAt(tree, path, node);
  if (depth(next) > maxDepth && depth(next) > depth(tree)) return tree;
  return next;
}

/** Wraps the node at `path` inside a new group (`or` by default). Refuses exceeding `maxDepth`. */
export function wrapInGroup(
  tree: TConditionTree,
  path: TConditionPath,
  operator: TGroupOperator = "or",
  maxDepth: number = DEFAULT_MAX_DEPTH
): TConditionTree {
  const target = getAt(tree, path);
  if (!target || isEmptyTree(target)) return tree;
  const wrapped = makeGroup(operator, [target]);
  return replace(tree, path, wrapped, maxDepth);
}

/** Switches the group at `path` between `and` and `or`. */
export function toggleGroup(tree: TConditionTree, path: TConditionPath): TConditionTree {
  const target = getAt(tree, path);
  if (!target) return tree;
  const op = groupKeyOf(target);
  if (!op) return tree;
  const nextOp: TGroupOperator = op === "and" ? "or" : "and";
  return replaceAt(tree, path, makeGroup(nextOp, childrenOf(target)));
}

export function getAt(tree: TConditionTree, path: TConditionPath): TConditionTree | undefined {
  let current: TConditionTree | undefined = tree;
  for (const index of path) {
    if (!current || !isGroup(current)) return undefined;
    current = childrenOf(current)[index];
  }
  return current;
}

/** Property keys referenced in `tree` that are not present in `properties`. */
export function unavailableKeys(
  tree: TConditionTree | undefined | null,
  properties: Pick<TConditionProperty, "key">[]
): string[] {
  if (!tree || isEmptyTree(tree)) return [];
  const available = new Set(properties.map((property) => property.key));
  const missing: string[] = [];
  const seen = new Set<string>();

  const walk = (node: TConditionTree) => {
    if (isEmptyTree(node)) return;
    if (isGroup(node)) {
      for (const child of childrenOf(node)) walk(child);
      return;
    }
    const inner = notChildOf(node);
    if (inner) {
      walk(inner);
      return;
    }
    if (isLeaf(node)) {
      for (const key of Object.keys(node)) {
        const propertyKey = propertyKeyOf(key);
        if (!available.has(propertyKey) && !seen.has(propertyKey)) {
          seen.add(propertyKey);
          missing.push(propertyKey);
        }
      }
    }
  };

  walk(tree);
  return missing;
}

function stripKeys(node: TConditionTree, blocked: ReadonlySet<string>): TConditionTree | null {
  if (isEmptyTree(node)) return null;
  if (isGroup(node)) {
    const op = groupKeyOf(node)!;
    const kept = childrenOf(node)
      .map((child) => stripKeys(child, blocked))
      .filter((child): child is TConditionTree => child !== null);
    if (kept.length === 0) return null;
    return kept.length === 1 ? kept[0] : makeGroup(op, kept);
  }
  const inner = notChildOf(node);
  if (inner) {
    const kept = stripKeys(inner, blocked);
    return kept === null ? null : { not: kept };
  }
  if (isLeaf(node)) {
    const kept: TConditionLeaf = {};
    for (const [key, value] of Object.entries(node)) {
      if (!blocked.has(propertyKeyOf(key))) kept[key] = value;
    }
    return Object.keys(kept).length > 0 ? kept : null;
  }
  return null;
}

/** Removes conditions whose property key is in `keys`, dropping empty groups and unwrapping single-child ones. */
export function withoutKeys(tree: TConditionTree | undefined | null, keys: Iterable<string>): TConditionTree {
  if (!tree || isEmptyTree(tree)) return {};
  const blocked = keys instanceof Set ? keys : new Set(keys);
  if (blocked.size === 0) return tree;
  return stripKeys(tree, blocked) ?? {};
}

function normalizeNode(node: TConditionTree): TConditionTree | null {
  if (isEmptyTree(node)) return null;
  if (isGroup(node)) {
    const op = groupKeyOf(node)!;
    const children = childrenOf(node)
      .map((child) => normalizeNode(child))
      .filter((child): child is TConditionTree => child !== null);
    if (children.length === 0) return null;
    if (children.length === 1) return children[0];
    return makeGroup(op, children);
  }
  const inner = notChildOf(node);
  if (inner) {
    const normalized = normalizeNode(inner);
    if (normalized === null) return null;
    const doubleInner = notChildOf(normalized);
    return doubleInner ? doubleInner : { not: normalized };
  }
  return node;
}

/** Removes empty groups, collapses groups with one child, and simplifies double negation without changing meaning. */
export function normalize(tree: TConditionTree | undefined | null): TConditionTree {
  if (!tree || isEmptyTree(tree)) return {};
  return normalizeNode(tree) ?? {};
}
