// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { AddOutline } from "@makeplane/propel/icons";
import { EmptyStateCompact } from "@plane/blocks/empty-state";
import { useTranslation } from "@plane/i18n";
import type { TChainStep } from "../types";
import { MOST_STEPS, moveStep, newStep } from "./chain";
import { StepCard } from "./step-card";
import { StepSummary } from "./step-summary";
import type { TBuilderTabProps } from "./tabs";

/** Who has to approve a request before the department works on it, step by step. */
export function ApprovalTab({ type, change, language, problems, readOnly }: TBuilderTabProps) {
  const { t } = useTranslation();
  const [added, setAdded] = useState<string | null>(null);
  const { steps } = type.draft.chain;

  const save = (next: TChainStep[]) => change({ draft: { ...type.draft, chain: { steps: next } } });
  const add = () => {
    const step = newStep();
    save([...steps, step]);
    setAdded(step.key);
  };
  const move = (key: string, by: -1 | 1) => {
    const next = moveStep(steps, key, by);
    return next && (() => save(next));
  };

  if (steps.length === 0)
    return (
      <EmptyStateCompact
        assetKey="template"
        title={t("od-request-types:approval.empty")}
        description={t("od-request-types:approval.empty_text")}
        rootClassName="max-w-2xl rounded-lg border border-dashed border-strong py-16"
        actions={
          readOnly ? [] : [{ label: t("od-request-types:approval.add"), onClick: add, variant: "secondary" as const }]
        }
      />
    );

  return (
    <div className="flex max-w-2xl flex-col gap-4 pb-10">
      <p className="text-body-xs-regular text-secondary">{t("od-request-types:approval.about")}</p>
      {readOnly ? (
        <>
          <p className="rounded-md bg-layer-1 p-3 text-body-xs-regular text-secondary">
            {t("od-request-types:form.larger_screen")}
          </p>
          <StepSummary steps={steps} language={language} />
        </>
      ) : (
        <>
          <ol className="flex flex-col gap-3">
            {steps.map((step, at) => (
              <StepCard
                key={step.key}
                step={step}
                number={at + 1}
                language={language}
                onChange={(values) => save(steps.map((one) => (one === step ? { ...step, ...values } : one)))}
                onUp={move(step.key, -1)}
                onDown={move(step.key, 1)}
                onRemove={() => save(steps.filter((one) => one !== step))}
                problems={problems.filter(({ key }) => key === step.key).map(({ code }) => code)}
                isNew={step.key === added}
              />
            ))}
          </ol>
          <div>
            <Button
              variant="secondary"
              size="md"
              stretch="auto"
              icon={<Icon icon={AddOutline} />}
              label={t("od-request-types:approval.add")}
              disabled={steps.length >= MOST_STEPS}
              onClick={add}
            />
          </div>
        </>
      )}
    </div>
  );
}
