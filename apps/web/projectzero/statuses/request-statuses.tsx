// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Menu, MenuContent, MenuItem, MenuTrigger } from "@makeplane/propel/components/menu";
import { SelectField } from "@makeplane/propel/components/select-field";
import { AddOutline, MoreHorizontalOutline } from "@makeplane/propel/icons";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { ProjectStateLoader } from "@/components/project-states/loader";
import { SettingsHeading } from "@/components/settings/heading";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { NameFields, trimNames } from "@/projectzero/components/name-fields";
import { RequestStatusIcon } from "@/projectzero/components/requests/status-chip";
import { useRefreshRequests } from "@/projectzero/components/requests/detail/use-request";
import { isolated } from "@/projectzero/i18n/label";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { requestStatusService } from "@/projectzero/services/request-status.service";
import type { TDepartmentStatus, TWantedStatus } from "@/projectzero/services/request-status.service";
import { StatusDialog } from "./dialog";

const wanted = ({ id, standard, name: { en, ar } }: TDepartmentStatus): TWantedStatus => ({
  id,
  standard,
  name: { en, ar },
});

/** The statuses of the work on the requests of a department. They have nothing to do with those of its projects. */
export function RequestStatuses({ department }: { department: string }) {
  const { t, currentLocale } = useTranslation();
  const refreshRequests = useRefreshRequests();
  const { data, error, mutate } = useSWR(["pz-request-statuses", department, currentLocale], () =>
    requestStatusService.list(department)
  );
  const [editing, setEditing] = useState<TDepartmentStatus | "new">();
  const [removing, setRemoving] = useState<TDepartmentStatus>();
  const [isBusy, setIsBusy] = useState(false);

  const save = async (statuses: TWantedStatus[], move?: Record<string, string>) => {
    await mutate(await requestStatusService.save(department, statuses, move), { revalidate: false });
    void refreshRequests();
  };

  const reorder = async (from: number, to: number) => {
    if (!data || isBusy) return;
    const next = data.map(wanted);
    next.splice(to, 0, ...next.splice(from, 1));
    setIsBusy(true);
    try {
      await save(next);
    } catch (failure) {
      setToast({ type: "error", title: (failure as TPzError).message || t("pz-statuses:could_not_save") });
      void mutate();
    }
    setIsBusy(false);
  };

  // What the standard one is called here, for its own.
  const meaning = ({ standard }: TDepartmentStatus) =>
    data?.find((one) => one.is_system && one.standard === standard)?.name.label ?? "";

  return (
    <section className="flex flex-col gap-4">
      <SettingsHeading
        variant="h6"
        title={t("pz-statuses:requests.title")}
        description={t("pz-statuses:requests.about")}
        control={
          data && (
            <Button
              variant="secondary"
              size="md"
              stretch="auto"
              icon={<Icon icon={AddOutline} />}
              label={t("pz-statuses:add_status")}
              onClick={() => setEditing("new")}
            />
          )
        }
      />
      {!data && error && <CouldNotLoad title={t("pz-statuses:requests.could_not_load")} retry={mutate} />}
      {!data && !error && <ProjectStateLoader />}
      <ul className="space-y-1.5">
        {data?.map((status, index) => (
          <li
            key={status.id}
            className="flex min-h-11 items-center justify-between gap-3 rounded-lg border border-subtle bg-layer-2 px-3 py-2"
          >
            <span className="flex min-w-0 items-start gap-2 text-body-xs-medium text-primary">
              <RequestStatusIcon status={status.standard} className="mt-0.5 size-4 shrink-0" />
              <span className="flex min-w-0 flex-col">
                <bdi className="break-words">{status.name.label}</bdi>
                {!status.is_system && (
                  <span className="text-body-xs-regular text-secondary">
                    {t("pz-statuses:requests.counts_as", { status: isolated(meaning(status)) })}
                  </span>
                )}
              </span>
            </span>
            <Menu>
              <MenuTrigger
                render={
                  <IconButton
                    size="sm"
                    variant="ghost"
                    aria-label={t("pz-statuses:status_actions", { status: isolated(status.name.label) })}
                    icon={<Icon icon={MoreHorizontalOutline} />}
                    disabled={isBusy}
                  />
                }
              />
              <MenuContent side="bottom" align="end">
                <MenuItem label={t("pz-statuses:requests.rename")} onClick={() => setEditing(status)} />
                {index > 0 && (
                  <MenuItem label={t("pz-statuses:move_up")} onClick={() => void reorder(index, index - 1)} />
                )}
                {index < data.length - 1 && (
                  <MenuItem label={t("pz-statuses:move_down")} onClick={() => void reorder(index, index + 1)} />
                )}
                {!status.is_system && (
                  <MenuItem
                    label={t("pz-statuses:delete_status")}
                    variant="danger"
                    onClick={() => setRemoving(status)}
                  />
                )}
              </MenuContent>
            </Menu>
          </li>
        ))}
      </ul>
      {data && editing && (
        <EditDialog
          status={editing === "new" ? undefined : editing}
          standards={data.filter(({ is_system }) => is_system)}
          close={() => setEditing(undefined)}
          save={async (name, standard) => {
            const rows = data.map((one) => (one === editing ? { ...wanted(one), name } : wanted(one)));
            if (editing === "new") {
              // After the last one that means the same.
              const last = data.map((one) => one.standard).lastIndexOf(standard);
              rows.splice(last + 1, 0, { id: null, standard, name });
            }
            await save(rows);
          }}
        />
      )}
      {data && removing && (
        <RemoveDialog
          status={removing}
          choices={data.filter((one) => one !== removing && one.standard === removing.standard)}
          close={() => setRemoving(undefined)}
          save={(to) => save(data.filter((one) => one !== removing).map(wanted), { [removing.id]: to })}
        />
      )}
    </section>
  );
}

