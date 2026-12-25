// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useState } from "react";
import { Badge } from "@makeplane/propel/components/badge";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import { TextAreaField } from "@makeplane/propel/components/text-area-field";
import { DragDropOutline, MoreHorizontalOutline } from "@makeplane/propel/icons";
import { SelectField } from "@makeplane/propel/components/select-field";
import { setToast } from "@plane/blocks/toast";
import { STATE_GROUPS } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import type { IState, TStateGroups } from "@plane/types";
import { StateGroupCard } from "@/components/project-states/group-item";
import { StateIdentity } from "@/components/project-states/state-item-title";
import { FillBar } from "@/projectzero/ai/fill-bar";
import { useFill } from "@/projectzero/ai/use-fill";
import { NameFields, trimNames } from "@/projectzero/components/name-fields";
import { isolated } from "@/projectzero/i18n/label";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { StatusDialog } from "./dialog";
import { isRequiredStatus, moveStatus, STATUS_GROUPS } from "./status-order";
import { statusSetService } from "./status-set.service";
import type { TStatus, TStatusSet } from "./status-set.service";

type Props = {
  set: TStatusSet;
  editable: boolean;
  changed: (next?: TStatusSet) => Promise<unknown>;
  projectStates?: { states: IState[]; update: (id: string, fields: Partial<IState>) => Promise<unknown> };
};
type TEdit = { group: TStateGroups; status?: TStatus };
const DRAG_TYPE = "application/x-projectzero-status";

