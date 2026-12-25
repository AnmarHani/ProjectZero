// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useMemo, useState, useRef } from "react";
import { observer } from "mobx-react";
import { InputField } from "@makeplane/propel/components/input-field";
import { SelectField } from "@makeplane/propel/components/select-field";
import { useTranslation } from "@plane/i18n";
import { renderFormattedPayloadDate } from "@plane/utils";
import { ProjectSelect } from "@/components/dropdowns/project/project-select";
import { useTree } from "@/projectzero/places/use-tree";
import { useProjectWords } from "@/projectzero/places/new-project";
import { useUser } from "@/hooks/store/user";
import { FieldInput } from "@/projectzero/components/forms/field-input";
import type { TFormQuestion } from "@/projectzero/components/forms/types";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import type { TPayload, TRuleAsk, TTemplate, TUse } from "@/projectzero/services/template.service";
import { useCatalog } from "../fields/catalog";
import { TemplatePlan } from "../plan-outline";
import { usesStart } from "../variables";
import { defaults, toBody, restoreExamples, storeExamples, previewKey } from "../use/values";
import { usePlan, useDateDefaults } from "../use/use-plan";
import { VariableForm } from "../use/variable-form";
import { templateProjects, templateDestinations, templateTarget } from "../groups";

type Props = {
  template: TTemplate;
  onSample: (example: TRuleAsk["sample"]) => void;
  /** The draft as it was last saved: the preview is worked out on the server from what it has. */
  doc: TPayload;
  revision: number;
  isSaved: boolean;
};

/** What the template would create with example values, which the person may change here. Nothing is made. */
export const PreviewPanel = observer(function PreviewPanel({ template, doc, revision, isSaved, onSample }: Props) {
  const { t } = useTranslation();
  const { data: me, projectsWithCreatePermissions } = useUser();
  const isProject = template.kind === "project";
  const { project: chosen, setProject } = useCatalog();
  const [start, setStart] = useState(() => renderFormattedPayloadDate(new Date()) ?? "");
  const storage = me?.id ? previewKey(me.id, template.id) : null;
  const [examples] = useState(() => {
    try {
      return restoreExamples(doc.variables, storage && localStorage.getItem(storage));
    } catch {
      return {};
    }
  });
  const [values, setValues] = useState<Record<string, unknown>>(() => ({
    ...defaults(doc.variables, me?.id),
    ...examples,
  }));
  const editedKeys = useRef(new Set(Object.keys(examples)));
  const save = (key: string, value: unknown) => {
    editedKeys.current.add(key);
    const next = { ...values, [key]: value };
    setValues(next);
    try {
      if (storage)
        localStorage.setItem(
          storage,
          storeExamples(
            doc.variables,
            Object.fromEntries(Object.entries(next).filter(([name]) => editedKeys.current.has(name)))
          )
        );
    } catch {
      /* A blocked storage area does not prevent previews. */
    }
  };
  const asksStart = useMemo(() => usesStart(doc), [doc]);

  useDateDefaults(doc.variables, asksStart ? start : null, editedKeys.current, setValues);
  useEffect(() => {
    const dates = doc.variables.filter((variable) => variable.type === "date");
    onSample({ start: asksStart ? start : undefined, values: toBody(dates, values) });
  }, [doc.variables, values, start, asksStart, onSample]);
  const made = doc.project?.kind === "list" ? "list" : "project";
  const { tree } = useTree();
  const allowedProjects = templateProjects(template.kind, tree, projectsWithCreatePermissions);
  const project = template.kind === "cycle" && (!chosen || !allowedProjects.has(chosen)) ? null : chosen;
  const words = useProjectWords({ kind: made });
  const places = templateDestinations(tree, made, t("pz-templates:use.place_shared"));
  const [where, setWhere] = useState<string | null>(null);
  const place =
    places.find((option) => option.value === where)?.value ?? (places.length === 1 ? places[0].value : null);
  const [identifier, setIdentifier] = useState("");
  const target = isProject ? (place ? templateTarget(place, made) : null) : project ? { project } : null;
  const body: TUse | null = target && {
    ...(template.has_draft && { version: "draft" as const }),
    target,
    rows: [
      {
        start: asksStart ? start || null : null,
        values: toBody(doc.variables, values),
        ...(isProject && { project: { identifier } }),
      },
    ],
  };
  const { plan: preview, problems, error } = usePlan(template.id, body, revision);

  const startQuestion: TFormQuestion = {
    field_id: "pz-template-try-start",
    type: "date",
    label: { en: t("pz-templates:use.start"), ar: t("pz-templates:use.start") },
    help: { en: t("pz-templates:use.start_help"), ar: t("pz-templates:use.start_help") },
    required: false,
    options: [],
  };

  const plan = () => {
    if (!body)
      return (
        <p className="text-body-sm-regular text-tertiary">
          {t(isProject ? "pz-templates:use.pick_place" : "pz-templates:editor.preview.pick_project")}
        </p>
      );
    if (error)
      return (
        <p className="text-body-sm-regular text-danger-primary" role="alert">
          {(error as TPzError).message || t("pz-templates:use.could_not_plan")}
        </p>
      );
    if (!preview) return <p className="text-body-sm-regular text-tertiary">{t("pz-templates:use.planning")}</p>;
    return (
      <>
        <TemplatePlan projectId={project} plan={preview} payload={doc} values={values} />
        {preview.left_out.length > 0 && (
          <div className="flex flex-col gap-1 text-body-xs-regular text-secondary">
            <span className="text-body-xs-medium text-primary">{t("pz-templates:use.left_out")}</span>
            {[...new Set(preview.left_out.map((one) => one.why))].map((why) => (
              <span key={why}>{why}</span>
            ))}
          </div>
        )}
      </>
    );
  };

  return (
    <div className="flex flex-col gap-4">
      {isProject && (
        <>
          <SelectField
            label={t("pz-templates:use.place")}
            size="lg"
            value={place}
            options={places}
            onValueChange={(value) => setWhere(value || null)}
            placeholder={t("pz-templates:use.choose_place")}
          />
          <InputField
            orientation="vertical"
            size="lg"
            label={words.id}
            value={identifier}
            dir="ltr"
            maxLength={12}
            onChange={(event) => setIdentifier(event.target.value.toUpperCase().replace(/[^A-Z0-9]/g, ""))}
            error={problems.find((one) => one.at === "project.identifier")?.message}
          />
        </>
      )}
      {!isProject && (
        <div className="flex flex-col gap-1.5">
          <span className="text-body-sm-medium text-primary">{t("pz-templates:use.project")}</span>
          <ProjectSelect
            value={project}
            onChange={setProject}
            filterOption={(id) => allowedProjects.has(id)}
            placeholder={t("pz-templates:use.choose_project")}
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
      <VariableForm variables={doc.variables} projectId={project} values={values} problems={problems} onChange={save} />
      <section className="flex flex-col gap-3 rounded-md bg-layer-1 p-4" aria-label={t("pz-templates:use.plan")}>
        <h3 className="text-body-sm-medium text-primary">{t("pz-templates:use.plan")}</h3>
        {plan()}
      </section>
      <p className="text-body-xs-regular text-tertiary" aria-live="polite">
        {isSaved ? t("pz-templates:editor.preview.nothing_saved") : t("pz-templates:editor.preview.last_saved")}
      </p>
    </div>
  );
});
