// SPDX-License-Identifier: AGPL-3.0-only

import { TextButton } from "@makeplane/propel/components/text-button";
import { useTranslation } from "@plane/i18n";
import { PeopleAndRolesPanel } from "@/projectzero/access/people-and-roles";
import { label as inLanguage } from "@/projectzero/i18n/label";
import { useProjectZero } from "@/projectzero/store/use-projectzero";
import { questionsOf } from "./form-edit";
import { StepSummary } from "./step-summary";
import type { TBuilderTabProps } from "./tabs";

/**
 * Who sends, reads, resolves and approves requests of this type. Uses the shared "People and roles" view for live
 * grants and published step approvers, alongside a summary of the draft approval steps.
 */
export function PeopleTab({ type, language, problems, openTab }: TBuilderTabProps) {
  const { t } = useTranslation();
  const { peopleAndRoles } = useProjectZero();
  const { steps } = type.draft.chain;

  return (
    <div className="flex max-w-4xl flex-col gap-6 pb-10">
      {problems.some(({ code }) => code === "no_resolver") && (
        <p role="alert" className="text-body-xs-regular text-danger-primary">
          {t("pz-request-types:people.needs_resolver")}
        </p>
      )}
      <PeopleAndRolesPanel
        target={{ kind: "type", id: type.id, label: inLanguage(type.name, language) }}
        onOpenPlace={peopleAndRoles.open}
        onOpenApprovalSteps={() => openTab("approval")}
      />
      <section
        aria-labelledby="pz-who-approves"
        className="flex flex-col items-start gap-2 border-t border-subtle pt-5"
      >
        <h2 id="pz-who-approves" className="text-body-xs-medium text-secondary">
          {t("pz-request-types:people.approvers")}
        </h2>
        {steps.length > 0 ? (
          <StepSummary
            steps={steps}
            onlyWhen={type.draft.chain.only_when}
            questions={questionsOf(type.draft.form)}
            language={language}
          />
        ) : (
          <p className="text-body-xs-regular text-primary">{t("pz-request-types:approval.empty")}</p>
        )}
        <p className="flex flex-wrap items-baseline gap-x-2 text-body-xs-regular text-tertiary">
          {t("pz-request-types:people.approvers_hint")}
          <TextButton
            variant="primary"
            size="md"
            label={t("pz-request-types:people.open_approval")}
            onClick={() => openTab("approval")}
          />
        </p>
      </section>
    </div>
  );
}
