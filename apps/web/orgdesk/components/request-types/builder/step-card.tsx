// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { InputField } from "@makeplane/propel/components/input-field";
import { RadioGroupField, RadioGroupFieldOption } from "@makeplane/propel/components/radio-group-field";
import { useTranslation } from "@plane/i18n";
import { useFillMark } from "@/orgdesk/ai/fill-marks";
import { OrgdeskAudiencePicker } from "@/orgdesk/components/audience-picker";
import { label as inLanguage } from "@/orgdesk/i18n/label";
import type { TChainStep } from "../types";
import { reachesSeveral, toApprovers } from "./chain";
import { MoveMenu } from "./move-menu";
import { textsInput } from "./texts-input";
import type { TBuilderLanguage } from "./texts-input";
import { useApprovers } from "./use-approvers";

type Props = {
  step: TChainStep;
  number: number;
  language: TBuilderLanguage;
  onChange: (values: Partial<TChainStep>) => void;
  /** Null when the step is already the first or the last one. */
  onUp: (() => void) | null;
  onDown: (() => void) | null;
  onRemove: () => void;
  /** Codes of what keeps it from being published. */
  problems: string[];
  /** A new step takes the cursor. */
  isNew: boolean;
};

export const StepCard = observer(function StepCard(props: Props) {
  const { step, number, language, onChange, onUp, onDown, onRemove, problems, isNew } = props;
  const { t } = useTranslation();
  const { entriesOf } = useApprovers();
  const isProposed = useFillMark(step.key, language);

  const problemIn = (codes: string[]) => {
    const code = codes.find((one) => problems.includes(one));
    return code && t(`od-request-types:problem.${code}`);
  };

  return (
    <li className="flex gap-3 rounded-lg border border-subtle bg-surface-1 p-4">
      <span
        aria-hidden
        className="grid size-6 shrink-0 place-items-center rounded-full bg-layer-1 text-caption-md-medium text-secondary"
      >
        {number}
      </span>
      <fieldset className="flex min-w-0 flex-1 flex-col gap-4">
        <legend className="sr-only">{t("od-request-types:approval.step", { number })}</legend>
        <InputField
          {...textsInput(step.name, language, (name) => onChange({ name }))}
          type="text"
          size="lg"
          orientation="vertical"
          label={t("od-request-types:approval.name")}
          hint={
            isProposed ? t("od-ai:fill.proposed") : number === 1 ? t("od-request-types:approval.name_hint") : undefined
          }
          error={problemIn(["step_without_name", "too_long"])}
          // oxlint-disable-next-line jsx-a11y/no-autofocus -- the person has just asked for it
          autoFocus={isNew}
        />
        <OrgdeskAudiencePicker
          label={t("od-request-types:approval.who")}
          error={problemIn(["step_without_approver", "approver_gone"])}
          kinds={["role", "person", "team"]}
          value={entriesOf(step)}
          onChange={(entries) => onChange({ approvers: toApprovers(entries) })}
        />
        {reachesSeveral(step) && (
          <RadioGroupField<TChainStep["rule"]>
            name={`rule-${step.key}`}
            size="lg"
            density="compact"
            orientation="horizontal"
            label={t("od-request-types:approval.rule")}
            value={step.rule}
            onValueChange={(rule) => onChange({ rule })}
          >
            <RadioGroupFieldOption value="all" label={t("od-request-types:approval.all")} />
            <RadioGroupFieldOption value="any" label={t("od-request-types:approval.any")} />
          </RadioGroupField>
        )}
      </fieldset>
      <MoveMenu
        label={t("od-request-types:more", {
          name: inLanguage(step.name, language) || t("od-request-types:approval.step", { number }),
        })}
        onUp={onUp}
        onDown={onDown}
        remove={{ label: t("od-request-types:approval.remove"), onClick: onRemove }}
      />
    </li>
  );
});
