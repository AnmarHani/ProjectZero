// SPDX-License-Identifier: AGPL-3.0-only

import { createContext, lazy, Suspense, useEffect, useId, useMemo, useRef, useState } from "react";
import type { MutableRefObject, ReactNode } from "react";
import { observer } from "mobx-react";
import { useParams } from "react-router";
import useSWR from "swr";
import { Button } from "@makeplane/propel/components/button";
import {
  Dialog,
  DialogActions,
  DialogBody,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogHeading,
  DialogMain,
  DialogTitle,
} from "@makeplane/propel/components/dialog";
import { CheckboxField } from "@makeplane/propel/components/checkbox-field";
import { InputField } from "@makeplane/propel/components/input-field";
import { SelectField } from "@makeplane/propel/components/select-field";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { EIssuesStoreType } from "@plane/types";
import { renderFormattedPayloadDate } from "@plane/utils";
import { ProjectSelect } from "@/components/dropdowns/project/project-select";
import { usePlatformOS } from "@/hooks/use-platform-os";
import { useAppRouter } from "@/hooks/use-app-router";
import { useProjectZero } from "@/projectzero/store/use-projectzero";
import { useAccess } from "@/projectzero/store/use-access";
import { useUser } from "@/hooks/store/user";
import { FieldInput } from "@/projectzero/components/forms/field-input";
import type { TFormQuestion } from "@/projectzero/components/forms/types";
import { useProjectWords } from "@/projectzero/places/new-project";
import { useTree } from "@/projectzero/places/use-tree";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { isWorking, templateService } from "@/projectzero/services/template.service";
import type { TPayload, TRun, TTarget, TTemplate, TUse } from "@/projectzero/services/template.service";
import type { TNewPlace } from "@/projectzero/services/place.service";
import { availableTemplate, suggestedAnswers } from "./assistant";
import type { TemplateHints } from "./assistant";
import {
  availableTemplateDestination,
  initialTemplateDestination,
  templateProjects,
  templateDestinations,
  templateTarget,
} from "./groups";
import { ManyButton } from "./many/launch";
import { TemplatePlan } from "./plan-outline";
import { useAfterRun } from "./use-after-run";
import { usesStart } from "./variables";
import { defaults, toBody, missingLabels } from "./use/values";
import { usePlan, useDateDefaults } from "./use/use-plan";
import { VariableForm } from "./use/variable-form";

type Review = TemplateHints & { projectName: string };

type Props = {
  assistant?: Review;
  template: TTemplate;
  /** The project the window was opened in, chosen at first. */
  projectId?: string;
  onClose: () => void;
  /** Once something was made, so that the use count can be read again. */
  onUsed?: (run: TRun) => void;
};

// Plane's work item window also embeds this panel. Load it at the entry point to avoid an import cycle.
const NewWorkItem = lazy(async () => ({
  default: (await import("@/components/issues/issue-modal/modal")).CreateUpdateIssueModal,
}));
const NewProjectFromTemplate = lazy(async () => ({
  default: (await import("./project/project-template-window")).ProjectTemplateWindow,
}));

export const TemplateUsed = createContext<Props["onUsed"]>(undefined);

/** The library and editor open a removable template in Plane's own window. The assistant keeps its chosen destination. */
export function UseTemplateDialog(props: Props) {
  const { projectsWithCreatePermissions } = useUser();
  const projects = Object.keys(projectsWithCreatePermissions ?? {});
  const { template, assistant, projectId, onClose, onUsed } = props;
  if (!assistant && template.kind === "project")
    return (
      <Suspense fallback={null}>
        <NewProjectFromTemplate template={template} onClose={onClose} onUsed={onUsed} />
      </Suspense>
    );
  if (assistant || template.kind !== "work_item" || !projects.length || (projectId && !projects.includes(projectId)))
    return <ReviewDialog {...props} />;
  return (
    <TemplateUsed.Provider value={onUsed}>
      <Suspense fallback={null}>
        <NewWorkItem
          isOpen
          storeType={EIssuesStoreType.PROJECT}
          templateId={template.id}
          data={projectId ? { project_id: projectId } : undefined}
          withDraftIssueWrapper={false}
          onClose={onClose}
        />
      </Suspense>
    </TemplateUsed.Provider>
  );
}

