// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { useTranslation } from "@plane/i18n";
import { listOf } from "@/projectzero/components/personal-tasks/schedule";
import { useApprovalDuration } from "@/projectzero/components/requests/approvals/duration";
import { isolated, label as inLanguage } from "@/projectzero/i18n/label";
import type { TConditionTree } from "@/projectzero/components/condition-builder/types";
import { conditionText } from "../condition-text";
import { useOperands, withNamed } from "../operands";
import type { TChainStep, TQuestion } from "../types";
import { normalizedStep } from "./chain";
import type { TBuilderLanguage } from "./texts-input";
import { useApprovers } from "./use-approvers";

/** The approval steps to read: the name of each and who decides. */
export const StepSummary = observer(function StepSummary(props: {
  steps: TChainStep[];
  /** Of the whole chain. */
  onlyWhen?: TConditionTree;
  /** Of the form, which conditions ask about. */
  questions: TQuestion[];
  language: TBuilderLanguage;
  departmentId?: string;
}) {
  const { steps, onlyWhen, questions, language, departmentId } = props;
  const { t, currentLocale } = useTranslation();
  const { describeStep, entriesOf, departmentName } = useApprovers();
  const duration = useApprovalDuration();
  const department = departmentId && departmentName(departmentId);
  const fallback = department
    ? t("pz-request-types:approval.handover.department_managers", { department: isolated(department) })
    : t("pz-request-types:approval.handover.managers");
  const operands = useOperands()(questions, language);
  const condition = (tree: TConditionTree | undefined) =>
    tree && (
      <span className="block text-secondary">
        {t("pz-conditions:only_when")}:{" "}
        {conditionText(tree, withNamed(tree, operands, operands, t), { t, locale: currentLocale })}
      </span>
    );
  return (
    <div className="flex flex-col gap-2 text-body-xs-regular">
      {condition(onlyWhen)}
      <ol className="flex flex-col gap-2">
        {steps.map((stored, at) => {
          const step = normalizedStep(stored);
          const alternative = listOf(
            entriesOf(step.alternative ?? []).map(({ label }) => isolated(label)),
            currentLocale
          );
          const target = step.target && duration(step.target.minutes);
          return (
            <li key={step.key} className="flex gap-2">
              <span className="text-tertiary tabular-nums">{at + 1}</span>
              <span className="min-w-0">
                <span className="block text-body-xs-medium text-primary">
                  <bdi>{inLanguage(step.name, language) || t("pz-request-types:approval.no_name")}</bdi>
                </span>
                <span className="text-secondary">{describeStep(step)}</span>
                {condition(step.only_when)}
                {alternative && (
                  <span className="block text-secondary">
                    {t("pz-request-types:approval.alternative.summary", { audience: alternative })}
                  </span>
                )}
                {target && (
                  <span className="block text-secondary">
                    {t("pz-request-types:approval.target.summary", { duration: target })}
                  </span>
                )}
                {target && step.hand_over && (
                  <span className="block text-secondary">
                    {t("pz-request-types:approval.handover.about", {
                      duration: target,
                      audience: alternative || fallback,
                    })}
                  </span>
                )}
              </span>
            </li>
          );
        })}
      </ol>
    </div>
  );
});
