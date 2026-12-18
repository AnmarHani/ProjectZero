// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useMemo, useRef, useState } from "react";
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
  DialogHeader,
  DialogHeading,
  DialogMain,
  DialogTitle,
} from "@makeplane/propel/components/dialog";
import { InputField } from "@makeplane/propel/components/input-field";
import { SelectField } from "@makeplane/propel/components/select-field";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { renderFormattedPayloadDate } from "@plane/utils";
import { ProjectSelect } from "@/components/dropdowns/project/project-select";
import { useAppRouter } from "@/hooks/use-app-router";
import useDebounce from "@/hooks/use-debounce";
import { useUser } from "@/hooks/store/user";
import { FieldInput } from "@/orgdesk/components/forms/field-input";
import type { TFormQuestion } from "@/orgdesk/components/forms/types";
import type { TInputProps } from "@/orgdesk/fields/inputs/frame";
import { useProjectWords } from "@/orgdesk/places/new-project";
import { useTree } from "@/orgdesk/places/use-tree";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { isWorking, templateService } from "@/orgdesk/services/template.service";
import type { TPayload, TRun, TTarget, TTemplate, TUse } from "@/orgdesk/services/template.service";
import type { TNewPlace } from "@/orgdesk/services/place.service";
import type { TTree } from "@/orgdesk/services/place.service";
import { PlanOutline } from "./plan-outline";
import { useAfterRun } from "./use-after-run";
import { dateRuleOf, filled, problemOf, questionOf, startValues, usesStart } from "./variables";

type Props = {
  template: TTemplate;
  /** The project the window was opened in, chosen at first. */
  projectId?: string;
  onClose: () => void;
  /** Once something was made, so that the use count can be read again. */
  onUsed?: (run: TRun) => void;
};