/** The window "New from template". */
function ReviewDialog({ template, projectId, assistant, onClose, onUsed }: Props) {
  const { t } = useTranslation();
  // Refresh the exact published version for this review, including after a template has been withdrawn.
  const { isMobile } = usePlatformOS();
  const reviewId = useId();
  const { data, error, mutate } = useSWR(
    assistant ? ["pz-template-review", reviewId, template.id] : ["pz-template", template.id],
    () => templateService.read(template.id),
    { revalidateOnFocus: !assistant }
  );
  const name = template.name.label;

  const [busy, setBusy] = useState(false);
  const afterRun = useAfterRun();
  const header = (
    <DialogHeader>
      <DialogHeading>
        <DialogTitle>{t("pz-templates:use.title", { name })}</DialogTitle>
        {assistant && (
          <DialogDescription>
            {t("pz-templates:assistant.destination", { project: assistant.projectName })}
          </DialogDescription>
        )}
      </DialogHeading>
    </DialogHeader>
  );

  if (data?.payload && (!assistant || (!error && availableTemplate(data) && data.payload.kind === "work_item")))
    return (
      <Dialog open onOpenChange={(open) => !open && !busy && onClose()}>
        <DialogContent size={isMobile ? "full" : "xl"} density={isMobile ? "compact" : undefined}>
          <UseTemplatePanel
            template={data}
            assistant={assistant}
            payload={data.payload}
            projectId={projectId}
            choosesProject={!assistant}
            header={header}
            onBusy={setBusy}
            onClose={onClose}
            onUsed={(run) => {
              afterRun(run);
              onUsed?.(run);
            }}
          />
        </DialogContent>
      </Dialog>
    );
  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent size="md">
        <DialogMain>
          {header}
          <DialogBody>
            <ReadNotice isRead={!!data && !error} error={error as TPzError | undefined} onRetry={() => void mutate()} />
          </DialogBody>
        </DialogMain>
        <DialogActions>
          <Button variant="secondary" size="md" stretch="auto" label={t("cancel")} onClick={onClose} />
        </DialogActions>
      </DialogContent>
    </Dialog>
  );
}

/** Until the template is read: reading, could not be read, or has no published version to use. */
export function ReadNotice({ isRead, error, onRetry }: { isRead: boolean; error?: TPzError; onRetry: () => void }) {
  const { t } = useTranslation();
  const failed = !!error && !isRead;
  return (
    <div className="flex flex-col items-start gap-3 pb-2">
      <p className="text-body-sm-regular text-secondary" role={failed ? "alert" : undefined}>
        {failed
          ? error.message || t("pz-templates:use.could_not_read")
          : t(isRead ? "pz-templates:use.not_published" : "pz-templates:use.reading")}
      </p>
      {failed && <Button variant="secondary" size="sm" stretch="auto" label={t("common.retry")} onClick={onRetry} />}
    </div>
  );
}

const today = () => renderFormattedPayloadDate(new Date()) ?? "";

type PanelProps = {
  assistant?: Review;
  template: TTemplate;
  payload: TPayload;
  /** The project chosen at first, or, without `choosesProject`, the one the window around the panel has chosen. */
  projectId?: string | null;
  choosesProject?: boolean;
  /** The window's header, when the panel is the whole window. */
  header?: ReactNode;
  renderTopFields?: () => ReactNode;
  renderMany?: (body: TUse) => ReactNode;
  /** Inside the form of another window, which calls this to create; otherwise the panel is a form itself. */
  submitRef?: MutableRefObject<() => void>;
  /** In place of Cancel, told whether the person has written anything. */
  discard?: (isChanged: boolean) => ReactNode;
  /** Where a new project or list is made at first, as the window that opened it says. */
  startPlace?: Partial<TNewPlace>;
  onBusy?: (busy: boolean) => void;
  onClose: () => void;
  onUsed?: (run: TRun) => void;
};

