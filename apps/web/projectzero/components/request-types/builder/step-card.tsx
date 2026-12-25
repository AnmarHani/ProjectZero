// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { InputField } from "@makeplane/propel/components/input-field";
import { RadioGroupField, RadioGroupFieldOption } from "@makeplane/propel/components/radio-group-field";
import { useTranslation } from "@plane/i18n";
import { useFillMark } from "@/projectzero/ai/fill-marks";
import { ProjectZeroAudiencePicker } from "@/projectzero/components/audience-picker";
import { label as inLanguage } from "@/projectzero/i18n/label";
import type { TChainStep, TQuestion } from "../types";
import { reachesSeveral, toAlternatives, toApprovers } from "./chain";
import { MoveMenu } from "./move-menu";
import { OnlyWhen } from "./only-when";
import { StepTarget } from "./step-target";
import { textsInput } from "./texts-input";
import type { TBuilderLanguage } from "./texts-input";
import { useApprovers } from "./use-approvers";

type Props = {
  step: TChainStep;
  number: number;
  departmentId: string;
  language: TBuilderLanguage;
  onChange: (values: Partial<TChainStep>) => void;
  /** Null when the step is already the first or the last one. */
  onUp: (() => void) | null;
  onDown: (() => void) | null;
  onRemove: () => void;
  /** Codes of what keeps it from being published. */
  problems: string[];
  /** Of the form, for the condition of the step. */
  questions: TQuestion[];
  conditionProblem?: string;
  /** A new step takes the cursor. */
  isNew: boolean;
};

export const StepCard = observer(function StepCard(props: Props) {
  const { step, number, departmentId, language, onChange, onUp, onDown, onRemove, problems, isNew } = props;
  const { questions, conditionProblem } = props;
  const { t } = useTranslation();
  const { entriesOf, departmentName } = useApprovers();
  const isProposed = useFillMark(step.key, language);
  const alternatives = entriesOf(step.alternative ?? []);

  const problemIn = (codes: string[]) => {
    const code = codes.find((one) => problems.includes(one));
    return code && t(`pz-request-types:problem.${code}`);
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
        <legend className="sr-only">{t("pz-request-types:approval.step", { number })}</legend>
        <InputField
          {...textsInput(step.name, language, (name) => onChange({ name }))}
          type="text"
          size="lg"
          orientation="vertical"
          label={t("pz-request-types:approval.name")}
          hint={
            isProposed ? t("pz-ai:fill.proposed") : number === 1 ? t("pz-request-types:approval.name_hint") : undefined
          }
          error={problemIn(["step_without_name", "too_long"])}
          // oxlint-disable-next-line jsx-a11y/no-autofocus -- the person has just asked for it
          autoFocus={isNew}
        />
        <ProjectZeroAudiencePicker
          label={t("pz-request-types:approval.who")}
          error={problemIn(["step_without_approver", "approver_gone"])}
          kinds={["role", "person", "team"]}
          value={entriesOf(step.approvers)}
          onChange={(entries) => onChange({ approvers: toApprovers(entries) })}
        />
        {reachesSeveral(step) && (
          <RadioGroupField<TChainStep["rule"]>
            name={`rule-${step.key}`}
            size="lg"
            density="compact"
            orientation="horizontal"
            label={t("pz-request-types:approval.rule")}
            value={step.rule}
            onValueChange={(rule) => onChange({ rule })}
          >
            <RadioGroupFieldOption value="all" label={t("pz-request-types:approval.all")} />
            <RadioGroupFieldOption value="any" label={t("pz-request-types:approval.any")} />
          </RadioGroupField>
        )}
        <ProjectZeroAudiencePicker
          label={t("pz-request-types:approval.alternative.label")}
          hint={t("pz-request-types:approval.alternative.about")}
          error={problemIn(["approver_gone"])}
          kinds={["person", "team"]}
          value={alternatives}
          onChange={(entries) => onChange({ alternative: toAlternatives(entries) })}
        />
        <StepTarget
          step={step}
          alternativeNames={alternatives.map(({ label }) => label)}
          department={departmentName(departmentId)}
          onChange={onChange}
          problem={problemIn(["hand_over_needs_target"])}
        />
        <OnlyWhen
          what="step"
          value={step.only_when}
          onChange={(only_when) => onChange({ only_when })}
          offered={questions}
          all={questions}
          language={language}
          error={conditionProblem}
        />
      </fieldset>
      <MoveMenu
        label={t("pz-request-types:more", {
          name: inLanguage(step.name, language) || t("pz-request-types:approval.step", { number }),
        })}
        onUp={onUp}
        onDown={onDown}
        remove={{ label: t("pz-request-types:approval.remove"), onClick: onRemove }}
      />
    </li>
  );
});
