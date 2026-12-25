// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { observer } from "mobx-react";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { CheckboxField } from "@makeplane/propel/components/checkbox-field";
import { InputField } from "@makeplane/propel/components/input-field";
import { useTranslation } from "@plane/i18n";
import { useMember } from "@/hooks/store/use-member";
import { useWorkspace } from "@/hooks/store/use-workspace";
import { useUser } from "@/hooks/store/user";
import { CouldNotLoad } from "@/projectzero/components/could-not-load";
import { ProjectZeroManagerSelect } from "@/projectzero/people/manager-select";
import type { TPersonRef } from "@/projectzero/services/people.service";
import { setupService } from "@/projectzero/services/setup.service";
import type { TReadyDepartment } from "@/projectzero/services/setup.service";
import { unitService } from "@/projectzero/services/unit.service";
import { useReloadAccess } from "@/projectzero/store/use-access";
import { Choice } from "../guide/choice";
import { StepFrame } from "../guide/step-frame";
import type { TStepProps } from "../guide/step-frame";
import { StepLoader } from "../guide/step-loader";

type TBox = { key: string; name: string; types: string[]; isNew: boolean };

/** The departments that answer requests. A ready one comes with request types that work at once. */
export const DepartmentsStep = observer(function DepartmentsStep({ nav }: TStepProps) {
  const { t, currentLocale } = useTranslation();
  const { data: user } = useUser();
  const { workspace } = useMember();
  const reloadAccess = useReloadAccess();
  const ready = useSWR(["pz-ready-departments", currentLocale], setupService.readyDepartments, {
    revalidateOnFocus: false,
  });
  const existing = useSWR(["pz-units", "departments"], () => unitService.list("departments"));
  const [chosen, setChosen] = useState<string[]>([]);
  const [own, setOwn] = useState<string[]>([]);
  const [typed, setTyped] = useState("");
  const [withTypes, setWithTypes] = useState(true);
  const [manager, setManager] = useState<TPersonRef | null>(null);

  if (ready.error || existing.error)
    return (
      <CouldNotLoad
        title={t("pz-setup:could_not_load")}
        retry={() => Promise.all([ready.mutate(), existing.mutate()])}
      />
    );
  if (!ready.data || !existing.data || !user) return <StepLoader />;

  const wanted = ready.data.filter(({ key }) => chosen.includes(key));
  const isAlone = (workspace.workspaceMemberIds ?? []).length < 2;
  const count = wanted.length + own.length;

  const add = () => {
    const name = typed.trim();
    if (name && !own.includes(name)) setOwn([...own, name]);
    setTyped("");
  };
  const save = async () => {
    if (count === 0) return;
    const by = { manager: manager?.id ?? user.id };
    await setupService.addDepartments(
      [...wanted.map(({ key }) => ({ key, ...by })), ...own.map((name) => ({ name, ...by }))],
      withTypes
    );
    await Promise.all([ready.mutate(), existing.mutate(), reloadAccess()]);
  };

  const boxes: TBox[] = [
    ...existing.data.map(({ id, name }) => ({ key: id, name: name.label, types: [], isNew: false })),
    ...wanted.map(({ key, name, types }) => ({ key, name, types: withTypes ? types : [], isNew: true })),
    ...own.map((name) => ({ key: `own-${name}`, name, types: [], isNew: true })),
  ];

  return (
    <StepFrame
      nav={nav}
      title={t("pz-setup:steps.departments.title")}
      about={t("pz-setup:steps.departments.about")}
      onContinue={save}
      continueLabel={count > 0 ? t("pz-setup:steps.departments.add_all", { count }) : undefined}
      stage={<DepartmentsPicture boxes={boxes} />}
    >
      <div
        role="group"
        aria-label={t("pz-setup:steps.departments.ready")}
        className="grid grid-cols-1 gap-2.5 sm:grid-cols-2"
      >
        {ready.data.map((one: TReadyDepartment) => (
          <Choice
            key={one.key}
            kind="many"
            title={one.name}
            text={one.is_there ? t("pz-setup:steps.departments.there") : undefined}
            disabled={one.is_there}
            isChosen={one.is_there || chosen.includes(one.key)}
            onChoose={() =>
              setChosen(chosen.includes(one.key) ? chosen.filter((key) => key !== one.key) : [...chosen, one.key])
            }
          />
        ))}
        {own.map((name) => (
          <Choice
            key={name}
            kind="many"
            title={name}
            isChosen
            onChoose={() => setOwn(own.filter((one) => one !== name))}
          />
        ))}
      </div>
      <div className="flex items-end gap-2">
        <div className="min-w-0 flex-1">
          <InputField
            size="lg"
            orientation="vertical"
            maxLength={255}
            label={t("pz-setup:steps.departments.own")}
            value={typed}
            onChange={(event) => setTyped(event.target.value)}
            onKeyDown={(event) => {
              if (event.key !== "Enter" || !typed.trim()) return;
              event.preventDefault();
              add();
            }}
          />
        </div>
        <Button
          variant="secondary"
          size="lg"
          stretch="auto"
          label={t("pz-setup:add")}
          disabled={!typed.trim()}
          onClick={add}
        />
      </div>
      <CheckboxField
        size="md"
        label={t("pz-setup:steps.departments.with_types")}
        description={t("pz-setup:steps.departments.with_types_about")}
        checked={withTypes}
        onCheckedChange={setWithTypes}
      />
      {!isAlone && count > 0 && (
        <ProjectZeroManagerSelect
          value={manager ?? { id: user.id, display_name: user.display_name }}
          onChange={setManager}
          hint={t("pz-setup:steps.departments.manager_about")}
        />
      )}
    </StepFrame>
  );
});

/** The organization with its departments. A new one comes with the requests that people can send to it. */
const DepartmentsPicture = observer(function DepartmentsPicture({ boxes }: { boxes: TBox[] }) {
  const { t } = useTranslation();
  const { currentWorkspace } = useWorkspace();
  return (
    <div
      role="img"
      aria-label={t("pz-setup:steps.departments.picture", { count: boxes.length })}
      className="flex flex-col items-center"
    >
      <p className="max-w-full truncate rounded-lg bg-accent-primary px-6 py-3 text-body-md-semibold text-on-color">
        {currentWorkspace?.name}
      </p>
      <span className="h-6 w-0.5 bg-layer-3" />
      {boxes.length === 0 ? (
        <p className="rounded-lg border-2 border-dashed border-strong px-8 py-6 text-body-sm-regular text-tertiary">
          {t("pz-setup:steps.departments.nothing")}
        </p>
      ) : (
        <ul className="grid w-full grid-cols-2 gap-3 lg:grid-cols-3">
          {boxes.map(({ key, name, types, isNew }) => (
            <li
              key={key}
              className="pz-arrive flex min-w-0 flex-col gap-2 rounded-lg bg-surface-1 p-3 shadow-raised-100"
            >
              <span className="flex min-w-0 items-center gap-2">
                <span className={`size-2.5 shrink-0 rounded-full ${isNew ? "bg-[#f0a92e]" : "bg-accent-primary"}`} />
                <span className="truncate text-body-xs-semibold text-primary">{name}</span>
              </span>
              {types.map((type) => (
                <span
                  key={type}
                  className="truncate rounded bg-layer-2 px-2 py-1 text-caption-sm-regular text-secondary"
                >
                  {type}
                </span>
              ))}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
});