type TEditProps = {
  /** Without one it is new. */
  status?: TDepartmentStatus;
  standards: TDepartmentStatus[];
  close: () => void;
  save: (name: TWantedStatus["name"], standard: TWantedStatus["standard"]) => Promise<void>;
};

function EditDialog({ status, standards, close, save }: TEditProps) {
  const { t } = useTranslation();
  const [name, setName] = useState({ en: status?.name.en ?? "", ar: status?.name.ar ?? "" });
  const [standard, setStandard] = useState<TWantedStatus["standard"]>(status?.standard ?? "in_progress");
  const names = trimNames(name);
  return (
    <StatusDialog
      title={t(status ? "pz-statuses:requests.rename" : "pz-statuses:add_status")}
      label={t("save")}
      close={close}
      disabled={!names.en && !names.ar}
      save={async () => {
        await save(names, standard);
        close();
      }}
    >
      <NameFields value={name} onChange={setName} />
      {!status && (
        <SelectField
          size="lg"
          label={t("pz-statuses:requests.means")}
          hint={t("pz-statuses:requests.means_hint")}
          value={standard}
          onValueChange={(next) => next && setStandard(next)}
          options={standards.map((one) => ({ value: one.standard, label: one.name.label }))}
        />
      )}
    </StatusDialog>
  );
}

type TRemoveProps = {
  status: TDepartmentStatus;
  choices: TDepartmentStatus[];
  close: () => void;
  save: (to: string) => Promise<void>;
};

function RemoveDialog({ status, choices, close, save }: TRemoveProps) {
  const { t } = useTranslation();
  const [to, setTo] = useState((choices.find(({ is_system }) => is_system) ?? choices[0]).id);
  return (
    <StatusDialog
      title={t("pz-statuses:delete_status")}
      label={t("pz-statuses:delete_status")}
      close={close}
      danger
      save={async () => {
        await save(to);
        close();
      }}
    >
      <p>{t("pz-statuses:remove_status_question", { status: isolated(status.name.label) })}</p>
      <SelectField
        size="lg"
        label={t("pz-statuses:requests.move_to")}
        value={to}
        onValueChange={(next) => next && setTo(next)}
        options={choices.map((one) => ({ value: one.id, label: one.name.label }))}
      />
    </StatusDialog>
  );
}
