// SPDX-License-Identifier: AGPL-3.0-only

import { useId, useState } from "react";
import { reorderWithEdge } from "@atlaskit/pragmatic-drag-and-drop-hitbox/util/reorder-with-edge";
import useSWR from "swr";
import { Badge } from "@makeplane/propel/components/badge";
import { Button } from "@makeplane/propel/components/button";
import {
  Dialog,
  DialogBody,
  DialogContent,
  DialogHeader,
  DialogHeading,
  DialogMain,
  DialogTitle,
} from "@makeplane/propel/components/dialog";
import { Switch } from "@makeplane/propel/components/switch";
import { Swatch } from "@makeplane/propel/elements/swatch";
import { EmptyStateCompact } from "@plane/blocks/empty-state";
import { Loader } from "@plane/blocks/skeleton";
import { setToast } from "@plane/blocks/toast";
import { PROJECT_SETTINGS } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { SettingsHeading } from "@/components/settings/heading";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { GripRow } from "@/projectzero/components/grip-row";
import { swap } from "@/projectzero/components/request-types/builder/form-edit";
import { MoveMenu } from "@/projectzero/components/request-types/builder/move-menu";
import { isolated, label } from "@/projectzero/i18n/label";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { taskTypesService } from "@/projectzero/services/task-types.service";
import type { TTaskType, TTaskTypes } from "@/projectzero/services/task-types.service";
import { TaskTypeEditor } from "./editor";
import { withSavedType } from "./selection";

/** The types that one project gives its work items: their names, colours and order, and which of them are offered. */
export function ProjectTypes({ projectId }: { projectId: string }) {
  const { t, currentLocale } = useTranslation();
  const listId = useId();
  // The same key as in the picker, so that both show a change at once.
  const { data, error, mutate } = useSWR(`pz-task-types:${projectId}`, () => taskTypesService.list(projectId));
  /** Null makes a new one. */
  const [editing, setEditing] = useState<TTaskType | null>();
  const types = data?.results ?? [];

  /** Shown at once, and taken back when the server refuses it. */
  const change = async (now: TTaskTypes, save: () => Promise<TTaskTypes>) => {
    try {
      await mutate(save(), { optimisticData: now, revalidate: false });
    } catch (refusal) {
      setToast({ type: "error", title: (refusal as TPzError).message || t("pz-task-types:not_saved") });
      void mutate();
    }
  };
  const order = (results: TTaskType[] | null) =>
    results &&
    data &&
    void change({ ...data, results }, () =>
      taskTypesService.order(
        projectId,
        results.map(({ id }) => id)
      )
    );
  const turn = (type: TTaskType, is_active: boolean) =>
    data &&
    void change(withSavedType(data, { ...type, is_active }), async () =>
      withSavedType(data, await taskTypesService.save(projectId, { ...type, is_active }, type.id))
    );

  const row = (type: TTaskType, index: number) => {
    const name = label({ en: type.name_en, ar: type.name_ar }, currentLocale);
    const other = name === type.name_en ? type.name_ar : type.name_en;
    const up = swap(types, index, -1);
    const down = swap(types, index, 1);
    return (
      <li key={type.id}>
        <GripRow
          listId={listId}
          index={index}
          onDrop={(startIndex, closestEdgeOfTarget) =>
            order(
              reorderWithEdge({ list: types, startIndex, indexOfTarget: index, closestEdgeOfTarget, axis: "vertical" })
            )
          }
        >
          <div className="flex min-h-12 min-w-0 flex-1 items-center gap-3 rounded-lg border border-subtle bg-layer-2 py-2 ps-3 pe-2">
            <span className="flex shrink-0 text-tertiary">
              <Swatch fill={type.color || "currentColor"} />
            </span>
            <div className="flex min-w-0 flex-1 flex-col gap-0.5">
              <div className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1">
                <button
                  type="button"
                  dir="auto"
                  onClick={() => setEditing(type)}
                  className={cn(
                    "min-w-0 cursor-pointer rounded-xs text-start text-body-sm-medium break-words outline-none hover:underline focus-visible:ring-2 focus-visible:ring-accent-strong",
                    type.is_active ? "text-primary" : "text-tertiary"
                  )}
                >
                  {name}
                </button>
                {other && other !== name && (
                  <bdi className="text-body-xs-regular break-words text-tertiary">{other}</bdi>
                )}
                {type.is_milestone && <Badge size="xs" variant="neutral" label={t("pz-task-types:milestone")} />}
              </div>
              {!type.is_active && <p className="text-body-xs-regular text-tertiary">{t("pz-task-types:page.off")}</p>}
            </div>
            <Switch
              size="md"
              checked={type.is_active}
              onCheckedChange={(on) => turn(type, on)}
              aria-label={t("pz-task-types:page.switch", { name: isolated(name) })}
            />
            <MoveMenu
              label={t("pz-task-types:page.more", { name: isolated(name) })}
              edit={{ label: t("pz-task-types:edit"), onClick: () => setEditing(type) }}
              onUp={up && (() => order(up))}
              onDown={down && (() => order(down))}
            />
          </div>
        </GripRow>
      </li>
    );
  };

  const body = () => {
    if (!data && error)
      return <CouldNotLoad title={t("pz-task-types:page.could_not_load")} retry={() => void mutate()} />;
    if (!data)
      return (
        <Loader className="flex flex-col gap-2">
          <Loader.Item height="48px" width="100%" />
          <Loader.Item height="48px" width="100%" />
          <Loader.Item height="48px" width="100%" />
        </Loader>
      );
    if (!types.length)
      return (
        <EmptyStateCompact
          assetKey="work-item"
          title={t("pz-task-types:page.empty")}
          description={t("pz-task-types:page.empty_about")}
          rootClassName="py-20"
        />
      );
    return (
      <div className="flex flex-col gap-2.5">
        {/* In line with the rows below, which begin with a grip. */}
        <div className="ms-5 flex min-h-12 items-center gap-3 rounded-lg border border-subtle px-3 py-2">
          <span className="flex shrink-0 text-tertiary">
            <Swatch fill="currentColor" />
          </span>
          <span className="text-body-sm-medium text-primary">{t("pz-task-types:default")}</span>
          <span className="text-body-xs-regular text-tertiary">{t("pz-task-types:page.default_about")}</span>
        </div>
        <ul className="flex flex-col gap-2">{types.map(row)}</ul>
      </div>
    );
  };

  return (
    <div className="flex flex-col gap-y-6">
      <SettingsHeading
        title={t(PROJECT_SETTINGS.work_item_types.i18n_label)}
        description={t("pz-task-types:page.about")}
        control={
          data && (
            <Button
              variant="primary"
              size="lg"
              stretch="auto"
              label={t("pz-task-types:create")}
              onClick={() => setEditing(null)}
            />
          )
        }
      />
      {body()}
      {data && editing !== undefined && (
        <Dialog open onOpenChange={(open) => !open && setEditing(undefined)}>
          <DialogContent size="md">
            <DialogMain>
              <DialogHeader>
                <DialogHeading>
                  <DialogTitle>{t(editing ? "pz-task-types:edit" : "pz-task-types:create")}</DialogTitle>
                </DialogHeading>
              </DialogHeader>
              <DialogBody>
                <TaskTypeEditor
                  projectId={projectId}
                  type={editing}
                  onCancel={() => setEditing(undefined)}
                  onSaved={(saved) => {
                    void mutate(withSavedType(data, saved), { revalidate: false });
                    setEditing(undefined);
                  }}
                />
              </DialogBody>
            </DialogMain>
          </DialogContent>
        </Dialog>
      )}
    </div>
  );
}
