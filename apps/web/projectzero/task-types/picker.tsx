/**
 * Copyright (c) 2023-present Plane Software, Inc. and contributors
 * SPDX-License-Identifier: AGPL-3.0-only
 * See the LICENSE file for details.
 */

import { useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import {
  Popover,
  PopoverBody,
  PopoverContent,
  PopoverTitle,
  PopoverTrigger,
} from "@makeplane/propel/components/popover";
import { Swatch } from "@makeplane/propel/elements/swatch";
import { AddOutline, ChevronDownOutline, EditOutline, TickOutline, WorkItemsOutline } from "@makeplane/propel/icons";
import { PROJECT_SETTINGS } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { SidebarPropertyListItem } from "@/components/common/layout/sidebar/property-list-item";
import { isolated, label } from "@/projectzero/i18n/label";
import { taskTypesService } from "@/projectzero/services/task-types.service";
import type { TTaskType } from "@/projectzero/services/task-types.service";
import { TaskTypeEditor } from "./editor";
import { withSavedType } from "./selection";

type Props = {
  projectId: string;
  value: string | null;
  onChange: (id: string | null) => void;
  disabled: boolean;
  panel?: boolean;
};

export function TaskTypeRetry({ retry }: { retry: () => void }) {
  const { t } = useTranslation();
  return (
    <Button
      type="button"
      variant="ghost"
      size="sm"
      stretch="auto"
      label={t("pz-task-types:not_loaded")}
      onClick={retry}
    />
  );
}

export function TaskTypePicker({ projectId, value, onChange, disabled, panel }: Props) {
  const { t, currentLocale } = useTranslation();
  const { workspaceSlug } = useParams();
  const { data, error, mutate } = useSWR(`pz-task-types:${projectId}`, () => taskTypesService.list(projectId));
  const [open, setOpen] = useState(false);
  // undefined lists the choices, null creates a type.
  const [editing, setEditing] = useState<TTaskType | null>();

  const selected = data?.results.find((type) => type.id === value);
  if (error || (value && data && !selected)) return <TaskTypeRetry retry={() => void mutate()} />;
  // One that is switched off is offered only to the item that has it.
  const offered = data?.results.filter((type) => type.is_active || type.id === value) ?? [];
  if (!data || (!data.can_manage && !offered.length)) return null;

  const nameOf = (type?: TTaskType | null) =>
    type ? label({ en: type.name_en, ar: type.name_ar }, currentLocale) : t("pz-task-types:default");
  const title = t("pz-task-types:label");
  const choose = (id: string | null) => {
    setOpen(false);
    if (value !== id) onChange(id);
  };
  const saved = (type: TTaskType) => {
    void mutate((current) => withSavedType(current ?? data, type), { revalidate: false });
    if (editing) setOpen(false);
    else choose(type.id);
    setEditing(undefined);
  };

  const picker = (
    <Popover
      open={open}
      modal={editing !== undefined}
      onOpenChange={(next) => {
        setOpen(next);
        if (!next) setEditing(undefined);
      }}
    >
      <PopoverTrigger
        disabled={disabled}
        aria-label={`${title} · ${isolated(nameOf(selected))}`}
        render={
          <button
            type="button"
            className={cn(
              "inline-flex min-w-0 items-center gap-1.5 rounded-md px-2 text-body-xs-regular text-primary focus-visible:outline-2 focus-visible:outline-accent-strong enabled:cursor-pointer enabled:hover:bg-layer-transparent-hover",
              panel ? "min-h-8 w-full" : "h-7 max-w-44 border border-subtle"
            )}
          />
        }
      >
        {!panel && <WorkItemsOutline className="size-3.5 shrink-0 text-secondary" aria-hidden />}
        <bdi className="truncate" dir="auto">
          {nameOf(selected)}
        </bdi>
        {!disabled && <ChevronDownOutline className="size-3 shrink-0 text-tertiary" aria-hidden />}
      </PopoverTrigger>
      <PopoverContent>
        <PopoverTitle>
          {editing === undefined ? title : t(editing ? "pz-task-types:edit" : "pz-task-types:create")}
        </PopoverTitle>
        <PopoverBody>
          {editing !== undefined ? (
            <div className="w-72 max-w-full">
              <TaskTypeEditor
                projectId={projectId}
                type={editing}
                onSaved={saved}
                onCancel={() => setEditing(undefined)}
              />
            </div>
          ) : (
            <div className="flex w-72 max-w-full flex-col gap-0.5">
              {[null, ...offered].map((type) => {
                const id = type?.id ?? null;
                const name = nameOf(type);
                return (
                  <div key={id ?? "default"} className="flex items-center gap-1">
                    <button
                      type="button"
                      aria-pressed={id === value}
                      onClick={() => choose(id)}
                      className="flex min-h-8 min-w-0 grow cursor-pointer items-center gap-2 rounded-md px-2 text-start text-body-xs-regular text-primary hover:bg-layer-transparent-hover focus-visible:outline-2 focus-visible:outline-accent-strong"
                    >
                      <span className="flex shrink-0 text-tertiary">
                        <Swatch fill={type?.color || "currentColor"} />
                      </span>
                      <bdi dir="auto" className="min-w-0 grow break-words">
                        {name}
                      </bdi>
                      {type?.is_milestone && (
                        <span className="shrink-0 text-caption-sm-regular text-secondary">
                          {t("pz-task-types:milestone")}
                        </span>
                      )}
                      {id === value && <TickOutline className="size-4 shrink-0 text-accent-primary" aria-hidden />}
                    </button>
                    {type && data.can_manage && (
                      <IconButton
                        type="button"
                        size="md"
                        variant="ghost"
                        icon={<Icon icon={EditOutline} />}
                        aria-label={t("pz-task-types:edit_named", { name: isolated(name) })}
                        onClick={() => setEditing(type)}
                      />
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </PopoverBody>
        {data.can_manage && editing === undefined && (
          <div className="flex flex-wrap items-center justify-between gap-2">
            <Button
              type="button"
              size="md"
              variant="secondary"
              stretch="auto"
              icon={<Icon icon={AddOutline} />}
              label={t("pz-task-types:create")}
              onClick={() => setEditing(null)}
            />
            <Link
              className="rounded-sm px-1 text-body-xs-medium text-accent-primary hover:underline focus-visible:ring-2 focus-visible:ring-accent-strong"
              href={`/${workspaceSlug}/settings/projects/${projectId}${PROJECT_SETTINGS.work_item_types.href}/`}
              // In the window for a new work item, what is written there stays when the page opens beside it.
              target={panel ? undefined : "_blank"}
            >
              {t("pz-task-types:manage")}
            </Link>
          </div>
        )}
      </PopoverContent>
    </Popover>
  );

  return panel ? (
    <SidebarPropertyListItem icon={WorkItemsOutline} label={title}>
      {picker}
    </SidebarPropertyListItem>
  ) : (
    picker
  );
}