export function SetEditor({ set, editable, changed, projectStates }: Props) {
  const { t, currentLocale } = useTranslation();
  const [closed, setClosed] = useState<TStateGroups[]>([]);
  const [editing, setEditing] = useState<TEdit>();
  const [removing, setRemoving] = useState<TStatus>();
  const [describing, setDescribing] = useState<IState>();
  const [description, setDescription] = useState("");
  const [busy, setBusy] = useState(false);

  const change = async (save: () => Promise<TStatusSet>) => {
    if (busy) return;
    setBusy(true);
    try {
      await changed(await save());
    } catch (failure) {
      setToast({ type: "error", title: (failure as TPzError).message || t("pz-statuses:could_not_save") });
      void changed();
    } finally {
      setBusy(false);
    }
  };

  const reorder = (from: string, to: string, edge: "before" | "after") => {
    const ids = moveStatus(set.statuses, from, to, edge);
    if (ids) void change(() => statusSetService.order(set.id, ids));
  };

  const secondary = (status: TStatus) => {
    const other = currentLocale === "ar" ? status.name.en : status.name.ar;
    return other !== status.label ? other : "";
  };

  return (
    <div className="space-y-4">
      {STATUS_GROUPS.map((group) => {
        const statuses = set.statuses.filter((status) => status.group === group);
        const title = t(`pz-statuses:groups.${group}`);
        return (
          <section key={group} aria-label={title}>
            <StateGroupCard
              group={group}
              title={title}
              open={!closed.includes(group)}
              onOpen={(open) =>
                setClosed((previous) => (open ? previous.filter((key) => key !== group) : [...previous, group]))
              }
              addLabel={t("pz-statuses:add_in_group", { group: title })}
              onAdd={editable && !busy ? () => setEditing({ group }) : undefined}
            >
              {!statuses.length && (
                <p className="px-3 py-2 text-body-xs-regular text-secondary">{t("pz-statuses:empty_group")}</p>
              )}
              <ul className="space-y-1.5">
                {statuses.map((status, index) => {
                  const required = isRequiredStatus(status, statuses);
                  const planeState = projectStates?.states.find(
                    (state) => state.group === group && state.name === (status.name.en || status.name.ar)
                  );
                  const above = statuses[index - 1];
                  const below = statuses[index + 1];
                  const reorders = editable && !busy && statuses.length > 1;
                  return (
                    <li
                      key={status.id}
                      data-status-id={status.id}
                      className="flex min-h-11 flex-wrap items-center justify-between gap-x-3 gap-y-1 rounded-lg border border-subtle bg-layer-2 px-3 py-2"
                      onDragOver={(event) => {
                        if (reorders && event.dataTransfer.types.includes(DRAG_TYPE)) event.preventDefault();
                      }}
                      onDrop={(event) => {
                        if (!reorders || event.dataTransfer.getData("text/plain") !== set.id) return;
                        event.preventDefault();
                        const rect = event.currentTarget.getBoundingClientRect();
                        reorder(
                          event.dataTransfer.getData(DRAG_TYPE),
                          status.id,
                          event.clientY < rect.top + rect.height / 2 ? "before" : "after"
                        );
                      }}
                    >
                      <div className="flex min-w-0 flex-1 basis-36 items-center gap-2">
                        {reorders && (
                          <span
                            aria-hidden="true"
                            draggable
                            className="flex h-7 w-5 shrink-0 cursor-grab items-center justify-center text-tertiary active:cursor-grabbing"
                            onDragStart={(event) => {
                              event.dataTransfer.effectAllowed = "move";
                              event.dataTransfer.setData(DRAG_TYPE, status.id);
                              event.dataTransfer.setData("text/plain", set.id);
                            }}
                          >
                            <DragDropOutline className="size-4" />
                          </span>
                        )}
                        <StateIdentity
                          group={group}
                          color={status.color}
                          name={status.label}
                          secondary={secondary(status)}
                          description={planeState?.description}
                        />
                      </div>
                      <div className="ms-auto flex flex-wrap items-center justify-end gap-2">
                        {status.default && <Badge size="xs" variant="neutral" label={t("common.default")} />}
                        <span className="text-body-xs-regular text-secondary">
                          {status.items
                            ? t("pz-statuses:items", { count: status.items })
                            : t(
                                set.can.includes("change")
                                  ? "pz-statuses:unused_status"
                                  : "pz-statuses:unused_status_here"
                              )}
                        </span>
                        {editable && (
                          <Menu>
                            <MenuTrigger
                              render={
                                <IconButton
                                  size="sm"
                                  variant="ghost"
                                  aria-label={t("pz-statuses:status_actions", { status: isolated(status.label) })}
                                  icon={<Icon icon={MoreHorizontalOutline} />}
                                  disabled={busy}
                                />
                              }
                            />
                            <MenuContent side="bottom" align="end">
                              <MenuItem
                                label={t("pz-statuses:edit_status")}
                                onClick={() => setEditing({ group, status })}
                              />
                              {planeState && (
                                <MenuItem
                                  label={t("pz-statuses:edit_description")}
                                  onClick={() => {
                                    setDescription(planeState.description);
                                    setDescribing(planeState);
                                  }}
                                />
                              )}
                              {!status.default && (
                                <MenuItem
                                  label={t("pz-statuses:make_default")}
                                  onClick={() =>
                                    void change(() =>
                                      statusSetService.updateStatus(set.id, status.id, { default: true })
                                    )
                                  }
                                />
                              )}
                              {above && (
                                <MenuItem
                                  label={t("pz-statuses:move_up")}
                                  onClick={() => reorder(status.id, above.id, "before")}
                                />
                              )}
                              {below && (
                                <MenuItem
                                  label={t("pz-statuses:move_down")}
                                  onClick={() => reorder(status.id, below.id, "after")}
                                />
                              )}
                              <MenuItem
                                label={t("pz-statuses:delete_status")}
                                variant="danger"
                                onClick={() => setRemoving(status)}
                              />
                            </MenuContent>
                          </Menu>
                        )}
                      </div>
                      {editable && required && (
                        <p className="basis-full text-body-xs-regular text-secondary">
                          {t(`pz-statuses:keep.${group}`)}
                        </p>
                      )}
                    </li>
                  );
                })}
              </ul>
            </StateGroupCard>
          </section>
        );
      })}
      {editing && (
        <EditStatus
          key={editing.status?.id ?? editing.group}
          setId={set.id}
          editing={editing}
          close={() => setEditing(undefined)}
          changed={changed}
        />
      )}
      {removing && (
        <RemoveStatus
          key={removing.id}
          set={set}
          status={removing}
          close={() => setRemoving(undefined)}
          changed={changed}
        />
      )}
      {describing && projectStates && (
        <StatusDialog
          title={t("pz-statuses:edit_description")}
          label={t("save")}
          close={() => setDescribing(undefined)}
          save={async () => {
            await projectStates.update(describing.id, { description: description.trim() });
            await changed();
            setDescribing(undefined);
          }}
        >
          <TextAreaField
            size="lg"
            label={t("description")}
            value={description}
            onChange={(event) => setDescription(event.target.value)}
          />
        </StatusDialog>
      )}
    </div>
  );
}

