// SPDX-License-Identifier: AGPL-3.0-only

import useSWR from "swr";
import { TextButton } from "@makeplane/propel/components/text-button";
import { useTranslation } from "@plane/i18n";
import { accessService } from "@/orgdesk/services/access.service";
import type { TGrantRow } from "@/orgdesk/services/access.service";
import { StepSummary } from "./step-summary";
import type { TBuilderTabProps } from "./tabs";

/**
 * Who sends, reads and resolves the requests of the type: roles on it, its folder and its department. Read-only here;
 * the window "People and roles" changes them.
 */
export function PeopleTab({ type, language, problems, openTab }: TBuilderTabProps) {
  const { t } = useTranslation();
  const { data, error } = useSWR(["od-grants", "type", type.id], () => accessService.peopleAndRoles({ type: type.id }));
  const { steps } = type.draft.chain;
  const rows = data?.results.filter(({ source }) => source.kind !== "step") ?? [];

  const sourceOf = ({ source }: TGrantRow) =>
    source.kind === "above" && source.place
      ? t("od-request-types:people.from", { place: source.place.label ?? t(`od-roles:kind.${source.place.kind}`) })
      : t("od-request-types:people.here");

  return (
    <div className="flex max-w-2xl flex-col gap-6 pb-10">
      <p className="text-body-xs-regular text-secondary">{t("od-request-types:people.by_roles")}</p>
      {problems.some(({ code }) => code === "no_resolver") && (
        <p role="alert" className="text-body-xs-regular text-danger-primary">
          {t("od-request-types:people.needs_resolver")}
        </p>
      )}
      {error && <p className="text-body-xs-regular text-tertiary">{t("od-request-types:people.not_yours")}</p>}
      {rows.length > 0 && (
        <ul className="flex flex-col divide-y divide-subtle rounded-lg border border-subtle">
          {rows.map((row) => (
            <li
              key={row.id ?? `${row.source.kind}:${row.role.id}`}
              className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 px-3 py-2"
            >
              <span className="min-w-0 text-body-xs-medium text-primary">
                <bdi>{row.audience.map(({ label }) => label).join(", ")}</bdi>
              </span>
              <span className="text-body-xs-regular text-secondary">
                <bdi>{row.role.name.label}</bdi> · {sourceOf(row)}
                {!row.opens_requests && <> · {t("od-request-types:people.opens_no_requests")}</>}
              </span>
            </li>
          ))}
        </ul>
      )}
      {data && rows.length === 0 && (
        <p className="text-body-xs-regular text-primary">{t("od-request-types:people.nobody")}</p>
      )}
      <section aria-labelledby="od-who-approves" className="flex flex-col items-start gap-2">
        <h2 id="od-who-approves" className="text-body-xs-medium text-secondary">
          {t("od-request-types:people.approvers")}
        </h2>
        {steps.length > 0 ? (
          <StepSummary steps={steps} language={language} />
        ) : (
          <p className="text-body-xs-regular text-primary">{t("od-request-types:approval.empty")}</p>
        )}
        <p className="flex flex-wrap items-baseline gap-x-2 text-body-xs-regular text-tertiary">
          {t("od-request-types:people.approvers_hint")}
          <TextButton
            variant="primary"
            size="md"
            label={t("od-request-types:people.open_approval")}
            onClick={() => openTab("approval")}
          />
        </p>
      </section>
    </div>
  );
}
