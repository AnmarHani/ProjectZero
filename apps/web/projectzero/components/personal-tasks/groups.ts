// SPDX-License-Identifier: AGPL-3.0-only

import { ISSUE_PRIORITIES } from "@plane/constants";
import { EIssueLayoutTypes } from "@plane/types";
import { renderFormattedPayloadDate } from "@plane/utils";
import type { TPersonalTask, TPersonalTaskChange } from "@/projectzero/services/personal-task.service";

export const GROUP_BY = ["due_date", "priority", "none"] as const;
export const ORDER_BY = ["due_date", "priority", "created", "title"] as const;

export type TDisplay = {
  layout: EIssueLayoutTypes;
  groupBy: (typeof GROUP_BY)[number];
  orderBy: (typeof ORDER_BY)[number];
  showDone: boolean;
};
export const DEFAULT_DISPLAY: TDisplay = {
  layout: EIssueLayoutTypes.LIST,
  groupBy: "due_date",
  orderBy: "due_date",
  showDone: true,
};

export type TGroup = {
  key: string;
  tasks: TPersonalTask[];
  /** What a task gets when it is added here or dropped here. Without it nothing can be added. */
  preset?: TPersonalTaskChange;
  /** Shown without tasks as well, so that there is always a place to add one. */
  isAlwaysShown?: boolean;
};

/** The day `days` after `from`, as `YYYY-MM-DD` in the person's own time zone. */
export function dayAfter(from: Date, days: number): string {
  const day = new Date(from.getFullYear(), from.getMonth(), from.getDate() + days);
  return renderFormattedPayloadDate(day) ?? "";
}

const PRIORITIES: string[] = ISSUE_PRIORITIES.map(({ key }) => key);
const byDate = (a: TPersonalTask, b: TPersonalTask) => (a.due_on ?? "9999").localeCompare(b.due_on ?? "9999");
const byNewest = (a: TPersonalTask, b: TPersonalTask) => b.created_at.localeCompare(a.created_at);
const ORDERS: Record<TDisplay["orderBy"], (a: TPersonalTask, b: TPersonalTask) => number> = {
  due_date: (a, b) => byDate(a, b) || -byNewest(a, b),
  priority: (a, b) => PRIORITIES.indexOf(a.priority) - PRIORITIES.indexOf(b.priority) || byDate(a, b),
  created: byNewest,
  title: (a, b) => a.title.localeCompare(b.title, undefined, { numeric: true }),
};

function openGroups(tasks: TPersonalTask[], groupBy: TDisplay["groupBy"], now: Date): TGroup[] {
  if (groupBy === "none") return [{ key: "all", tasks, preset: {}, isAlwaysShown: true }];
  if (groupBy === "priority")
    return ISSUE_PRIORITIES.map(({ key }) => ({
      key,
      tasks: tasks.filter((task) => task.priority === key),
      preset: { priority: key },
      isAlwaysShown: key === "none",
    }));

  const [today, tomorrow, inAWeek, afterThat] = [0, 1, 7, 8].map((days) => dayAfter(now, days));
  const due = (isInGroup: (date: string) => boolean) => tasks.filter(({ due_on }) => due_on && isInGroup(due_on));
  return [
    { key: "overdue", tasks: due((date) => date < today) },
    { key: "today", tasks: due((date) => date === today), preset: { due_on: today }, isAlwaysShown: true },
    {
      key: "next_7_days",
      tasks: due((date) => date > today && date <= inAWeek),
      preset: { due_on: tomorrow },
    },
    { key: "later", tasks: due((date) => date > inAWeek), preset: { due_on: afterThat } },
    { key: "no_date", tasks: tasks.filter((task) => !task.due_on), preset: { due_on: null }, isAlwaysShown: true },
  ];
}

/**
 * The groups to show, with their tasks in order. Finished tasks stand in a group of their own, the last one first.
 * A board also shows empty columns, because a card can be dropped there.
 */
export function groupTasks(tasks: TPersonalTask[], display: TDisplay, now: Date): TGroup[] {
  const isBoard = display.layout === EIssueLayoutTypes.KANBAN;
  const open = tasks.filter((task) => !task.done_at);
  open.sort(ORDERS[display.orderBy]);
  const groups = openGroups(open, display.groupBy, now);
  if (display.showDone) {
    const done = tasks.filter((task) => task.done_at);
    done.sort((a, b) => (b.done_at ?? "").localeCompare(a.done_at ?? ""));
    groups.push({ key: "done", tasks: done, isAlwaysShown: isBoard });
  }
  return groups.filter((group) => group.tasks.length > 0 || group.isAlwaysShown || (isBoard && group.preset));
}

/** What changes when a task is dropped on a group, or nothing when it is there already or cannot go there. */
export function changeOnDrop(task: TPersonalTask, group: TGroup): TPersonalTaskChange | undefined {
  if (group.tasks.some(({ id }) => id === task.id)) return undefined;
  if (group.key === "done") return { done: true };
  return group.preset && { ...group.preset, ...(task.done_at ? { done: false } : {}) };
}
