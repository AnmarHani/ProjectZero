// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useState } from "react";
import { useSearchParams } from "next/navigation";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { AddOutline } from "@makeplane/propel/icons";
import { SelectField } from "@makeplane/propel/components/select-field";
import { useTranslation } from "@plane/i18n";
import { ProjectStateLoader } from "@/components/project-states/loader";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { NameFields, trimNames } from "@/projectzero/components/name-fields";
import { isolated } from "@/projectzero/i18n/label";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { useAccess } from "@/projectzero/store/use-access";
import { StatusDialog } from "./dialog";
import { useStatusSets } from "./hooks";
import { SetEditor } from "./set-editor";
import { statusSetService } from "./status-set.service";
import type { TStatusPlace, TStatusSet } from "./status-set.service";

export function SetList({ department }: { department?: string }) {
  const { t } = useTranslation();
  const { can } = useAccess();
  const search = useSearchParams();
  const place: TStatusPlace = department ? { department } : { organization: true };
  const { data, error, mutate } = useStatusSets(place);
  const [picked, setPicked] = useState<string | null>(search.get("set"));
  const [dialog, setDialog] = useState<"new" | "rename" | "remove">();

  if (error && !data) return <CouldNotLoad title={t("pz-statuses:could_not_load")} retry={mutate} />;
  if (!data) return <ProjectStateLoader />;
  const current = data.find((set) => set.id === picked) ?? data[0];
  const mayCreate = department ? can("dept.structure.manage", { department }) : can("org.settings.manage");
  const changed = async (next?: TStatusSet) => {
    if (next)
      await mutate(
        (rows) =>
          rows?.some(({ id }) => id === next.id)
            ? rows.map((set) => (set.id === next.id ? next : set))
            : [...(rows ?? []), next],
        { revalidate: false }
      );
    else await mutate();
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2" aria-label={t("pz-statuses:sets")} role="group">
        {data.map((set) => (
          <Button
            key={set.id}
            variant={current?.id === set.id ? "primary" : "secondary"}
            size="sm"
            stretch="auto"
            label={isolated(set.label)}
            aria-pressed={current?.id === set.id}
            onClick={() => setPicked(set.id)}
          />
        ))}
        {mayCreate && (
          <Button
            size="sm"
            stretch="auto"
            variant="secondary"
            icon={<Icon icon={AddOutline} />}
            label={t("pz-statuses:new_set")}
            onClick={() => setDialog("new")}
          />
        )}
      </div>
      {current && (
        <>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="min-w-0 text-body-xs-regular text-secondary">
              <bdi>{current.scope.label}</bdi>
              {" · "}
              {current.used_by
                ? t("pz-statuses:projects", { count: current.used_by })
                : t(current.can.includes("change") ? "pz-statuses:unused_set" : "pz-statuses:unused_set_here")}
            </div>
            <div className="flex flex-wrap items-center gap-1">
              {current.can.includes("change") && (
                <Button
                  size="sm"
                  variant="ghost"
                  stretch="auto"
                  label={t("pz-statuses:rename_set")}
                  onClick={() => setDialog("rename")}
                />
              )}
              {current.can.includes("delete") && (
                <Button
                  size="sm"
                  variant="ghost"
                  stretch="auto"
                  label={t("pz-statuses:delete_set")}
                  onClick={() => setDialog("remove")}
                />
              )}
            </div>
          </div>
          <SetEditor key={current.id} set={current} editable={current.can.includes("change")} changed={changed} />
        </>
      )}
      {(dialog === "new" || (dialog === "rename" && current)) && (
        <SetNameDialog
          sets={data}
          current={dialog === "rename" ? current : undefined}
          close={() => setDialog(undefined)}
          save={async (name, copy) => {
            const result =
              dialog === "rename" && current
                ? await statusSetService.rename(current.id, name)
                : await statusSetService.create(place, name, copy);
            await changed(result);
            setPicked(result.id);
          }}
        />
      )}
      {dialog === "remove" && current && (
        <RemoveSetDialog
          set={current}
          close={() => setDialog(undefined)}
          remove={async () => {
            await statusSetService.remove(current.id);
            await changed();
            setPicked(null);
          }}
        />
      )}
    </div>
  );
}

function SetNameDialog({
  current,
  sets,
  close,
  save,
}: {
  current?: TStatusSet;
  sets: TStatusSet[];
  close: () => void;
  save: (name: TStatusSet["name"], copy?: string) => Promise<void>;
}) {
  const { t } = useTranslation();
  const [name, setName] = useState(current?.name ?? { en: "", ar: "" });
  const [copy, setCopy] = useState("");
  const names = trimNames(name);
  return (
    <StatusDialog
      title={t(current ? "pz-statuses:rename_set" : "pz-statuses:new_set")}
      label={t("save")}
      close={close}
      disabled={!names.en && !names.ar}
      save={async () => {
        await save(names, copy || undefined);
        close();
      }}
    >
      <NameFields value={name} onChange={setName} />
      {!current && sets.length > 0 && (
        <SelectField
          size="lg"
          label={t("pz-statuses:copy_from")}
          value={copy}
          onValueChange={(set) => setCopy(set ?? "")}
          options={[
            { value: "", label: t("pz-statuses:start_with_defaults") },
            ...sets.map((set) => ({ value: set.id, label: set.label })),
          ]}
        />
      )}
    </StatusDialog>
  );
}

function RemoveSetDialog({ set, close, remove }: { set: TStatusSet; close: () => void; remove: () => Promise<void> }) {
  const { t } = useTranslation();
  const [usage, setUsage] = useState<{ projects: { id: string; label: string }[]; others: number }>();
  return (
    <StatusDialog
      title={t("pz-statuses:delete_set")}
      label={t("pz-statuses:delete_set")}
      close={close}
      danger
      disabled={Boolean(usage)}
      save={async () => {
        try {
          await remove();
          close();
        } catch (failure) {
          const error = failure as TPzError;
          if (error.code !== "set_in_use") throw failure;
          setUsage({
            projects: (error.details.projects ?? []) as { id: string; label: string }[],
            others: Number(error.details.others ?? 0),
          });
        }
      }}
    >
      <p>{t(usage ? "pz-statuses:set_in_use" : "pz-statuses:remove_set_question", { set: isolated(set.label) })}</p>
      {usage && (
        <ul className="list-inside list-disc space-y-1 text-body-sm-regular">
          {usage.projects.map((project) => (
            <li key={project.id}>
              <bdi>{project.label}</bdi>
            </li>
          ))}
          {usage.others > 0 && <li>{t("pz-statuses:other_projects", { count: usage.others })}</li>}
        </ul>
      )}
    </StatusDialog>
  );
}
