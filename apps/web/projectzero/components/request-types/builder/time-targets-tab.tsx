// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useState } from "react";
import { InputField } from "@makeplane/propel/components/input-field";
import { ISSUE_PRIORITIES } from "@plane/constants";
import { useTranslation } from "@plane/i18n";
import { useAccess } from "@/projectzero/store/use-access";
import type { TBuilderTabProps } from "./tabs";
import { withGoal, workingMinutes } from "./time-targets";

const goals = ["response", "resolution"] as const;

type CellProps = { label: string; minutes?: number; onChange: (minutes: number | null) => void };

function Minutes({ label, minutes, onChange }: CellProps) {
  const { t } = useTranslation();
  const [typed, setTyped] = useState<string | null>(null);
  const invalid = typed !== null && workingMinutes(typed) === undefined;
  function commit() {
    if (typed === null) return;
    const value = workingMinutes(typed);
    if (value === undefined) return;
    if (value !== (minutes ?? null)) onChange(value);
    setTyped(null);
  }
  return (
    <InputField
      size="md"
      orientation="vertical"
      type="text"
      inputMode="numeric"
      dir="ltr"
      aria-label={label}
      value={typed ?? String(minutes ?? "")}
      onChange={(event) => setTyped(event.target.value)}
      error={invalid ? t("pz-request-types:targets.invalid") : undefined}
      onBlur={commit}
      onKeyDown={(event) => {
        if (event.key === "Enter") event.currentTarget.blur();
        if (event.key === "Escape") setTyped(null);
      }}
    />
  );
}

export function TimeTargetsTab({ type, readOnly, change }: TBuilderTabProps) {
  const { t } = useTranslation();
  const { can } = useAccess();
  const editable = !readOnly && can("dept.settings.manage", { department: type.department_id });
  return (
    <div className="flex max-w-2xl flex-col gap-3 pb-10 text-body-xs-regular text-secondary">
      <p>{t("pz-request-types:targets.about")}</p>
      {readOnly && <p className="rounded-md bg-layer-1 p-3">{t("pz-request-types:form.larger_screen")}</p>}
      <table aria-label={t("pz-request-types:tab.targets")} className="w-full table-fixed text-start text-primary">
        <thead>
          <tr className="border-b border-subtle">
            <th scope="col" className="w-1/4 py-2 text-start text-body-xs-medium">
              {t("pz-request-types:targets.priority")}
            </th>
            {goals.map((goal) => (
              <th key={goal} scope="col" className="px-2 py-2 text-start text-body-xs-medium">
                {t(`pz-request-types:targets.${goal}`)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-subtle">
          {ISSUE_PRIORITIES.map(({ key }) => {
            const priority = t(`pz-filters:priority.${key}`);
            return (
              <tr key={key}>
                <th scope="row" className="py-3 text-start text-body-xs-medium">
                  {priority}
                </th>
                {goals.map((goal) => {
                  const minutes = type.draft.targets?.[key]?.[goal];
                  return (
                    <td key={goal} className="px-2 py-2 tabular-nums">
                      {editable ? (
                        <Minutes
                          label={t("pz-request-types:targets.minutes", {
                            goal: t(`pz-request-types:targets.${goal}`),
                            priority,
                          })}
                          minutes={minutes}
                          onChange={(value) => change({ draft: withGoal(type.draft, key, goal, value) })}
                        />
                      ) : (
                        (minutes ?? t("pz-request-types:targets.unset"))
                      )}
                    </td>
                  );
                })}
              </tr>
            );
          })}
        </tbody>
      </table>
      <p>{t("pz-request-types:targets.clock")}</p>
    </div>
  );
}
