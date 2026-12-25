// SPDX-License-Identifier: AGPL-3.0-only

import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Tab, Tabs, TabsList } from "@makeplane/propel/components/tabs";
import { AddOutline, CloseOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { ConditionRow } from "./condition-row";
import type { TDraftCondition } from "./condition-row";
import type { TConditionProperty, TGroupOperator } from "./types";

export type TDraftGroup = {
  id: string;
  kind: "group";
  operator: TGroupOperator;
  children: TDraftNode[];
};

export type TDraftNode = TDraftCondition | TDraftGroup;

type Props = {
  group: TDraftGroup;
  groupIndex: number;
  nextRowNumber: () => number;
  nextGroupNumber: () => number;
  currentDepth: number;
  maxDepth: number;
  properties: TConditionProperty[];
  onToggleOperator: (operator: TGroupOperator) => void;
  onUpdateChild: (childIndex: number, next: TDraftNode) => void;
  onRemoveChild: (childIndex: number) => void;
  onAddCondition: () => void;
  onAddGroup: () => void;
  onRemoveGroup?: () => void;
  onNestedChange: (groupId: string, updater: (group: TDraftGroup) => TDraftGroup | null) => void;
  onNestedAddCondition: (groupId: string) => void;
  onNestedAddGroup: (groupId: string, depth: number) => void;
  disabled?: boolean;
  projectId?: string;
};

export function ConditionGroup({
  group,
  groupIndex,
  nextRowNumber,
  nextGroupNumber,
  currentDepth,
  maxDepth,
  properties,
  onToggleOperator,
  onUpdateChild,
  onRemoveChild,
  onAddCondition,
  onAddGroup,
  onRemoveGroup,
  onNestedChange,
  onNestedAddCondition,
  onNestedAddGroup,
  disabled,
  projectId,
}: Props) {
  const { t } = useTranslation();
  const canNest = currentDepth < maxDepth;

  return (
    <div
      role="region"
      aria-label={t("pz-filters:group.region", { index: groupIndex })}
      className={cn(
        "flex flex-col gap-2 rounded-lg border border-subtle p-3",
        currentDepth % 2 === 1 ? "bg-layer-1" : "bg-surface-1"
      )}
    >
      <div className="flex items-center justify-between gap-2">
        <div className="w-fit shrink-0">
          <Tabs
            variant="contained"
            stretch="auto"
            value={group.operator}
            onValueChange={(next) => {
              if (!disabled && (next === "and" || next === "or")) {
                onToggleOperator(next);
              }
            }}
          >
            <TabsList aria-label={t("pz-filters:group.label", { index: groupIndex })}>
              <Tab value="and" label={t("pz-filters:group.all_of")} disabled={disabled} />
              <Tab value="or" label={t("pz-filters:group.any_of")} disabled={disabled} />
            </TabsList>
          </Tabs>
        </div>

        {!disabled && onRemoveGroup && (
          <div className="shrink-0">
            <IconButton
              variant="ghost"
              size="sm"
              icon={<Icon icon={CloseOutline} size="sm" />}
              aria-label={t("pz-filters:group.remove_group", { index: groupIndex })}
              onClick={onRemoveGroup}
            />
          </div>
        )}
      </div>

      {group.children.length > 0 && (
        <div className="flex flex-col gap-2 border-s border-subtle ps-3">
          {group.children.map((child, childIndex) => {
            if (child.kind === "condition") {
              const rowNumber = nextRowNumber();
              return (
                <ConditionRow
                  key={child.id}
                  row={child}
                  index={rowNumber}
                  properties={properties}
                  disabled={disabled}
                  projectId={projectId}
                  onChange={(next) => onUpdateChild(childIndex, next)}
                  onRemove={() => onRemoveChild(childIndex)}
                />
              );
            }
            const nestedIndex = nextGroupNumber();
            return (
              <ConditionGroup
                key={child.id}
                group={child}
                groupIndex={nestedIndex}
                nextRowNumber={nextRowNumber}
                nextGroupNumber={nextGroupNumber}
                currentDepth={currentDepth + 1}
                maxDepth={maxDepth}
                properties={properties}
                disabled={disabled}
                projectId={projectId}
                onToggleOperator={(op) => onUpdateChild(childIndex, { ...child, operator: op })}
                onUpdateChild={(innerIdx, nextInner) =>
                  onNestedChange(child.id, (target) => ({
                    ...target,
                    children: target.children.map((item, i) => (i === innerIdx ? nextInner : item)),
                  }))
                }
                onRemoveChild={(innerIdx) =>
                  onNestedChange(child.id, (target) => {
                    const remaining = target.children.filter((_, i) => i !== innerIdx);
                    return remaining.length === 0 ? null : { ...target, children: remaining };
                  })
                }
                onAddCondition={() => onNestedAddCondition(child.id)}
                onAddGroup={() => onNestedAddGroup(child.id, currentDepth + 1)}
                onRemoveGroup={() => onRemoveChild(childIndex)}
                onNestedChange={onNestedChange}
                onNestedAddCondition={onNestedAddCondition}
                onNestedAddGroup={onNestedAddGroup}
              />
            );
          })}
        </div>
      )}

      {!disabled && properties.length > 0 && (
        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="ghost"
            size="sm"
            stretch="auto"
            icon={<Icon icon={AddOutline} size="sm" />}
            label={t("pz-filters:group.add_condition")}
            onClick={onAddCondition}
          />
          {canNest && (
            <Button
              variant="ghost"
              size="sm"
              stretch="auto"
              icon={<Icon icon={AddOutline} size="sm" />}
              label={t("pz-filters:group.add_group")}
              onClick={onAddGroup}
            />
          )}
        </div>
      )}
    </div>
  );
}