/** The window "New from template" (design 11.14, "Using a template once"). */
export function UseTemplateDialog({ template, projectId, onClose, onUsed }: Props) {
  const { t } = useTranslation();
  const { data, error, mutate } = useSWR(["od-template", template.id], () => templateService.read(template.id));
  const name = template.name.label;

  const [busy, setBusy] = useState(false);
  const afterRun = useAfterRun();
  const header = (
    <DialogHeader>
      <DialogHeading>
        <DialogTitle>{t("od-templates:use.title", { name })}</DialogTitle>
      </DialogHeading>
    </DialogHeader>
  );

  if (data?.payload)
    return (
      <Dialog open onOpenChange={(open) => !open && !busy && onClose()}>
        <DialogContent size="xl">
          <UseTemplatePanel
            template={template}
            payload={data.payload}
            projectId={projectId}
            choosesProject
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
            <ReadNotice isRead={!!data} error={error as TOdError | undefined} onRetry={() => void mutate()} />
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
export function ReadNotice({ isRead, error, onRetry }: { isRead: boolean; error?: TOdError; onRetry: () => void }) {
  const { t } = useTranslation();
  const failed = !!error && !isRead;
  return (
    <div className="flex flex-col items-start gap-3 pb-2">
      <p className="text-body-sm-regular text-secondary" role={failed ? "alert" : undefined}>
        {failed
          ? error.message || t("od-templates:use.could_not_read")
          : t(isRead ? "od-templates:use.not_published" : "od-templates:use.reading")}
      </p>
      {failed && <Button variant="secondary" size="sm" stretch="auto" label={t("common.retry")} onClick={onRetry} />}
    </div>
  );
}

/** A place for a new project or list, as one value of a select: the organization, a department or a folder. */
const ORGANIZATION = "organization";

function placesFor(tree: TTree | undefined, made: "project" | "list", sharedLabel: string) {
  if (!tree) return [];
  const word = `add_${made}`;
  return [
    ...(made === "project" && tree.can.includes("add_project") ? [{ value: ORGANIZATION, label: sharedLabel }] : []),
    ...tree.departments.flatMap((department) => [
      ...(department.can.includes(word) ? [{ value: `department:${department.id}`, label: department.label }] : []),
      ...department.children
        .filter((node) => node.kind === "folder" && node.can.includes(word))
        .map((folder) => ({ value: `folder:${folder.id}`, label: `${department.label} / ${folder.label}` })),
    ]),
  ];
}

function targetOf(place: string, made: "project" | "list"): TTarget {
  const [kind, id] = place.split(":");
  if (kind === "department") return { department: id, kind: made };
  if (kind === "folder") return { folder: id, kind: made };
  return { kind: made };
}

const today = () => renderFormattedPayloadDate(new Date()) ?? "";

type PanelProps = {
  template: TTemplate;
  payload: TPayload;
  /** The project chosen at first, or, without `choosesProject`, the one the window around the panel has chosen. */
  projectId?: string | null;
  choosesProject?: boolean;
  /** The window's header, when the panel is the whole window. */
  header?: ReactNode;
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
  const isProject = template.kind === "project";
  const made = payload.project?.kind === "list" ? "list" : "project";
  const words = useProjectWords({ kind: made });

  const questions = useMemo(
    () => payload.variables.map((variable) => ({ variable, question: questionOf(variable, (key) => t(key)) })),
    [payload, t]
  );
  const asksStart = useMemo(() => usesStart(payload), [payload]);
  const places = placesFor(tree, made, t("od-templates:use.place_shared"));

  const [ownProject, setProject] = useState<string | null>(projectId ?? null);
  const project = choosesProject ? ownProject : (projectId ?? null);
  const [place, setPlace] = useState<string | null>(() => {
    if (!startPlace) return null;
    if (startPlace.folder) return `folder:${startPlace.folder}`;
    return startPlace.department ? `department:${startPlace.department}` : ORGANIZATION;
  });
  const [newProject, setNewProject] = useState({ name: "", identifier: "" });
  const [start, setStart] = useState(today);
  const [values, setValues] = useState(() => startValues(payload.variables, me?.id));
  // The dates the person chose themselves, which a new start date leaves as they are.
  const chosen = useRef(new Set<string>());
  const [run, setRun] = useState<TRun | null>(null);
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState("");
  const [isChanged, setIsChanged] = useState(false);

  // A place the person cannot add to is no choice; the only place there is is the one to use.
  useEffect(() => {
    if (!isProject || !tree) return;
    if (place !== null && !places.some(({ value }) => value === place)) setPlace(null);
    else if (place === null && places.length === 1) setPlace(places[0].value);
  }, [isProject, tree, place, places]);

  // A date given by a rule is worked out again for every start date, until the person chooses one.
  useEffect(() => {
    let isCurrent = true;
    for (const variable of payload.variables) {
      const rule = dateRuleOf(variable);
      if (!rule || chosen.current.has(variable.key)) continue;
      void templateService
        .dateOf(rule, asksStart ? start : null)
        .then((date) => {
          if (isCurrent && date && !chosen.current.has(variable.key))
            setValues((now) => ({ ...now, [variable.key]: date }));
          return date;
        })
        .catch(() => null);
    }
    return () => {
      isCurrent = false;
    };
  }, [payload, start, asksStart]);

  const target: TTarget | null = isProject ? (place ? targetOf(place, made) : null) : project ? { project } : null;
  const body: TUse | null = target && {
    target,
    rows: [
      {
        start: asksStart ? start || null : null,
        values: filled(values),
        ...(isProject && {
          project: {
            ...(newProject.name.trim() && { name: newProject.name.trim() }),
            ...(newProject.identifier && { identifier: newProject.identifier }),
          },
        }),
      },
    ],
  };
  const asked = useDebounce(body && JSON.stringify(body), 300);
  const {
    data: preview,
    error: previewError,
    isValidating,
  } = useSWR(
    asked ? ["od-template-preview", template.id, asked] : null,
    () => templateService.preview(template.id, JSON.parse(asked!) as TUse),
    // The plan of the last values stays while the next one is worked out.
    { keepPreviousData: true }
  );
  const plan = preview?.plan;
  // The same values are made once, however often Create is pressed; other values are another run.
  const keys = useRef(new Map<string, string>());

  // A run made in a job is read again until it has finished, while the window is open.
  useEffect(() => {
    if (!run || !isWorking(run)) return;
    const timer = setTimeout(() => {
      templateService
        .runOf(run.id)
        .then(setRun)
        .catch(() => undefined);
    }, 2000);
    return () => clearTimeout(timer);
  }, [run]);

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
        ? t("od-templates:use.created.work_item", { ref: root.ref, count: Math.max((plan?.counts.items ?? 1) - 1, 0) })
        : root
          ? t(`od-templates:use.created.${root.kind}`, { name: root.name })
          : t("od-templates:use.partly", { done: finished.done, total: finished.total });
    setToast({
      type: finished.state === "done" ? "success" : "warning",
      title,
      message:
        finished.state === "done"
          ? undefined
          : t("od-templates:use.partly", { done: finished.done, total: finished.total }),
      actionItems: link ? [{ label: t("od-templates:use.open"), onClick: () => router.push(link), primary: true }] : [],
    });
  };

  // What a run came to: closed with a toast once made, or kept open with every value if nothing was.
  useEffect(() => {
    if (!run || isWorking(run)) return;
    if (run.state === "failed" || run.done === 0) {
      setFailure(run.instances?.find((one) => one.error)?.error?.message ?? t("od-templates:use.failed"));
      setRun(null);
      return;
    }
    onUsed?.(run);
    onClose();
    created(run);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [run]);

  const create = async () => {
    if (!body || !plan?.ok || busy || (run && isWorking(run))) return;
    setBusy(true);
    setFailure("");
    try {
      const sent = JSON.stringify(body);
      const key = keys.current.get(sent) ?? crypto.randomUUID();
      keys.current.set(sent, key);
      setRun(await templateService.run(template.id, body, key));
    } catch (refusal) {
      setFailure((refusal as TOdError).message || t("od-common:try_again"));
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => {
    onBusy?.(busy);
  }, [busy, onBusy]);
  // The form of the window around the panel sends here.
  useEffect(() => {
    if (submitRef) submitRef.current = () => void create();
  });

  const problems = plan?.problems ?? [];
  const isCurrent = asked === (body && JSON.stringify(body)) && !isValidating;
  const working = !!run && isWorking(run);
  const createLabel =
    template.kind === "work_item"
      ? t("od-templates:use.create.work_item", { count: plan?.counts.items ?? 0 })
      : t(`od-templates:use.create.${isProject ? made : "cycle"}`);

  const startQuestion: TFormQuestion = {
    field_id: "od-template-start",
    type: "date",
    label: { en: t("od-templates:use.start"), ar: t("od-templates:use.start") },
    help: { en: t("od-templates:use.start_help"), ar: t("od-templates:use.start_help") },
    required: false,
    options: [],
  };

  const planColumn = () => {
    if (!target)
      return (
        <p className="text-body-sm-regular text-tertiary">
          {t(isProject ? "od-templates:use.pick_place" : "od-templates:use.pick_project")}
        </p>
      );
    if (previewError)
      return (
        <p className="text-body-sm-regular text-danger-primary" role="alert">
          {(previewError as TOdError).message || t("od-templates:use.could_not_plan")}
        </p>
      );
    if (!plan) return <p className="text-body-sm-regular text-tertiary">{t("od-templates:use.planning")}</p>;
    return <PlanOutline plan={plan} />;
  };

  const footnote = () => {
    if (run && isWorking(run)) return t("od-templates:use.background", { done: run.done, total: run.total });
    if (plan && !plan.ok) return t("od-templates:use.to_correct", { count: problems.length });
    return "";
  };

  const content = (
    <>
      <DialogMain>
        {header}
        <DialogBody>
          <div className="@container">
            <div className="grid gap-6 pb-2 @[640px]:grid-cols-2">
              <section className="flex min-w-0 flex-col gap-4" aria-label={t("od-templates:use.fill_in")}>
                <h3 className="text-body-sm-medium text-primary">{t("od-templates:use.fill_in")}</h3>
                {isProject && (
                  <>
                    <SelectField
                      size="lg"
                      label={t("od-templates:use.place")}
                      placeholder={t("od-templates:use.choose_place")}
                      value={place}
                      onValueChange={(value) => {
                        setIsChanged(true);
                        setPlace(value || null);
                      }}
                      options={places}
                      error={tree && places.length === 0 ? t("od-templates:use.no_place") : undefined}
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
                {questions.map(({ variable, question }) => (
                  <Answer key={variable.key} error={problemOf(problems, variable.key)}>
                    <FieldInput
                      question={question}
                      projectId={project ?? undefined}
                      value={values[variable.key] as TInputProps["value"]}
                      onChange={(value: unknown) => {
                        setIsChanged(true);
                        if (variable.type === "date") chosen.current.add(variable.key);
                        setValues((now) => ({ ...now, [variable.key]: value }));
                      }}
                    />
                  </Answer>
                ))}
              </section>
              <section
                className="flex min-w-0 flex-col gap-3 rounded-md bg-layer-1 p-4"
                aria-label={t("od-templates:use.plan")}
                aria-busy={!isCurrent}
              >
                <h3 className="text-body-sm-medium text-primary">{t("od-templates:use.plan")}</h3>
                {planColumn()}
              </section>
            </div>
          </div>
          {plan && plan.left_out.length > 0 && (
            <div className="flex flex-col gap-1 pb-2 text-body-xs-regular text-secondary">
              <span className="text-body-xs-medium text-primary">{t("od-templates:use.left_out")}</span>
              {plan.left_out.map((one) => (
                <span key={`${one.at}:${one.what}`}>{one.why}</span>
              ))}
            </div>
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
        {discard?.(isChanged) ?? (
          <Button variant="secondary" size="md" stretch="auto" label={t("cancel")} disabled={busy} onClick={onClose} />
        )}
        <Button
          type="submit"
          variant="primary"
          size="md"
          stretch="auto"
          label={busy || working ? t("od-templates:use.creating") : createLabel}
          loading={busy || working}
          disabled={!body || !plan?.ok || !isCurrent || !!previewError || working}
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
