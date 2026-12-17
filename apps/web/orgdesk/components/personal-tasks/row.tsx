// SPDX-License-Identifier: AGPL-3.0-only

import { Checkbox } from "@makeplane/propel/components/checkbox";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import { CheckSquareOutline, MoreHorizontalOutline, DeleteOutline } from "@makeplane/propel/icons";
import { Row } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import type { TPersonalTask, TPersonalTaskChange } from "@/orgdesk/services/personal-task.service";
import { PersonalTaskPills } from "./pills";

type Props = {
  task: TPersonalTask;
  isOpen: boolean;
  onOpen: () => void;
  onChange: (values: TPersonalTaskChange) => void;
  onDelete: () => void;
};

/** Looks like a work item in Plane's list. The title covers the whole row, and the controls lie on top of it. */
export function PersonalTaskRow({ task, isOpen, onOpen, onChange, onDelete }: Props) {
  const { t } = useTranslation();
  const isDone = !!task.done_at;
  const ticked = task.checklist.filter((entry) => entry.done).length;

  return (
    <Row
      className={cn(
        "group/list-block relative flex min-h-11 items-center gap-2 border-b border-subtle bg-layer-transparent py-2 text-body-xs-regular transition-colors last:border-b-transparent hover:bg-layer-transparent-hover max-md:flex-wrap",
        { "bg-layer-transparent-hover": isOpen }
      )}
    >
      <div className="relative z-[1] grid size-6 shrink-0 place-items-center">
        <Checkbox
          checked={isDone}
          onCheckedChange={(done) => onChange({ done })}
          aria-label={t("od-personal:mark_done", { title: task.title })}
        />
      </div>
      <button
        type="button"
        onClick={onOpen}
        className={cn(
          "min-w-0 flex-1 cursor-pointer truncate text-start text-body-xs-medium text-primary outline-none after:absolute after:inset-0 focus-visible:after:ring-2 focus-visible:after:ring-accent-strong focus-visible:after:ring-inset",
          { "text-tertiary line-through": isDone }
        )}
      >
        <bdi>{task.title}</bdi>
      </button>
      <div className="relative z-[1] flex shrink-0 items-center gap-2 max-md:order-last max-md:w-full max-md:ps-8">
        {task.checklist.length > 0 && (
          <span
            className="flex items-center gap-1 px-1 text-caption-sm-medium text-tertiary"
            aria-label={t("od-personal:checklist_progress", { done: ticked, total: task.checklist.length })}
          >
            <CheckSquareOutline className="size-3.5" aria-hidden="true" />
            <bdi>{`${ticked}/${task.checklist.length}`}</bdi>
          </span>
        )}
        <PersonalTaskPills task={task} onChange={onChange} />
      </div>
      <div className="relative z-[1] shrink-0">
        <Menu>
          <MenuTrigger
            render={
              <IconButton
                variant="ghost"
                size="sm"
                aria-label={t("od-personal:more", { title: task.title })}
                icon={<Icon icon={MoreHorizontalOutline} />}
              />
            }
          />
          <MenuContent side="bottom" align="end">
            <MenuItem
              variant="danger"
              icon={<Icon icon={DeleteOutline} />}
              label={t("common.delete")}
              onClick={onDelete}
            />
          </MenuContent>
        </Menu>
      </div>
    </Row>
  );
}