/** What a template asks for, beside what it would create, and the button that creates it. */
export const UseTemplatePanel = observer(function UseTemplatePanel(props: PanelProps) {
  const {
    template,
    assistant,
    payload,
    projectId,
    choosesProject,
    header,
    submitRef,
    discard,
    startPlace,
    onBusy,
    onClose,
    onUsed,
  } = props;
  const { t } = useTranslation();
  const router = useAppRouter();
  const { workspaceSlug = "" } = useParams();
  const { data: me, projectsWithCreatePermissions } = useUser();
  const { tree } = useTree();
  const allowedProjects = templateProjects(template.kind, tree, projectsWithCreatePermissions);
  const { can } = useAccess();
  const isProject = template.kind === "project";
  const made = startPlace?.kind ?? (payload.project?.kind === "list" ? "list" : "project");
  const words = useProjectWords({ kind: made });

  const asksStart = useMemo(() => usesStart(payload), [payload]);
  const places = templateDestinations(tree, made, t("pz-templates:use.place_shared"));

  const [ownProject, setProject] = useState<string | null>(projectId ?? null);
  const chosenProject = choosesProject ? ownProject : (projectId ?? null);
  const project =
    template.kind === "cycle" && (!chosenProject || !allowedProjects.has(chosenProject)) ? null : chosenProject;
  const [selectedPlace, setPlace] = useState<string | null | undefined>(() => initialTemplateDestination(startPlace));
  const place = availableTemplateDestination(places, selectedPlace ?? null);
  const [newProject, setNewProject] = useState({ name: "", identifier: "" });
  const [start, setStart] = useState(today);
  const [prefill] = useState(() => assistant && suggestedAnswers(payload, assistant));
  const [values, setValues] = useState<Record<string, unknown>>(() => ({
    ...defaults(payload.variables, me?.id),
    ...prefill?.values,
  }));
  // The dates the person chose themselves, which a new start date leaves as they are.
  const chosen = useRef(new Set(Object.keys(prefill?.values ?? {})));
  const [run, setRun] = useState<TRun | null>(null);
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState("");
  const [isChanged, setIsChanged] = useState(false);
  const [planExpanded, setPlanExpanded] = useState(!!assistant);
  const [labelsIn, setLabelsIn] = useState<string | null>(null);
  const mayCreateLabels = !!project && !isProject && can("project.manage", { project });
  const creatingLabels = mayCreateLabels && labelsIn === project;
  const [pollingError, setPollingError] = useState(false);
  const sending = useRef(false);

  // A single place is a default only before any destination has been chosen.
  useEffect(() => {
    if (isProject && selectedPlace === undefined && places.length === 1) setPlace(places[0].value);
  }, [isProject, selectedPlace, places]);

  useDateDefaults(payload.variables, asksStart ? start : null, chosen.current, setValues);

  const target: TTarget | null = isProject
    ? place
      ? templateTarget(place, made)
      : null
    : project
      ? { project }
      : null;
  const body: TUse | null = target && {
    ...(template.version && { version: template.version.number }),
    ...(creatingLabels && { create_labels: true }),
    target,
    rows: [
      {
        start: asksStart ? start || null : null,
        values: toBody(payload.variables, values),
        ...(isProject && {
          project: {
            ...(newProject.name.trim() && { name: newProject.name.trim() }),
            ...(newProject.identifier && { identifier: newProject.identifier }),
          },
        }),
      },
    ],
  };
  const { plan, problems, error: previewError, loading, retry } = usePlan(template.id, body);
  const pendingLabels = plan ? missingLabels(plan) : 0;
  // The same values are made once, however often Create is pressed; other values are another run.
  const keys = useRef(new Map<string, string>());

  const { templateRuns } = useProjectZero();
  const observing = run && isWorking(run) ? run.id : null;
  useEffect(() => {
    if (!observing) return;
    return templateRuns.watch(observing, (latest) => {
      setPollingError(!latest);
      if (latest) setRun(latest);
    });
  }, [observing, templateRuns]);

  const created = (finished: TRun) => {
    const root = finished.instances?.[0]?.root;
    const slug = String(workspaceSlug);
    const link = !root
      ? null
      : root.kind === "work_item"
        ? `/${slug}/browse/${root.ref}/`
        : root.kind === "cycle"
          ? `/${slug}/projects/${root.project_id}/cycles/${root.id}/`
          : `/${slug}/projects/${root.id}/issues/`;
    const title =
      root?.kind === "work_item"
        ? t("pz-templates:use.created.work_item", { ref: root.ref, count: Math.max((plan?.counts.items ?? 1) - 1, 0) })
        : root
          ? t(`pz-templates:use.created.${root.kind}`, { name: root.name })
          : t("pz-templates:use.partly", { done: finished.done, total: finished.total });
    setToast({
      type: finished.state === "done" ? "success" : "warning",
      title,
      message:
        finished.state === "done"
          ? undefined
          : t("pz-templates:use.partly", { done: finished.done, total: finished.total }),
      actionItems: link ? [{ label: t("pz-templates:use.open"), onClick: () => router.push(link), primary: true }] : [],
    });
  };

  // What a run came to: closed with a toast once made, or kept open with every value if nothing was.
  useEffect(() => {
    if (!run || isWorking(run)) return;
    if (run.state === "failed" || run.done === 0) {
      setFailure(run.instances?.find((one) => one.error)?.error?.message ?? t("pz-templates:use.failed"));
      setRun(null);
      return;
    }
    onUsed?.(run);
    onClose();
    created(run);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [run]);

  const isCurrent = !loading;
  const working = !!run && isWorking(run);
  const canSubmit = !!body && !!plan?.ok && isCurrent && !previewError && !working && !busy;
  const create = async () => {
    if (!body || !canSubmit || sending.current) return;
    sending.current = true;
    setBusy(true);
    setFailure("");
    try {
      const sent = JSON.stringify(body);
      const key = keys.current.get(sent) ?? crypto.randomUUID();
      keys.current.set(sent, key);
      setRun(await templateService.run(template.id, body, key));
    } catch (refusal) {
      setFailure((refusal as TPzError).message || t("pz-common:try_again"));
    } finally {
      sending.current = false;
      setBusy(false);
    }
  };

  useEffect(() => {
    onBusy?.(busy);
  }, [busy, onBusy]);
  // The form of the window around the panel sends here.
  useEffect(() => {
    if (!submitRef) return;
    submitRef.current = () => void create();
    return () => {
      submitRef.current = () => {};
    };
  });

  const createLabel = t(`pz-templates:use.create.${isProject ? made : template.kind}`, {
    count: plan?.counts.items ?? 0,
  });

  const startQuestion: TFormQuestion = {
    field_id: "pz-template-start",
    type: "date",
    label: { en: t("pz-templates:use.start"), ar: t("pz-templates:use.start") },
    help: { en: t("pz-templates:use.start_help"), ar: t("pz-templates:use.start_help") },
    required: false,
    options: [],
  };

  const planColumn = () => {
    if (!target)
      return (
        <p className="text-body-sm-regular text-tertiary">
          {t(isProject ? "pz-templates:use.pick_place" : "pz-templates:use.pick_project")}
        </p>
      );
    if (previewError)
      return (
        <p className="text-body-sm-regular text-danger-primary" role="alert">
          {(previewError as TPzError).message || t("pz-templates:use.could_not_plan")}
          <Button variant="secondary" size="xs" stretch="auto" label={t("common.retry")} onClick={() => void retry()} />
        </p>
      );
    if (!plan) return <p className="text-body-sm-regular text-tertiary">{t("pz-templates:use.planning")}</p>;
    return <TemplatePlan projectId={project} plan={plan} payload={payload} values={values} />;
  };

  const footnote = () => {
    if (pollingError) return t("pz-templates:use.checking_run");
    if (run && isWorking(run)) return t("pz-templates:use.background", { done: run.done, total: run.total });
    if (!target) return t(isProject ? "pz-templates:use.pick_place" : "pz-templates:use.pick_project");
    if (previewError) return (previewError as TPzError).message || t("pz-templates:use.could_not_plan");
    if (loading) return t("pz-templates:use.planning");
    if (plan && !plan.ok) return t("pz-templates:use.to_correct", { count: problems.length });
    return "";
  };

  const content = (
    <>
      <DialogMain>
        {header}
        <DialogBody>
          <div className="@container">
            <div className="grid gap-6 pb-2 @[640px]:grid-cols-2">
              <section className="flex min-w-0 flex-col gap-4" aria-label={t("pz-templates:use.fill_in")}>
                <h3 className="text-body-sm-medium text-primary">{t("pz-templates:use.fill_in")}</h3>
                {props.renderTopFields?.()}
                {prefill?.skipped && (
                  <p role="status" className="text-body-sm-regular text-secondary">
                    {t("pz-templates:assistant.skipped")}
                  </p>
                )}
                {isProject && (
                  <>
                    <SelectField
                      size="lg"
                      label={t("pz-templates:use.place")}
                      placeholder={t("pz-templates:use.choose_place")}
                      value={place}
                      onValueChange={(value) => {
                        setIsChanged(true);
                        setPlace(value || null);
                      }}
                      options={places}
                      error={tree && places.length === 0 ? t("pz-templates:use.no_place") : undefined}
                    />
                    <InputField
                      size="lg"
                      orientation="vertical"
                      type="text"
                      dir="auto"
                      maxLength={255}
                      label={words.name}
                      value={newProject.name}
                      onChange={(event) => {
                        setIsChanged(true);
                        setNewProject((now) => ({ ...now, name: event.target.value }));
                      }}
                      error={problemAt(problems, "project.name")}
                    />
                    <InputField
                      size="lg"
                      orientation="vertical"
                      type="text"
                      dir="ltr"
                      maxLength={12}
                      label={words.id}
                      hint={words.idAbout}
                      value={newProject.identifier}
                      onChange={(event) => {
                        setIsChanged(true);
                        setNewProject((now) => ({
                          ...now,
                          identifier: event.target.value.toUpperCase().replace(/[^A-Z0-9]/g, ""),
                        }));
                      }}
                      error={problemAt(problems, "project.identifier")}
                    />
                  </>
                )}
                {!isProject && choosesProject && (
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
                  <Answer error={problemAt(problems, "start")}>
                    <FieldInput
                      question={startQuestion}
                      value={start}
                      onChange={(value) => {
                        setIsChanged(true);
                        setStart(typeof value === "string" ? value : "");
                      }}
                    />
                  </Answer>
                )}
                <VariableForm
                  variables={payload.variables}
                  projectId={project}
                  values={values}
                  problems={problems}
                  disabled={busy || working}
                  onChange={(key, value) => {
                    setIsChanged(true);
                    chosen.current.add(key);
                    setValues((now) => ({ ...now, [key]: value }));
                  }}
                />
              </section>
              <section
                className="flex min-w-0 flex-col gap-3 rounded-md bg-layer-1 p-4"
                aria-label={t("pz-templates:use.plan")}
                aria-busy={!isCurrent}
              >
                <h3 className="hidden text-body-sm-medium text-primary @[640px]:block">{t("pz-templates:use.plan")}</h3>
                <button
                  type="button"
                  aria-expanded={planExpanded}
                  className="flex w-full items-center justify-between text-start text-body-sm-medium text-primary @[640px]:hidden"
                  onClick={() => setPlanExpanded((open) => !open)}
                >
                  {t("pz-templates:use.plan")} <span aria-hidden="true">{planExpanded ? "−" : "+"}</span>
                </button>
                <div className={planExpanded ? "min-w-0" : "hidden min-w-0 @[640px]:block"}>{planColumn()}</div>
              </section>
            </div>
          </div>
          {plan && plan.left_out.length > 0 && (
            <div className="flex flex-col gap-1 pb-2 text-body-xs-regular text-secondary">
              <span className="text-body-xs-medium text-primary">{t("pz-templates:use.left_out")}</span>
              {[...new Set(plan.left_out.map((one) => one.why))].map((why) => (
                <span key={why}>{why}</span>
              ))}
            </div>
          )}
          {mayCreateLabels && (pendingLabels > 0 || creatingLabels) && (
            <CheckboxField
              size="lg"
              checked={creatingLabels}
              disabled={busy || working || loading}
              onCheckedChange={(checked) => {
                setLabelsIn(checked ? project : null);
                setIsChanged(true);
              }}
              label={t("pz-templates:use.missing_labels", { count: pendingLabels })}
            />
          )}
          {failure && (
            <p className="pb-2 text-body-sm-regular text-danger-primary" role="alert">
              {failure}
            </p>
          )}
        </DialogBody>
      </DialogMain>
      <DialogActions>
        <p className="me-auto text-body-xs-regular text-tertiary" aria-live="polite">
          {footnote()}
        </p>
        {!assistant &&
          (body && props.renderMany ? (
            props.renderMany(body)
          ) : (
            <ManyButton id={template.id} body={body ?? undefined} disabled={busy || working} onClose={onClose} />
          ))}
        {discard?.(isChanged) ?? (
          <Button variant="secondary" size="md" stretch="auto" label={t("cancel")} disabled={busy} onClick={onClose} />
        )}
        <Button
          type="submit"
          variant="primary"
          size="md"
          stretch="auto"
          label={busy || working ? t("pz-templates:use.creating") : createLabel}
          loading={busy || working}
          disabled={!canSubmit}
        />
      </DialogActions>
    </>
  );
  if (submitRef) return content;
  return (
    <form
      noValidate
      className="flex min-h-0 flex-1 flex-col"
      onSubmit={(event) => {
        event.preventDefault();
        event.stopPropagation();
        void create();
      }}
    >
      {content}
    </form>
  );
});

/** A problem at the new project's name or code, or at the start date. */
const problemAt = (problems: { at: string; message: string }[], at: string) =>
  problems.find((problem) => problem.at === at)?.message;

/** An answer with what the server says is wrong with it, which is its own sentence rather than a code. */
function Answer({ error, children }: { error?: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-1">
      {children}
      {error && <p className="text-body-xs-regular text-danger-primary">{error}</p>}
    </div>
  );
}
