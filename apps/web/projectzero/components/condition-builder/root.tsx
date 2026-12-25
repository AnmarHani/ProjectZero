// SPDX-License-Identifier: AGPL-3.0-only

import { useCallback, useEffect, useRef, useState } from "react";
import { isEqual } from "lodash-es";
import { useTranslation } from "@plane/i18n";
import type { TDraftCondition } from "./condition-row";
import { ConditionGroup } from "./group";
import type { TDraftGroup, TDraftNode } from "./group";
import { buildCondition, operatorsFor, parseCondition } from "./operators";
import { asRootGroup, childrenOf, DEFAULT_MAX_DEPTH, groupKeyOf, isEmptyTree, isGroup, makeGroup } from "./tree";
import type { TConditionProperty, TConditionTree, TGroupOperator } from "./types";

let draftSeq = 0;
const nextId = () => `cond-${++draftSeq}`;

function makeBlankCondition(properties: TConditionProperty[]): TDraftCondition | null {
  const first = properties[0];
  if (!first) return null;
  const op = operatorsFor(first)[0];
  return {
    id: nextId(),
    kind: "condition",
    propertyKey: first.key,
    operatorId: op.id,
    value: op.defaultValue,
  };
}

function toDraftNode(node: TConditionTree, properties: TConditionProperty[]): TDraftNode | null {
  if (isEmptyTree(node)) return null;
  if (isGroup(node)) {
    const op = groupKeyOf(node)!;
    const children = childrenOf(node)
      .map((child) => toDraftNode(child, properties))
      .filter((child): child is TDraftNode => child !== null);
    return { id: nextId(), kind: "group", operator: op, children };
  }
  const parsed = parseCondition(node);
  if (!parsed) return null;
  if (!properties.some((property) => property.key === parsed.propertyKey)) return null;
  return {
    id: nextId(),
    kind: "condition",
    propertyKey: parsed.propertyKey,
    operatorId: parsed.operatorId,
    value: parsed.value,
  };
}

function toDraftRoot(tree: TConditionTree, properties: TConditionProperty[]): TDraftGroup {
  const root = asRootGroup(tree);
  const op = groupKeyOf(root) ?? "and";
  const children = childrenOf(root)
    .map((child) => toDraftNode(child, properties))
    .filter((child): child is TDraftNode => child !== null);
  return { id: nextId(), kind: "group", operator: op, children };
}

function serializeDraftNode(node: TDraftNode, properties: TConditionProperty[]): TConditionTree | null {
  if (node.kind === "condition") {
    const property = properties.find((item) => item.key === node.propertyKey);
    if (!property) return null;
    return buildCondition(property, node.operatorId, node.value);
  }
  const children = node.children
    .map((child) => serializeDraftNode(child, properties))
    .filter((child): child is TConditionTree => child !== null);
  if (children.length === 0) return null;
  return makeGroup(node.operator, children);
}

function serializeDraftRoot(root: TDraftGroup, properties: TConditionProperty[]): TConditionTree {
  const children = root.children
    .map((child) => serializeDraftNode(child, properties))
    .filter((child): child is TConditionTree => child !== null);
  if (children.length === 0) return {};
  return makeGroup(root.operator, children);
}

function updateGroupById(
  current: TDraftGroup,
  targetId: string,
  updater: (group: TDraftGroup) => TDraftGroup | null
): TDraftGroup | null {
  if (current.id === targetId) return updater(current);
  const nextChildren: TDraftNode[] = [];
  for (const child of current.children) {
    if (child.kind !== "group") {
      nextChildren.push(child);
      continue;
    }
    const updated = updateGroupById(child, targetId, updater);
    if (updated !== null) nextChildren.push(updated);
  }
  return { ...current, children: nextChildren };
}

export type TProjectZeroConditionBuilderProps = {
  value: TConditionTree;
  onChange: (value: TConditionTree) => void;
  /** Rules must not save a broader condition while a row is incomplete. */
  onIncompleteChange?: (incomplete: boolean) => void;
  emptyMessage?: string;
  properties: TConditionProperty[];
  maxDepth?: number;
  disabled?: boolean;
  projectId?: string;
};

/**
 * Editable nested All of / Any of condition tree builder shared by the Advanced filter panel,
 * dashboards, and automation rules.
 */
