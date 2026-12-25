// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useEffect, useRef, useState } from "react";
import type { UseFormReturn } from "react-hook-form";
import { format } from "date-fns";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import { DialogActions } from "@makeplane/propel/components/dialog";
import { SelectField } from "@makeplane/propel/components/select-field";
import { useTranslation } from "@plane/i18n";
import type { TProject } from "@plane/types";
import { useUser } from "@/hooks/store/user";
import { useTree } from "@/projectzero/places/use-tree";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import type { TNewPlace } from "@/projectzero/services/place.service";
import { templateService, type TTemplate, type TUse, type TVariable } from "@/projectzero/services/template.service";
import { DayField } from "@/projectzero/components/day-field";
import { TemplateChip } from "../from-template";
import {
  availableTemplateDestination,
  initialTemplateDestination,
  templateDestinations,
  templateTarget,
} from "../groups";
import { ManyButton } from "../many/launch";
import { TemplatePlan } from "../plan-outline";
import { useDateDefaults, usePlan } from "../use/use-plan";
import { defaults, toBody } from "../use/values";
import { VariableForm } from "../use/variable-form";
import { projectRow } from "./project-row";
import { type ProjectRunProps, useProjectRun } from "./use-project-run";

type Props = ProjectRunProps & {
  methods: UseFormReturn<TProject>;
  templateId?: string;
  place?: TNewPlace;
  formId: string;
};
const empty: TVariable[] = [];

