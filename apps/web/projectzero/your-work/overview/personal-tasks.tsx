// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { observer } from "mobx-react";
import Link from "next/link";
import { LockOutline } from "@makeplane/propel/icons";
import { Row } from "@plane/blocks/layout";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { PersonalTaskAdd } from "@/projectzero/components/personal-tasks/add";
import { DoneBox } from "@/projectzero/components/personal-tasks/task";
import { usePersonalTasks } from "@/projectzero/components/personal-tasks/use-personal-tasks";
import { dayText } from "@/projectzero/i18n/dates";
import { ListLoaderItemRow } from "@/components/ui/loader/layouts/list-layout-loader";
import { Panel, PanelError, PanelText, SeeAll } from "../panel";
import { useDay } from "../use-day";
import type { TOverviewProps } from "./overview";

const SHOWN = 5;

/** The personal tasks of today and those that are overdue. One that is ticked off here stays until the page is left, so
 * that a tick by mistake can be taken back. */
export const PersonalTasks = observer(function PersonalTasks({ root }: TOverviewProps) {
  const { t, currentLocale } = useTranslation();
  const { tasks, error, retry, add, change } = usePersonalTasks();
  const [ticked, setTicked] = useState<string[]>([]);
  const [isAdding, setIsAdding] = useState(false);

  const today = useDay();
  const due = tasks?.filter(
    (task) => ticked.includes(task.id) || (!task.done_at && task.due_on && task.due_on <= today)
  );
  due?.sort((a, b) => (a.due_on ?? "").localeCompare(b.due_on ?? ""));
  const href = `${root}/personal-tasks/`;
  const title = t("pz-personal:tab");

  const content = () => {
    if (!due && error) return <PanelError text={t("pz-personal:could_not_load")} retry={retry} />;
    if (!due) return <ListLoaderItemRow defaultPropertyCount={1} />;
    return (
      <>
        {due.length === 0 && !isAdding && <PanelText>{t("pz-your-work:personal.empty")}</PanelText>}
        {due.slice(0, SHOWN).map((task) => (
          <Row
            key={task.id}
            className="relative flex min-h-11 items-center gap-2 border-b border-subtle py-2 hover:bg-layer-transparent-hover"
          >
            <span className="relative z-[1] grid size-6 shrink-0 place-items-center">
              <DoneBox
                task={task}
                onChange={(values) => {
                  setTicked((ids) => [...ids, task.id]);
                  void change(task.id, values);
                }}
              />
            </span>
            <Link
              href={`${href}?task=${task.id}`}
              className={cn(
                "min-w-0 flex-1 truncate text-body-xs-medium text-primary outline-none after:absolute after:inset-0 focus-visible:after:ring-2 focus-visible:after:ring-accent-strong focus-visible:after:ring-inset",
                task.done_at && "text-tertiary line-through"
              )}
            >
              <bdi>{task.title}</bdi>
            </Link>
            {task.due_on && (
              <span
                className={cn(
                  "shrink-0 text-caption-md-regular",
                  task.due_on < today && !task.done_at ? "text-danger-primary" : "text-tertiary"
                )}
              >
                {task.due_on === today ? t("pz-personal:groups.today") : dayText(`${task.due_on}T00:00`, currentLocale)}
              </span>
            )}
          </Row>
        ))}
        <PersonalTaskAdd
          isOpen={isAdding}
          setIsOpen={setIsAdding}
          onAdd={(text) => add({ title: text, due_on: today })}
          hasHint={false}
        />
      </>
    );
  };

  return (
    <Panel
      title={title}
      note={
        <span className="flex shrink-0 items-center gap-1 text-caption-md-regular text-tertiary">
          <LockOutline className="size-3" aria-hidden="true" />
          {t("pz-your-work:personal.only_you")}
        </span>
      }
      action={<SeeAll href={href} of={title} />}
    >
      {content()}
    </Panel>
  );
});