export function ProjectZeroConditionBuilder({
  value,
  onChange,
  onIncompleteChange,
  emptyMessage,
  properties,
  maxDepth = DEFAULT_MAX_DEPTH,
  disabled = false,
  projectId,
}: TProjectZeroConditionBuilderProps) {
  const { t } = useTranslation();
  const [draft, setDraft] = useState<TDraftGroup>(() => toDraftRoot(value, properties));
  const draftRef = useRef<TDraftGroup>(draft);
  draftRef.current = draft;
  const lastEmittedRef = useRef<TConditionTree>(value);
  const propertiesRef = useRef(properties);
  propertiesRef.current = properties;
  const hadPropertiesRef = useRef(properties.length > 0);

  useEffect(() => {
    if (!onIncompleteChange) return;
    const incomplete = (row: TDraftNode): boolean =>
      row.kind === "group"
        ? !row.children.length || row.children.some(incomplete)
        : !serializeDraftNode(row, properties);
    onIncompleteChange(draft.children.some(incomplete));
  }, [draft, properties, onIncompleteChange]);

  useEffect(() => {
    const justLoadedProperties = !hadPropertiesRef.current && properties.length > 0;
    hadPropertiesRef.current = properties.length > 0;
    if (justLoadedProperties || !isEqual(value, lastEmittedRef.current)) {
      lastEmittedRef.current = value;
      const next = toDraftRoot(value, propertiesRef.current);
      draftRef.current = next;
      setDraft(next);
    }
  }, [value, properties.length]);

  const commit = useCallback(
    (next: TDraftGroup, shouldEmit: boolean) => {
      draftRef.current = next;
      setDraft(next);
      if (!shouldEmit) return;
      const serialized = serializeDraftRoot(next, propertiesRef.current);
      lastEmittedRef.current = serialized;
      onChange(serialized);
    },
    [onChange]
  );

  const mutateGroup = useCallback(
    (groupId: string, updater: (group: TDraftGroup) => TDraftGroup | null, shouldEmit: boolean) => {
      const prev = draftRef.current;
      const next = updateGroupById(prev, groupId, updater) ?? {
        id: prev.id,
        kind: "group",
        operator: "and",
        children: [],
      };
      commit(next, shouldEmit);
    },
    [commit]
  );

  const handleAddCondition = (groupId: string) => {
    const blank = makeBlankCondition(properties);
    if (!blank) return;
    // An incomplete row does not emit until the user supplies a value. "Is yes" is complete as it stands there.
    const isComplete = serializeDraftNode(blank, properties) !== null;
    mutateGroup(groupId, (target) => ({ ...target, children: [...target.children, blank] }), isComplete);
  };

  const handleAddGroup = (groupId: string, currentDepth: number) => {
    if (currentDepth >= maxDepth) return;
    const blank = makeBlankCondition(properties);
    const nextOp: TGroupOperator = "or";
    const nested: TDraftGroup = {
      id: nextId(),
      kind: "group",
      operator: nextOp,
      children: blank ? [blank] : [],
    };
    mutateGroup(
      groupId,
      (target) => ({
        ...target,
        children: [...target.children, { ...nested, operator: target.operator === "and" ? "or" : "and" }],
      }),
      false
    );
  };

  let rowCounter = 0;
  let groupCounter = 1;

  return (
    <div className="flex flex-col gap-2">
      {draft.children.length === 0 && (
        <p className="text-body-xs-regular text-tertiary">{emptyMessage ?? t("pz-filters:empty")}</p>
      )}
      <ConditionGroup
        group={draft}
        groupIndex={1}
        nextRowNumber={() => ++rowCounter}
        nextGroupNumber={() => ++groupCounter}
        currentDepth={1}
        maxDepth={maxDepth}
        properties={properties}
        disabled={disabled}
        projectId={projectId}
        onToggleOperator={(op) => commit({ ...draft, operator: op }, true)}
        onUpdateChild={(idx, nextChild) =>
          commit({ ...draft, children: draft.children.map((item, i) => (i === idx ? nextChild : item)) }, true)
        }
        onRemoveChild={(idx) => commit({ ...draft, children: draft.children.filter((_, i) => i !== idx) }, true)}
        onAddCondition={() => handleAddCondition(draft.id)}
        onAddGroup={() => handleAddGroup(draft.id, 1)}
        onNestedChange={(groupId, updater) => mutateGroup(groupId, updater, true)}
        onNestedAddCondition={handleAddCondition}
        onNestedAddGroup={handleAddGroup}
      />
    </div>
  );
}
