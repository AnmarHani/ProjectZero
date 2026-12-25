/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import type { ReactNode } from "react";
import { observer } from "mobx-react";

import { Collapsible } from "@makeplane/propel/components/collapsible";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { AddOutline, ChevronDownOutline } from "@makeplane/propel/icons";
// plane imports
import { StateGroupIcon } from "@plane/blocks/icons";
import { EIconSize } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import type { IState, TStateGroups, TStateOperationsCallbacks } from "@plane/types";
import { cn } from "@plane/utils";
// components
import { StateList, StateCreate } from "@/components/project-states";

type TGroupItem = {
  groupKey: TStateGroups;
  groupsExpanded: Partial<TStateGroups>[];
  groupedStates: Record<string, IState[]>;
  states: IState[];
  stateOperationsCallbacks: TStateOperationsCallbacks;
  isEditable: boolean;
  groupItemClassName?: string;
  stateItemClassName?: string;
  handleGroupCollapse: (groupKey: TStateGroups) => void;
  handleExpand: (groupKey: TStateGroups) => void;
};

export const GroupItem = observer(function GroupItem(props: TGroupItem) {
  const {
    groupKey,
    groupedStates,
    states,
    groupsExpanded,
    isEditable,
    stateOperationsCallbacks,
    groupItemClassName,
    stateItemClassName,
    handleExpand,
    handleGroupCollapse,
  } = props;
  // plane hooks
  const { t } = useTranslation();
  // state
  const [createState, setCreateState] = useState(false);
  // derived values
  const currentStateExpanded = groupsExpanded.includes(groupKey);
  const shouldShowEmptyState = states.length === 0 && currentStateExpanded && !createState;

  const isCreateDisabled = !isEditable || createState;

  return (
    <StateGroupCard
      group={groupKey}
      title={t(`workspace_projects.state.${groupKey}`)}
      open={currentStateExpanded}
      onOpen={(open) => (open ? handleExpand(groupKey) : handleGroupCollapse(groupKey))}
      addLabel={t("common.add")}
      onAdd={
        isCreateDisabled
          ? undefined
          : () => {
              handleExpand(groupKey);
              setCreateState(true);
            }
      }
      className={groupItemClassName}
      footer={
        isEditable &&
        createState && (
          <div className="px-3 pb-3">
            <StateCreate
              groupKey={groupKey}
              handleClose={() => setCreateState(false)}
              createStateCallback={stateOperationsCallbacks.createState}
            />
          </div>
        )
      }
    >
      {shouldShowEmptyState && (
        <div className="flex h-full flex-col items-center justify-center py-4 text-body-xs-regular text-tertiary">
          <div>
            {/* PROJECTZERO-PATCH(W20) */}
            {t("project_settings.states.empty_state.title", {
              groupKey: t(`workspace_projects.state.${groupKey}`).toLowerCase(),
            })}
          </div>
          {isEditable && <div>{t("project_settings.states.empty_state.description")}</div>}
        </div>
      )}

      <div id="group-droppable-container" className="space-y-1.5">
        <StateList
          groupKey={groupKey}
          groupedStates={groupedStates}
          states={states}
          disabled={!isEditable}
          stateOperationsCallbacks={stateOperationsCallbacks}
          stateItemClassName={stateItemClassName}
        />
      </div>
    </StateGroupCard>
  );
});

type TStateGroupCard = {
  group: TStateGroups;
  title: string;
  open: boolean;
  onOpen: (open: boolean) => void;
  addLabel: string;
  onAdd?: () => void;
  className?: string;
  children: ReactNode;
  footer?: ReactNode;
};

// PROJECTZERO-PATCH(WS2): Status sets use the same grouped layout as project states.
export function StateGroupCard({
  group,
  title,
  open,
  onOpen,
  addLabel,
  onAdd,
  children,
  className,
  footer,
}: TStateGroupCard) {
  return (
    <div className={cn("rounded-lg border border-subtle bg-layer-1", className)}>
      <Collapsible
        open={open}
        onOpenChange={onOpen}
        indicator={false}
        icon={
          <Icon
            icon={<ChevronDownOutline className={cn("size-4 shrink-0 transition-transform", !open && "-rotate-90")} />}
          />
        }
        trigger={
          <span className="flex w-full items-center gap-1">
            <StateGroupIcon stateGroup={group} size={EIconSize.LG} className="shrink-0" />
            <span className="text-body-sm-medium text-primary">{title}</span>
          </span>
        }
        trailing={
          onAdd && (
            <IconButton
              type="button"
              variant="ghost"
              size="sm"
              aria-label={addLabel}
              onClick={onAdd}
              icon={<Icon icon={AddOutline} />}
            />
          )
        }
      >
        {children}
      </Collapsible>
      {footer}
    </div>
  );
}
