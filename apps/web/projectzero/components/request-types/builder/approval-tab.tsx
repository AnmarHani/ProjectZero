// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { AddOutline } from "@makeplane/propel/icons";
import { EmptyStateCompact } from "@plane/blocks/empty-state";
import { useTranslation } from "@plane/i18n";
import type { TChainStep } from "../types";
import { MOST_STEPS, moveStep, newStep, normalizedStep } from "./chain";
import { conditionProblem, isAboutCondition } from "./condition-problems";
import { questionsOf } from "./form-edit";
import { OnlyWhen } from "./only-when";
import { StepCard } from "./step-card";
import { StepSummary } from "./step-summary";
import type { TBuilderTabProps } from "./tabs";

/** Who has to approve a request before the department works on it, step by step. */
export function ApprovalTab({ type, change, language, problems, readOnly }: TBuilderTabProps) {
  const { t, currentLocale } = useTranslation();
  const [added, setAdded] = useState<string | null>(null);
  const steps = type.draft.chain.steps.map(normalizedStep);

  const { chain, form } = type.draft;
  const questions = questionsOf(form);

  const save = (next: TChainStep[]) => change({ draft: { ...type.draft, chain: { ...chain, steps: next } } });
  const wrongCondition = (key: string | undefined) => {
    const problem = problems.find((one) => one.key === key && isAboutCondition(one));
    return problem && conditionProblem(problem, type.draft, currentLocale, t);
  };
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
        title={t("pz-request-types:approval.empty")}
        description={t("pz-request-types:approval.empty_text")}
        rootClassName="max-w-2xl rounded-lg border border-dashed border-strong py-16"
        actions={
          readOnly ? [] : [{ label: t("pz-request-types:approval.add"), onClick: add, variant: "secondary" as const }]
        }
      />
    );

  return (
    <div className="flex max-w-2xl flex-col gap-4 pb-10">
      <p className="text-body-xs-regular text-secondary">{t("pz-request-types:approval.about")}</p>
      {readOnly ? (
        <>
          <p className="rounded-md bg-layer-1 p-3 text-body-xs-regular text-secondary">
            {t("pz-request-types:form.larger_screen")}
          </p>
          <StepSummary
            steps={steps}
            onlyWhen={chain.only_when}
            questions={questions}
            language={language}
            departmentId={type.department_id}
          />
        </>
      ) : (
        <>
          {(steps.length > 1 || chain.only_when) && (
            <div className="rounded-lg border border-subtle bg-surface-1 p-4">
              <p className="mb-2 text-body-xs-medium text-secondary">{t("pz-conditions:all_steps")}</p>
              <OnlyWhen
                what="chain"
                value={chain.only_when}
                onChange={(only_when) => change({ draft: { ...type.draft, chain: { ...chain, only_when } } })}
                offered={questions}
                all={questions}
                language={language}
                error={wrongCondition(undefined)}
              />
            </div>
          )}
          <ol className="flex flex-col gap-3">
            {steps.map((step, at) => (
              <StepCard
                key={step.key}
                step={step}
                number={at + 1}
                departmentId={type.department_id}
                language={language}
                onChange={(values) => save(steps.map((one) => (one.key === step.key ? { ...one, ...values } : one)))}
                onUp={move(step.key, -1)}
                onDown={move(step.key, 1)}
                onRemove={() => save(steps.filter((one) => one !== step))}
                problems={problems.filter(({ key }) => key === step.key).map(({ code }) => code)}
                questions={questions}
                conditionProblem={wrongCondition(step.key)}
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
              label={t("pz-request-types:approval.add")}
              disabled={steps.length >= MOST_STEPS}
              onClick={add}
            />
          </div>
        </>
      )}
    </div>
  );
}
