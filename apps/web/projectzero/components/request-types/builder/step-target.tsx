// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useId, useState } from "react";
import { InputField } from "@makeplane/propel/components/input-field";
import { Switch } from "@makeplane/propel/components/switch";
import { SelectField } from "@makeplane/propel/components/select-field";
import { useTranslation } from "@plane/i18n";
import { listOf } from "@/projectzero/components/personal-tasks/schedule";
import { useApprovalDuration } from "@/projectzero/components/requests/approvals/duration";
import { isolated } from "@/projectzero/i18n/label";
import type { TChainStep } from "../types";
import { changedTarget, TARGET_UNIT_MINUTES, targetMinutes } from "./chain";
import type { TTargetUnit } from "./chain";

type Props = {
  step: TChainStep;
  alternativeNames: string[];
  department: string | undefined;
  onChange: (step: Partial<TChainStep>) => void;
  problem?: string;
};

export function StepTarget({ step, alternativeNames, department, onChange, problem }: Props) {
  const { t, currentLocale } = useTranslation();
  const duration = useApprovalDuration();
  const switchHelp = useId();
  const minutes = step.target?.minutes;
  const [unit, setUnit] = useState<TTargetUnit>(minutes && minutes % TARGET_UNIT_MINUTES.days === 0 ? "days" : "hours");
  const [typed, setTyped] = useState<string | null>(null);
  const [invalid, setInvalid] = useState(false);
  const amount = typed ?? (minutes ? String(Number((minutes / TARGET_UNIT_MINUTES[unit]).toFixed(4))) : "");
  const named = listOf(alternativeNames.map(isolated), currentLocale);
  const fallback = department
    ? t("pz-request-types:approval.handover.department_managers", { department: isolated(department) })
    : t("pz-request-types:approval.handover.managers");

  const saveTarget = () => {
    if (typed === null) return;
    const parsed = targetMinutes(typed, unit);
    if (typed.trim() && parsed === null) {
      setInvalid(true);
      return;
    }
    setTyped(null);
    if (parsed !== (minutes ?? null)) onChange(changedTarget(parsed));
  };
  const help = !minutes
    ? t("pz-request-types:approval.handover.needs_target")
    : t(step.hand_over ? "pz-request-types:approval.handover.about" : "pz-request-types:approval.handover.off", {
        duration: duration(minutes),
        audience: named || fallback,
      });

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap items-start gap-2">
        <InputField
          label={t("pz-request-types:approval.target.label")}
          orientation="vertical"
          size="md"
          inputMode="decimal"
          dir="ltr"
          value={amount}
          error={invalid ? t("pz-request-types:approval.target.invalid") : undefined}
          onChange={(event) => {
            setTyped(event.target.value);
            setInvalid(false);
          }}
          onBlur={saveTarget}
          onKeyDown={(event) => {
            if (event.key === "Enter") event.currentTarget.blur();
          }}
        />
        <SelectField<TTargetUnit>
          size="md"
          width="fit"
          label={t("pz-request-types:approval.target.unit")}
          value={unit}
          onValueChange={(next) => next && setUnit(next)}
          options={(["hours", "days"] as const).map((key) => ({
            value: key,
            label: t(`pz-request-types:approval.target.${key}`),
          }))}
        />
      </div>
      <p className="text-caption-md-regular text-secondary">
        {minutes
          ? t("pz-request-types:approval.target.about", {
              reminder: duration(minutes / 2),
              late: duration(minutes),
            })
          : t("pz-request-types:approval.target.optional")}
      </p>
      <label className="flex items-center gap-2 text-body-xs-medium">
        <Switch
          size="sm"
          disabled={!minutes}
          checked={!!step.hand_over && !!minutes}
          aria-describedby={switchHelp}
          onCheckedChange={(hand_over) => onChange({ hand_over })}
        />
        {t("pz-request-types:approval.handover.label")}
      </label>
      <p
        id={switchHelp}
        className={problem ? "text-caption-md-regular text-danger-primary" : "text-caption-md-regular text-secondary"}
      >
        {problem ?? help}
      </p>
    </div>
  );
}
