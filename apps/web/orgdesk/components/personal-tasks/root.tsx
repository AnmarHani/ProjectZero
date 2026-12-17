// SPDX-License-Identifier: AGPL-3.0-only

import { useCallback, useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import { ChevronRightOutline, LockOutline } from "@makeplane/propel/icons";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { EmptyStateDetailed } from "@plane/blocks/empty-state";
import { PriorityIcon } from "@plane/blocks/icons";
import { Row } from "@plane/blocks/layout";
import { ISSUE_PRIORITIES } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import type { TIssuePriorities } from "@plane/types";
import { cn } from "@plane/utils";
import { ListLayoutLoader } from "@/components/ui/loader/layouts/list-layout-loader";
import type { TPersonalTask, TPersonalTaskChange } from "@/orgdesk/services/personal-task.service";
import { PersonalTaskAddRow } from "./add-row";
import { PersonalTaskDrawer } from "./drawer";
import { PersonalTaskDisplayMenu, usePersonalTaskDisplay } from "./display-menu";
import { groupTasks } from "./groups";
import { PersonalTaskRow } from "./row";
import { usePersonalTasks } from "./use-personal-tasks";

const isPriority = (key: string): key is TIssuePriorities => ISSUE_PRIORITIES.some((priority) => priority.key === key);

export function PersonalTasksRoot() {
  const { t } = useTranslation();
  const { tasks, error, retry, add, change, remove } = usePersonalTasks();
  const { display } = usePersonalTaskDisplay();
  const [adding, setAdding] = useState<string | null>(null);
  const [collapsed, setCollapsed] = useState(["done"]);
  const [openId, setOpenId] = useState<string | null>(null);
  const [deleting, setDeleting] = useState<TPersonalTask | null>(null);

  const changeOpen = useCallback(
    (values: TPersonalTaskChange) => void (openId && change(openId, values)),
    [change, openId]
  );

  const groups = groupTasks(tasks ?? [], display, new Date());
  const open = tasks?.find((task) => task.id === openId);
  const nameOf = (key: string) => (isPriority(key) ? t(key) : t(`od-personal:groups.${key}`));

  const toggle = (key: string) =>
    setCollapsed((keys) => (keys.includes(key) ? keys.filter((other) => other !== key) : [...keys, key]));

  const list = () => {
    if (!tasks && error)
      return (
        <EmptyStateDetailed
          align="center"
          title={t("od-personal:could_not_load")}
          customButton={
            <Button
              size="lg"
              variant="secondary"
              stretch="auto"
              label={t("common.retry")}
              onClick={() => void retry()}
            />
          }
        />
      );
    if (!tasks) return <ListLayoutLoader />;
    if (tasks.length === 0 && !adding)
      return (
        <EmptyStateDetailed
          align="center"
          assetKey="work-item"
          assetClassName="size-40"
          title={t("od-personal:empty.title")}
          description={t("od-personal:empty.text")}
          customButton={
            <Button
              size="lg"
              variant="primary"
              stretch="auto"
              label={t("od-personal:add")}
              onClick={() => setAdding("today")}
            />
          }
        />
      );
    return groups.map(({ key, tasks: inGroup, preset }) => {
      const isExpanded = !collapsed.includes(key);
      return (
        <section key={key} aria-label={nameOf(key)}>
          {key !== "all" && (
            <Row className="sticky top-0 z-[2] w-full border-b border-subtle bg-layer-1 py-1 hover:bg-layer-1-hover">
              <button
                type="button"
                aria-expanded={isExpanded}
                onClick={() => toggle(key)}
                className="flex w-full cursor-pointer items-center gap-2 rounded-xs py-1.5 text-start outline-none focus-visible:ring-2 focus-visible:ring-accent-strong"
              >
                <ChevronRightOutline
                  aria-hidden="true"
                  className={cn("size-3.5 text-tertiary", isExpanded ? "rotate-90" : "rtl:rotate-180")}
                />
                {isPriority(key) && <PriorityIcon priority={key} className="size-4" />}
                <span className="text-body-sm-medium text-primary">{nameOf(key)}</span>
                <span className="text-body-xs-medium text-tertiary">{inGroup.length}</span>
              </button>
            </Row>
          )}
          {isExpanded && (
            <>
              {inGroup.map((task) => (
                <PersonalTaskRow
                  key={task.id}
                  task={task}
                  isOpen={task.id === openId}
                  onOpen={() => setOpenId(task.id)}
                  onChange={(values) => void change(task.id, values)}
                  onDelete={() => setDeleting(task)}
                />
              ))}
              {preset && (
                <PersonalTaskAddRow
                  isOpen={adding === key}
                  setIsOpen={(isOpen) => setAdding(isOpen ? key : null)}
                  onAdd={(title) => add({ title, ...preset })}
                />
              )}
            </>
          )}
        </section>
      );
    });
  };

  return (
    <div className="flex size-full flex-col overflow-hidden">
      <Row className="flex shrink-0 items-center gap-2 border-b border-subtle py-2 text-caption-sm-regular text-tertiary">
        <LockOutline className="size-3.5 shrink-0" aria-hidden="true" />
        <span className="min-w-0 flex-1">{t("od-personal:only_you")}</span>
        {/* On wider screens it is in the page header, where Plane has it. */}
        <div className="shrink-0 md:hidden">
          <PersonalTaskDisplayMenu />
        </div>
      </Row>
      <div className="vertical-scrollbar scrollbar-lg min-h-0 flex-1 overflow-y-auto">{list()}</div>
      {open && (
        <PersonalTaskDrawer
          key={open.id}
          task={open}
          onClose={() => setOpenId(null)}
          onChange={changeOpen}
          onDelete={() => setDeleting(open)}
        />
      )}
      <ConfirmDialog
        isOpen={!!deleting}
        isSubmitting={false}
        title={t("od-personal:delete.title")}
        content={t("od-personal:delete.text", { title: deleting?.title ?? "" })}
        primaryButtonText={{ default: t("common.delete") }}
        handleClose={() => setDeleting(null)}
        handleSubmit={() => {
          if (deleting) void remove(deleting.id);
          if (deleting?.id === openId) setOpenId(null);
          setDeleting(null);
        }}
      />
    </div>
  );
}
