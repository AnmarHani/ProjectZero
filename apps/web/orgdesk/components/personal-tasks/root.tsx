// SPDX-License-Identifier: AGPL-3.0-only

import { useCallback, useEffect, useState } from "react";
import { observer } from "mobx-react";
import { useSearchParams } from "react-router";
import { Button } from "@makeplane/propel/components/button";
import { ChevronRightOutline, LockOutline } from "@makeplane/propel/icons";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { EmptyStateDetailed } from "@plane/blocks/empty-state";
import { PriorityIcon } from "@plane/blocks/icons";
import { Row } from "@plane/blocks/layout";
import { ISSUE_PRIORITIES } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { EIssueLayoutTypes } from "@plane/types";
import type { TIssuePriorities } from "@plane/types";
import { cn } from "@plane/utils";
import { ListLayoutLoader } from "@/components/ui/loader/layouts/list-layout-loader";
import { useUser } from "@/hooks/store/user";
import type { TPersonalTask, TPersonalTaskChange } from "@/orgdesk/services/personal-task.service";
import { PersonalTaskAdd } from "./add";
import { PersonalTaskBoard, PersonalTaskColumn } from "./board";
import { PersonalTaskDrawer } from "./drawer";
import { changeOnDrop, groupTasks } from "./groups";
import type { TGroup } from "./groups";
import { MoveDialog } from "./move-dialog";
import { PersonalTaskCard, PersonalTaskRow } from "./task";
import { usePersonalTasks } from "./use-personal-tasks";
import { PersonalTaskViewControls, usePersonalTaskDisplay } from "./view-controls";

const isPriority = (key: string): key is TIssuePriorities => ISSUE_PRIORITIES.some((priority) => priority.key === key);

export const PersonalTasksRoot = observer(function PersonalTasksRoot() {
  const { t } = useTranslation();
  const { tasks, error, retry, add, change, remove, forget } = usePersonalTasks();
  const { projectsWithCreatePermissions } = useUser();
  const [params, setParams] = useSearchParams();
  const { display } = usePersonalTaskDisplay();
  const [adding, setAdding] = useState<string | null>(null);
  const [collapsed, setCollapsed] = useState(["done"]);
  const [openId, setOpenId] = useState<string | null>(null);
  const [deleting, setDeleting] = useState<TPersonalTask | null>(null);
  const [moving, setMoving] = useState<TPersonalTask | null>(null);

  const changeOpen = useCallback(
    (values: TPersonalTaskChange) => void (openId && change(openId, values)),
    [change, openId]
  );

  const isBoard = display.layout === EIssueLayoutTypes.KANBAN;
  const groups = groupTasks(tasks ?? [], display, new Date());
  const open = tasks?.find((task) => task.id === openId);
  const addFirst = groups.find(({ preset, isAlwaysShown }) => preset && isAlwaysShown)?.key;

  // A reminder opens its task, and the command menu opens the field for a new one.
  useEffect(() => {
    const task = params.get("task");
    if (task) setOpenId(task);
    if (params.has("add") && addFirst) {
      setAdding(addFirst);
      setCollapsed((keys) => keys.filter((key) => key !== addFirst));
    }
    if (task || params.has("add")) setParams({}, { replace: true });
  }, [params, setParams, addFirst]);

  const canMove = Object.keys(projectsWithCreatePermissions ?? {}).length > 0;
  const moveOf = (task: TPersonalTask) => (canMove && !task.done_at ? () => setMoving(task) : undefined);
  const nameOf = (key: string) => (isPriority(key) ? t(key) : t(`od-personal:groups.${key}`));

  const toggle = (key: string) =>
    setCollapsed((keys) => (keys.includes(key) ? keys.filter((other) => other !== key) : [...keys, key]));

  const content = () => {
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
              onClick={() => setAdding(groups[0].key)}
            />
          }
        />
      );

    const taskProps = (task: TPersonalTask) => ({
      task,
      isOpen: task.id === openId,
      onOpen: () => setOpenId(task.id),
      onChange: (values: TPersonalTaskChange) => void change(task.id, values),
      onDelete: () => setDeleting(task),
      onMove: moveOf(task),
    });
    const addTo = ({ key, preset }: TGroup) =>
      preset && (
        <PersonalTaskAdd
          isOpen={adding === key}
          setIsOpen={(isOpen) => setAdding(isOpen ? key : null)}
          onAdd={(title) => add({ title, ...preset })}
          isOnBoard={isBoard}
        />
      );
    const heading = ({ key, tasks: inGroup }: TGroup) => (
      <>
        {isPriority(key) && <PriorityIcon priority={key} className="size-4" />}
        <span className="text-body-sm-medium text-primary">{nameOf(key)}</span>
        <span className="text-body-xs-medium text-tertiary">{inGroup.length}</span>
      </>
    );

    if (isBoard)
      return (
        <PersonalTaskBoard>
          {groups.map((group) => {
            const dropped = (id: string) => {
              const task = tasks.find((other) => other.id === id);
              return task && changeOnDrop(task, group);
            };
            return (
              <PersonalTaskColumn
                key={group.key}
                label={nameOf(group.key)}
                header={heading(group)}
                footer={addTo(group)}
                canDrop={(id) => !!dropped(id)}
                onDrop={(id) => {
                  const values = dropped(id);
                  if (values) void change(id, values);
                }}
              >
                {group.tasks.map((task) => (
                  <PersonalTaskCard key={task.id} {...taskProps(task)} />
                ))}
              </PersonalTaskColumn>
            );
          })}
        </PersonalTaskBoard>
      );

    return groups.map((group) => {
      const { key } = group;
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
                {heading(group)}
              </button>
            </Row>
          )}
          {isExpanded && (
            <>
              {group.tasks.map((task) => (
                <PersonalTaskRow key={task.id} {...taskProps(task)} />
              ))}
              {addTo(group)}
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
          <PersonalTaskViewControls />
        </div>
      </Row>
      <div className="vertical-scrollbar scrollbar-lg min-h-0 flex-1 overflow-y-auto">{content()}</div>
      {open && (
        <PersonalTaskDrawer
          key={open.id}
          task={open}
          onClose={() => setOpenId(null)}
          onChange={changeOpen}
          onDelete={() => setDeleting(open)}
          onMove={moveOf(open)}
        />
      )}
      {moving && (
        <MoveDialog
          task={moving}
          onClose={() => setMoving(null)}
          onMoved={() => {
            forget(moving.id);
            setMoving(null);
          }}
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
});