/** Keep Plane's form mounted so picking another template or removing it never discards a typed value. */
export function useInProjectForm(props: Props) {
  const { templateId, methods, formId, place: initial, onClose } = props;
  const { t, currentLocale } = useTranslation();
  const { data: user } = useUser();
  const { tree } = useTree();
  const { submit, busy, run, offline, failure, clearFailure } = useProjectRun(props);
  const [id, setId] = useState(templateId ?? null);
  const [selected, setSelected] = useState<TTemplate | null>(null);
  const [kindOverride, setKind] = useState<TNewPlace["kind"] | undefined>(initial?.kind);
  const [destination, setDestination] = useState<string | null | undefined>(() => initialTemplateDestination(initial));
  const [start, setStart] = useState(() => format(new Date(), "yyyy-MM-dd"));
  const [values, setValues] = useState<Record<string, unknown>>({});
  const chosen = useRef(new Set<string>());
  const reading = useSWR(
    id && user ? ["pz-project-template", user.id, currentLocale, id] : null,
    () => templateService.read(id!),
    { revalidateOnFocus: false, shouldRetryOnError: false }
  );
  const template = reading.data?.id === id && !reading.error ? reading.data : undefined;
  const payload = template?.can.use && template.version && !template.hidden ? template.payload : null;
  const variables = payload?.variables ?? empty;
  const kind = kindOverride ?? payload?.project?.kind ?? "project";
  const places = templateDestinations(tree, kind, t("pz-templates:use.place_shared"));
  const place = availableTemplateDestination(
    places,
    destination === undefined && places.length === 1 ? places[0].value : (destination ?? null)
  );
  const target = place ? templateTarget(place, kind) : null;
  const revision = template?.version?.number;
  const userId = user?.id;

  useEffect(() => {
    chosen.current.clear();
    setValues(defaults(variables, userId));
  }, [variables, userId]);
  useDateDefaults(variables, start || null, chosen.current, setValues);

  const {
    watch,
    resetField,
    formState: { dirtyFields, defaultValues },
  } = methods;
  const fields = watch();
  const [original] = useState(() => ({
    name: defaultValues?.name ?? "",
    description: defaultValues?.description ?? "",
    lead:
      typeof defaultValues?.project_lead === "string"
        ? defaultValues.project_lead
        : (defaultValues?.project_lead?.id ?? null),
  }));
  const explicit = {
    name: !!dirtyFields.name || !!original.name,
    lead: !!dirtyFields.project_lead || !!original.lead,
    description: !!dirtyFields.description || !!original.description,
  };
  const cover = fields.cover_image_url;
  const row = projectRow(fields, explicit, cover);
  const body: TUse | null =
    payload && target
      ? {
          version: revision,
          target,
          rows: [{ start: start || null, values: toBody(variables, values), project: row }],
        }
      : null;
  const { plan, error, loading, retry, problems } = usePlan(id ?? "", body, revision);
  const inherited = plan?.project;
  // An inherited field tracks the current preview until the person types over it, including a deliberate clear.
  useEffect(() => {
    if (!inherited) return;
    if (!explicit.name) resetField("name", { defaultValue: inherited.name ?? "" });
    if (!explicit.description) resetField("description", { defaultValue: inherited.description ?? "" });
    if (!explicit.lead) resetField("project_lead", { defaultValue: inherited.lead ?? null });
  }, [inherited, resetField, explicit.name, explicit.description, explicit.lead]);
  const choose = (next: TTemplate | null) => {
    if (busy || run || next?.id === id) return;
    if (!explicit.name) resetField("name", { defaultValue: original.name });
    if (!explicit.description) resetField("description", { defaultValue: original.description });
    if (!explicit.lead) resetField("project_lead", { defaultValue: original.lead });
    setSelected(next);
    setId(next?.id ?? null);
    setKind(initial?.kind);
    clearFailure();
  };
  const frozen = busy || !!run;
  const chip = (
    <TemplateChip
      kind="project"
      projectId={null}
      template={template ?? selected}
      disabled={frozen}
      where={initial}
      onChoose={choose}
    />
  );
  if (!id) return { active: false as const, chip };

  // A blank row name asks the server to inherit. Never make a project behind an explicitly cleared field.
  const clearedName = explicit.name && !fields.name?.trim();
  const allowed = body && plan?.ok && !clearedName && !loading && !error && !frozen;
  const problemAt = (key: string) => problems.find((problem) => problem.at === key)?.message;
  const projectErrors = {
    name: clearedName ? t("name_is_required") : problemAt("project.name"),
    identifier: problemAt("project.identifier"),
  };
  const create = () => {
    if (allowed && body) void submit(id, body, cover);
  };
  const retryButton = (reload: () => Promise<unknown>) => (
    <Button variant="secondary" size="xs" stretch="auto" label={t("common.retry")} onClick={() => void reload()} />
  );

  const editor = (
    <div className="flex flex-col gap-4">
      {!payload ? (
        reading.isLoading ? (
          <p role="status">{t("pz-templates:use.reading")}</p>
        ) : (
          <p role="alert" className="text-body-sm-regular text-danger-primary">
            {t(reading.error ? "pz-templates:use.could_not_read" : "pz-templates:use.not_published")}{" "}
            {retryButton(reading.mutate)}
          </p>
        )
      ) : (
        <>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-[1fr_2fr]">
            <SelectField
              size="lg"
              label={t("pz-templates:project_window.kind")}
              value={kind}
              options={["project", "list"].map((value) => ({
                value,
                label: t("pz-templates:project_window." + value),
              }))}
              onValueChange={(value) => {
                if (value === "project" || value === "list") setKind(value);
              }}
              disabled={frozen}
            />
            <SelectField
              size="lg"
              label={t("pz-templates:use.place")}
              placeholder={t("pz-templates:use.choose_place")}
              value={place}
              onValueChange={setDestination}
              options={places}
              disabled={frozen}
              error={tree && !places.length ? t("pz-templates:use.no_place") : undefined}
            />
          </div>
          <DayField
            label={t("pz-templates:use.start")}
            hint={t("pz-templates:use.start_help")}
            value={start}
            disabled={frozen}
            error={problemAt("start")}
            onChange={setStart}
          />
          <VariableForm
            variables={variables}
            values={values}
            projectId={null}
            problems={problems}
            disabled={frozen}
            onChange={(key, value) => {
              chosen.current.add(key);
              setValues((current) => ({ ...current, [key]: value }));
            }}
          />
          {problems
            .filter(({ at }) => at.startsWith("project.") && !["project.name", "project.identifier"].includes(at))
            .map((problem) => (
              <p key={problem.at + problem.code} role="alert" className="text-body-sm-regular text-danger-primary">
                {problem.message}
              </p>
            ))}
          <section aria-label={t("pz-templates:use.plan")} className="flex flex-col gap-3 border-t border-subtle pt-3">
            <h3 className="text-body-sm-medium text-primary">{t("pz-templates:use.plan")}</h3>
            {!body ? (
              <p className="text-body-sm-regular text-secondary">{t("pz-templates:use.pick_place")}</p>
            ) : error ? (
              <p role="alert" className="text-body-sm-regular text-danger-primary">
                {(error as TPzError).message || t("pz-templates:use.could_not_plan")} {retryButton(retry)}
              </p>
            ) : plan ? (
              <>
                <TemplatePlan plan={plan} payload={payload} values={values} />
                {plan.left_out.length > 0 && (
                  <div className="flex flex-col gap-1 text-body-xs-regular text-secondary">
                    <span className="text-body-xs-medium text-primary">{t("pz-templates:use.left_out")}</span>
                    {[...new Set(plan.left_out.map(({ why }) => why))].map((why) => (
                      <span key={why}>{why}</span>
                    ))}
                  </div>
                )}
              </>
            ) : (
              <p role="status" className="text-body-sm-regular text-secondary">
                {t("pz-templates:use.planning")}
              </p>
            )}
          </section>
        </>
      )}
    </div>
  );
  const actions = (
    <DialogActions>
      <div className="flex w-full flex-wrap items-center justify-end gap-2">
        {failure && (
          <p role="alert" className="w-full text-body-xs-regular text-danger-primary">
            {failure}
          </p>
        )}
        {run ? (
          <div role="status" className="me-auto min-w-0 flex-1 text-body-xs-regular text-secondary">
            {offline
              ? t("pz-templates:use.checking_run")
              : t("pz-templates:use.background", { done: run.done, total: run.total })}
          </div>
        ) : (
          <>
            <div className="me-auto">
              <ManyButton id={id} body={body ?? undefined} disabled={busy || !body} onClose={onClose} />
            </div>
          </>
        )}
        <Button
          variant="secondary"
          size="md"
          stretch="auto"
          label={t(run ? "close" : "common.cancel")}
          disabled={busy}
          onClick={onClose}
        />
        {!run && (
          <Button
            variant="primary"
            size="md"
            stretch="auto"
            type="submit"
            form={formId}
            loading={busy}
            disabled={!allowed}
            label={t("pz-templates:project_window.create." + kind, { count: plan?.counts.items ?? 0 })}
          />
        )}
      </div>
    </DialogActions>
  );
  return { active: true as const, chip, editor, create, actions, kind, projectErrors, frozen };
}