function EditStatus({
  setId,
  editing: { status, group },
  close,
  changed,
}: {
  setId: string;
  editing: TEdit;
  close: () => void;
  changed: Props["changed"];
}) {
  const { t } = useTranslation();
  const [name, setName] = useState(status?.name ?? { en: "", ar: "" });
  const [color, setColor] = useState(status?.color ?? STATE_GROUPS[group].color);
  const fill = useFill([{ key: "name", about: "status", ...name, max: 255 }], (_key, side, value) =>
    setName((previous) => ({ ...previous, [side]: value }))
  );
  const names = trimNames(name);
  return (
    <StatusDialog
      title={t(status ? "pz-statuses:edit_status" : "pz-statuses:add_status")}
      label={t("save")}
      close={close}
      disabled={!names.en && !names.ar}
      save={async () => {
        const next = status
          ? await statusSetService.updateStatus(setId, status.id, { name: names, color })
          : await statusSetService.addStatus(setId, { name: names, color, group });
        await changed(next);
        close();
      }}
    >
      <NameFields value={name} onChange={setName} proposed={fill.proposedOf("name")} />
      <FillBar fill={fill} />
      <label className="flex flex-wrap items-center gap-3 text-body-sm-medium">
        {t("pz-statuses:color")}
        <input
          type="color"
          value={color.replace(/^#([a-f\d])([a-f\d])([a-f\d])$/i, "#$1$1$2$2$3$3")}
          onChange={(event) => setColor(event.target.value)}
          className="size-11 cursor-pointer rounded-md border border-subtle bg-surface-1 p-1"
        />
      </label>
    </StatusDialog>
  );
}

function RemoveStatus({
  set,
  status,
  close,
  changed,
}: {
  set: TStatusSet;
  status: TStatus;
  close: () => void;
  changed: Props["changed"];
}) {
  const { t } = useTranslation();
  const [count, setCount] = useState(status.items);
  const [moveTo, setMoveTo] = useState("");
  const choices = set.statuses.filter((row) => row.id !== status.id);
  const required = isRequiredStatus(status, set.statuses);

  return (
    <StatusDialog
      title={t("pz-statuses:delete_status")}
      label={t("pz-statuses:delete_status")}
      close={close}
      disabled={required || (count > 0 && !choices.some(({ id }) => id === moveTo))}
      danger
      save={async () => {
        try {
          await statusSetService.removeStatus(set.id, status.id, moveTo || undefined);
        } catch (failure) {
          const reason = failure as TPzError;
          if (reason.code !== "status_in_use" || typeof reason.details.items !== "number") throw failure;
          setCount(reason.details.items);
          setMoveTo("");
          return;
        }
        await changed();
        close();
      }}
    >
      <p>
        {required
          ? t("pz-statuses:keep_required")
          : t("pz-statuses:remove_status_question", { status: isolated(status.label) })}
      </p>
      {!required && count > 0 && (
        <SelectField
          size="lg"
          label={t("pz-statuses:move_items", { count })}
          placeholder={t("pz-statuses:choose_status")}
          value={moveTo || null}
          onValueChange={(next) => setMoveTo(next ?? "")}
          options={choices.map((choice) => ({ value: choice.id, label: choice.label }))}
        />
      )}
    </StatusDialog>
  );
}
