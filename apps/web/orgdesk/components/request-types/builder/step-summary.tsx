// SPDX-License-Identifier: AGPL-3.0-only

import { observer } from "mobx-react";
import { useTranslation } from "@plane/i18n";
import { label as inLanguage } from "@/orgdesk/i18n/label";
import type { TChainStep } from "../types";
import type { TBuilderLanguage } from "./texts-input";
import { useApprovers } from "./use-approvers";

/** The approval steps to read: the name of each and who decides. */
export const StepSummary = observer(function StepSummary(props: { steps: TChainStep[]; language: TBuilderLanguage }) {
  const { steps, language } = props;
  const { t } = useTranslation();
  const { describeStep } = useApprovers();
  return (
    <ol className="flex flex-col gap-2 text-body-xs-regular">
      {steps.map((step, at) => (
        <li key={step.key} className="flex gap-2">
          <span className="text-tertiary tabular-nums">{at + 1}</span>
          <span className="min-w-0">
            <span className="block text-body-xs-medium text-primary">
              <bdi>{inLanguage(step.name, language) || t("od-request-types:approval.no_name")}</bdi>
            </span>
            <span className="text-secondary">{describeStep(step)}</span>
          </span>
        </li>
      ))}
    </ol>
  );
});
