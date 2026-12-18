// SPDX-License-Identifier: AGPL-3.0-only

import { useMemo, useState } from "react";
import { observer } from "mobx-react";
import useSWR from "swr";
import { useTranslation } from "@plane/i18n";
import { renderFormattedPayloadDate } from "@plane/utils";
import { ProjectSelect } from "@/components/dropdowns/project/project-select";
import useDebounce from "@/hooks/use-debounce";
import { useUser } from "@/hooks/store/user";
import { FieldInput } from "@/orgdesk/components/forms/field-input";
import type { TFormQuestion } from "@/orgdesk/components/forms/types";
import type { TInputProps } from "@/orgdesk/fields/inputs/frame";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { templateService } from "@/orgdesk/services/template.service";
import type { TPayload, TTemplate, TUse } from "@/orgdesk/services/template.service";
import { PlanOutline } from "../plan-outline";
import { filled, questionOf, startValues, usesStart } from "../variables";

type Props = {
  template: TTemplate;
  /** The draft as it was last saved: the preview is worked out on the server from what it has. */
  doc: TPayload;
  revision: number;
  isSaved: boolean;
};

/** What the template would create with example values, which the person may change here. Nothing is made. */
export const PreviewPanel = observer(function PreviewPanel({ template, doc, revision, isSaved }: Props) {
  const { t } = useTranslation();
  const { data: me, projectsWithCreatePermissions } = useUser();
  const isProject = template.kind === "project";
  const [project, setProject] = useState<string | null>(null);
  const [start, setStart] = useState(() => renderFormattedPayloadDate(new Date()) ?? "");
  const [values, setValues] = useState<Record<string, unknown>>(() => startValues(doc.variables, me?.id));
  const questions = useMemo(
    () => doc.variables.map((variable) => ({ variable, question: questionOf(variable, (key) => t(key)) })),
    [doc.variables, t]
  );
  const asksStart = useMemo(() => usesStart(doc), [doc]);

  const made = doc.project?.kind === "list" ? "list" : "project";
  const body: TUse | null =
    isProject || project
      ? {
          ...(template.has_draft && { version: "draft" as const }),
          target: isProject ? { kind: made } : { project: project! },
          rows: [{ start: asksStart ? start || null : null, values: filled(values) }],
        }
      : null;
  const asked = useDebounce(body && JSON.stringify(body), 300);
  const { data, error } = useSWR(
    asked ? ["od-template-try", template.id, revision, asked] : null,
    () => templateService.preview(template.id, JSON.parse(asked!) as TUse),
    { keepPreviousData: true }
  );

  const startQuestion: TFormQuestion = {
    field_id: "od-template-try-start",
    type: "date",
    label: { en: t("od-templates:use.start"), ar: t("od-templates:use.start") },
    help: { en: t("od-templates:use.start_help"), ar: t("od-templates:use.start_help") },
    required: false,
    options: [],
  };

  const plan = () => {
    if (!body)
      return <p className="text-body-sm-regular text-tertiary">{t("od-templates:editor.preview.pick_project")}</p>;
    if (error)
      return (
        <p className="text-body-sm-regular text-danger-primary" role="alert">
          {(error as TOdError).message || t("od-templates:use.could_not_plan")}
        </p>
      );
    if (!data) return <p className="text-body-sm-regular text-tertiary">{t("od-templates:use.planning")}</p>;
    return (
      <>
        <PlanOutline plan={data.plan} />
        {data.plan.left_out.length > 0 && (
          <div className="flex flex-col gap-1 text-body-xs-regular text-secondary">
            <span className="text-body-xs-medium text-primary">{t("od-templates:use.left_out")}</span>
            {data.plan.left_out.map((one) => (
              <span key={`${one.at}:${one.what}`}>{one.why}</span>
            ))}
          </div>
        )}
      </>
    );
  };

  return (
    <div className="flex flex-col gap-4">
      {!isProject && (
        <div className="flex flex-col gap-1.5">
          <span className="text-body-sm-medium text-primary">{t("od-templates:use.project")}</span>
          <ProjectSelect
            value={project}
            onChange={setProject}
            filterOption={(id) => id in (projectsWithCreatePermissions ?? {})}
            placeholder={t("od-templates:use.choose_project")}
            variant="select-lg"
          />
        </div>
      )}
      {asksStart && (
        <FieldInput
          question={startQuestion}
          value={start}
          onChange={(value) => setStart(typeof value === "string" ? value : "")}
        />
      )}
      {questions.map(({ variable, question }) => (
        <FieldInput
          key={variable.key}
          question={question}
          projectId={project ?? undefined}
          value={values[variable.key] as TInputProps["value"]}
          onChange={(value: unknown) => setValues((now) => ({ ...now, [variable.key]: value }))}
        />
      ))}
      <section className="flex flex-col gap-3 rounded-md bg-layer-1 p-4" aria-label={t("od-templates:use.plan")}>
        <h3 className="text-body-sm-medium text-primary">{t("od-templates:use.plan")}</h3>
        {plan()}
      </section>
      <p className="text-body-xs-regular text-tertiary" aria-live="polite">
        {isSaved ? t("od-templates:editor.preview.nothing_saved") : t("od-templates:editor.preview.last_saved")}
      </p>
    </div>
  );
});
