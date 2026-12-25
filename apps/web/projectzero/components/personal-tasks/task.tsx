// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useRef, useState } from "react";
import { observer } from "mobx-react";
import { draggable } from "@atlaskit/pragmatic-drag-and-drop/element/adapter";
import { Checkbox } from "@makeplane/propel/components/checkbox";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import { Tooltip } from "@makeplane/propel/components/tooltip";
import {
  CheckSquareOutline,
  ClockOutline,
  DeleteOutline,
  MoreHorizontalOutline,
  MovePageOutline,
  RepeatOutline,
} from "@makeplane/propel/icons";
import { Row } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import { cn, renderFormattedDate } from "@plane/utils";
import type { TPersonalTask, TPersonalTaskChange } from "@/projectzero/services/personal-task.service";
import { PersonalTaskPills } from "./pills";
import { useRepeatText } from "./repeat";
import { timeText } from "./schedule";

export type TPersonalTaskProps = {
  task: TPersonalTask;
  isOpen: boolean;
  onOpen: () => void;
  onChange: (values: TPersonalTaskChange) => void;
  onDelete: () => void;
  /** Without it there is no project to move the task to. */
  onMove?: () => void;
};

export function DoneBox({ task, onChange }: Pick<TPersonalTaskProps, "task" | "onChange">) {
  const { t } = useTranslation();
  return (
    <Checkbox
      checked={!!task.done_at}
      onCheckedChange={(done) => onChange({ done })}
      aria-label={t("pz-personal:mark_done", { title: task.title })}
    />
  );
}

function ChecklistCount({ checklist }: Pick<TPersonalTask, "checklist">) {
  const { t } = useTranslation();
  if (checklist.length === 0) return null;
  const done = checklist.filter((entry) => entry.done).length;
  return (
    <span
      role="img"
      className="flex items-center gap-1 px-1 text-caption-sm-medium text-tertiary"
      aria-label={t("pz-personal:checklist_progress", { done, total: checklist.length })}
    >
      <CheckSquareOutline className="size-3.5" aria-hidden="true" />
      <bdi>{`${done}/${checklist.length}`}</bdi>
    </span>
  );
}

/** That the task repeats, and that a reminder is still to come. */
const ScheduleSigns = observer(function ScheduleSigns({ task }: Pick<TPersonalTaskProps, "task">) {
  const { t, currentLocale } = useTranslation();
  const repeatText = useRepeatText();
  if (task.done_at) return null;
  const remindAt = task.remind_at ? new Date(task.remind_at) : null;
  const signs = [
    { icon: RepeatOutline, text: task.repeat && repeatText(task.repeat) },
    {
      icon: ClockOutline,
      text:
        remindAt &&
        remindAt > new Date() &&
        t("pz-personal:reminder.at", {
          date: renderFormattedDate(remindAt) ?? "",
          time: timeText(remindAt, currentLocale),
        }),
    },
  ];
  return signs.map(
    ({ icon: Sign, text }) =>
      text && (
        <Tooltip key={text} label={text}>
          <span role="img" aria-label={text} className="text-tertiary">
            <Sign className="size-3.5" aria-hidden="true" />
          </span>
        </Tooltip>
      )
  );
});

function MoreMenu({ task, onDelete, onMove }: Pick<TPersonalTaskProps, "task" | "onDelete" | "onMove">) {
  const { t } = useTranslation();
  return (
    <Menu>
      <MenuTrigger
        render={
          <IconButton
            variant="ghost"
            size="sm"
            aria-label={t("pz-personal:more", { title: task.title })}
            icon={<Icon icon={MoreHorizontalOutline} />}
          />
        }
      />
      <MenuContent side="bottom" align="end">
        {onMove && (
          <MenuItem icon={<Icon icon={MovePageOutline} />} label={t("pz-personal:move.title")} onClick={onMove} />
        )}
        <MenuItem variant="danger" icon={<Icon icon={DeleteOutline} />} label={t("common.delete")} onClick={onDelete} />
      </MenuContent>
    </Menu>
  );
}

/** Looks like a work item in Plane's list. The title covers the whole row, and the controls lie on top of it. */
export function PersonalTaskRow({ task, isOpen, onOpen, onChange, onDelete, onMove }: TPersonalTaskProps) {
  return (
    <Row
      className={cn(
        "relative flex min-h-11 items-center gap-2 border-b border-subtle bg-layer-transparent py-2 text-body-xs-regular transition-colors last:border-b-transparent hover:bg-layer-transparent-hover max-md:flex-wrap",
        { "bg-layer-transparent-hover": isOpen }
      )}
    >
      <div className="relative z-[1] grid size-6 shrink-0 place-items-center">
        <DoneBox task={task} onChange={onChange} />
      </div>
      <button
        type="button"
        onClick={onOpen}
        className={cn(
          "min-w-0 flex-1 cursor-pointer truncate text-start text-body-xs-medium text-primary outline-none after:absolute after:inset-0 focus-visible:after:ring-2 focus-visible:after:ring-accent-strong focus-visible:after:ring-inset",
          { "text-tertiary line-through": task.done_at }
        )}
      >
        <bdi>{task.title}</bdi>
      </button>
      <div className="relative z-[1] flex shrink-0 items-center gap-2 max-md:order-last max-md:w-full max-md:ps-8">
        <ScheduleSigns task={task} />
        <ChecklistCount checklist={task.checklist} />
        <PersonalTaskPills task={task} onChange={onChange} />
      </div>
      <div className="relative z-[1] shrink-0">
        <MoreMenu task={task} onDelete={onDelete} onMove={onMove} />
      </div>
    </Row>
  );
}

/** Looks like a work item on Plane's board. */
export function PersonalTaskCard({ task, isOpen, onOpen, onChange, onDelete, onMove }: TPersonalTaskProps) {
  const card = useRef<HTMLDivElement>(null);
  const [isDragging, setIsDragging] = useState(false);

  useEffect(() => {
    if (!card.current) return;
    return draggable({
      element: card.current,
      getInitialData: () => ({ type: "PERSONAL_TASK", id: task.id }),
      onDragStart: () => setIsDragging(true),
      onDrop: () => setIsDragging(false),
    });
  }, [task.id]);

  return (
    // The button inside opens the task for the keyboard. Firefox starts no drag on a button, so the mouse uses the card.
    // oxlint-disable-next-line jsx_a11y/click-events-have-key-events oxlint-disable-next-line jsx_a11y/no-static-element-interactions
    <div
      ref={card}
      onClick={onOpen}
      className={cn(
        "flex cursor-pointer flex-col gap-3 rounded-lg border border-subtle-1 bg-layer-2 p-3 text-body-xs-regular transition-all hover:border-strong hover:shadow-raised-200",
        { "border-accent-strong hover:border-accent-strong": isOpen, "opacity-50": isDragging }
      )}
    >
      <div className="flex items-start gap-2">
        {/* oxlint-disable-next-line jsx_a11y/click-events-have-key-events oxlint-disable-next-line jsx_a11y/no-static-element-interactions */}
        <div className="pt-0.5" onClick={(event) => event.stopPropagation()}>
          <DoneBox task={task} onChange={onChange} />
        </div>
        <button
          type="button"
          onClick={onOpen}
          className={cn(
            "pointer-events-none min-w-0 flex-1 rounded-xs text-start text-body-sm-medium break-words text-primary outline-none focus-visible:ring-2 focus-visible:ring-accent-strong",
            { "text-tertiary line-through": task.done_at }
          )}
        >
          <bdi>{task.title}</bdi>
        </button>
        {/* oxlint-disable-next-line jsx_a11y/click-events-have-key-events oxlint-disable-next-line jsx_a11y/no-static-element-interactions */}
        <div className="-mt-0.5 shrink-0" onClick={(event) => event.stopPropagation()}>
          <MoreMenu task={task} onDelete={onDelete} onMove={onMove} />
        </div>
      </div>
      {/* oxlint-disable-next-line jsx_a11y/click-events-have-key-events oxlint-disable-next-line jsx_a11y/no-static-element-interactions */}
      <div className="flex flex-wrap items-center gap-2 self-start" onClick={(event) => event.stopPropagation()}>
        <PersonalTaskPills task={task} onChange={onChange} />
        <ChecklistCount checklist={task.checklist} />
        <ScheduleSigns task={task} />
      </div>
    </div>
  );
}
