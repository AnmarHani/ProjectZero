// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useRef, useState } from "react";
import { observer } from "mobx-react";
import Link from "next/link";
import { Button } from "@makeplane/propel/components/button";
import { Checkbox } from "@makeplane/propel/components/checkbox";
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
import { InfoOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { useCycle } from "@/hooks/store/use-cycle";
import { useLabel } from "@/hooks/store/use-label";
import { useMember } from "@/hooks/store/use-member";
import { useModule } from "@/hooks/store/use-module";
import { useProject } from "@/hooks/store/use-project";
import { useProjectState } from "@/hooks/store/use-project-state";
import { useWorkspace } from "@/hooks/store/use-workspace";
import { assistantService } from "@/projectzero/services/assistant.service";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import { useProjectZero } from "@/projectzero/store/use-projectzero";
import type { TPlan, TResult } from "./ask";
import {
  canCheck,
  change,
  changeField,
  commonPlace,
  CREATES,
  dependentsOf,
  isDone,
  isChecked,
  missing,
  placeOf,
  rowsOf,
  selection,
  setPlace,
  stepsOf,
  tally,
  toggle,
  toggleAll,
  withResults,
} from "./confirm";
import type { TRow } from "./confirm";
import { useRefreshRequests } from "@/projectzero/components/requests/detail/use-request";
import { PlaceSelect } from "./place-select";
import { PlanRow } from "./plan-row";
import type { TStage } from "./plan-row";
import { afterInterruption, recoverConfirmation } from "./recovery";

const QUIET = "text-caption-md-regular text-tertiary";
const ROW_CHECKBOX = "[data-plan-row]:not([aria-disabled='true']):not([data-disabled]):not(:disabled)";

/** The confirmation window of the newest plan. Nothing is done before Confirm, and Confirm does exactly what it shows. */
export const PlanWindow = observer(function PlanWindow() {
  const { assistant } = useProjectZero();
  const { isReviewing, planned } = assistant;
  const plan = planned?.answer.plan;
  if (!isReviewing || !planned || !plan?.steps.length) return null;
  const sources = planned.answer.read.flatMap(({ lines }) => lines);
  return <Window key={plan.id} plan={plan} sources={sources} />;
});

type TSource = { n: number; kind: string; text: string };

const Window = observer(function Window({ plan, sources }: { plan: TPlan; sources: TSource[] }) {
  const { assistant } = useProjectZero();
  const { t } = useTranslation();
  const { currentWorkspace } = useWorkspace();
  const { getProjectById } = useProject();
  const { fetchAllCycles, getProjectCycleIds } = useCycle();
  const { fetchModules, getProjectModuleIds } = useModule();
  const { fetchProjectStates } = useProjectState();
  const { fetchProjectLabels } = useLabel();
  const {
    project: { getProjectMemberIds, fetchProjectMembers },
  } = useMember();
  const refreshRequests = useRefreshRequests();
  const [rows, setRows] = useState<TRow[]>(() => rowsOf(plan.steps));
  const [stage, setStage] = useState<TStage>("reviewing");
  const [stopped, setStopped] = useState("");
  const [isReading, setIsReading] = useState(false);
  const [editing, setEditing] = useState<number | null>(null);
  const [isMoving, setIsMoving] = useState(false);
  const [moveFailed, setMoveFailed] = useState(false);
  const slug = currentWorkspace?.slug;
  const isPhone = matchMedia("(max-width: 767px)").matches;

  // Focus starts on "Select all". Propel passes initialFocus on to Base UI's popup but does not name it in its type.
  const all = useRef<HTMLDivElement>(null);
  const list = useRef<HTMLUListElement>(null);
  const closeButton = useRef<HTMLButtonElement>(null);
  const rowElement = (number: number) => list.current?.querySelector<HTMLElement>(`[data-plan-action="${number}"]`);
  const focus = {
    initialFocus: () =>
      all.current?.querySelector<HTMLElement>('[role="checkbox"]:not([aria-disabled="true"]):not([data-disabled])') ??
      list.current?.querySelector<HTMLElement>("[data-plan-needed], [data-edit-plan-row]") ??
      true,
  };

  // The chips name the statuses, labels and people of the projects that the tasks go to.
  const places = [...new Set(rows.map(placeOf).filter((place): place is string => !!place))];
  useEffect(() => {
    if (!slug) return;
    for (const place of places) {
      void fetchProjectStates(slug, place).catch(() => undefined);
      void fetchProjectLabels(slug, place).catch(() => undefined);
      if (!getProjectMemberIds(place, false)) void fetchProjectMembers(slug, place).catch(() => undefined);
      if (getProjectById(place)?.cycle_view && !getProjectCycleIds(place)) {
        void fetchAllCycles(slug, place).catch(() => undefined);
      }
      if (getProjectById(place)?.module_view && !getProjectModuleIds(place)) {
        void fetchModules(slug, place).catch(() => undefined);
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps -- once for each place
  }, [slug, places.join()]);

  const { count, of, state } = selection(rows);
  const { done, notDone } = tally(rows);
  const creates = rows.some(({ action }) => CREATES.includes(action.kind));
  const place = commonPlace(rows);
  const waiting = rows.filter((row) => !isDone(row) && row.action.can_run && missing(row).length > 0).length;
  const isBusy = stage === "running" || stage === "lost";
  const fromStickies = rows.some(({ action }) => action.from?.kind === "sticky");
  const membersOf = (project: string | null) => (project ? getProjectMemberIds(project, false) : null);

  const move = async (project: string | null, number?: number) => {
    if (isMoving) return;
    setMoveFailed(false);
    const personal = rows.some(({ action }) => action.n === number && action.kind === "personal.move");
    let members = personal ? null : membersOf(project);
    if (project && !members && slug) {
      setIsMoving(true);
      try {
        const fetched = await fetchProjectMembers(slug, project);
        // Include read-only members in the warning. Assignee pickers exclude them.
        members = personal ? fetched.map(({ member }) => member) : (membersOf(project) ?? []);
      } catch {
        if (personal && number !== undefined) setRows((current) => changeField(current, number, "project_id", null));
        setMoveFailed(true);
        return;
      } finally {
        setIsMoving(false);
      }
    }
    setRows((current) =>
      number === undefined
        ? setPlace(current, project, members)
        : current.map((row) => (row.action.n === number ? change(row, "project_id", project, members) : row))
    );
  };

  const focusRow = (number: number) => {
    const row = rowElement(number);
    (row?.querySelector<HTMLElement>(`${ROW_CHECKBOX}, [data-edit-plan-row], [data-plan-needed]`) ?? row)?.focus();
  };

  const endEditing = (number: number) => {
    setEditing(null);
    requestAnimationFrame(() => focusRow(number));
  };

  const focusMissing = () => {
    const row = rows.find(
      (candidate) => !isDone(candidate) && candidate.action.can_run && missing(candidate).length > 0
    );
    if (!row) return;
    setEditing(row.action.n);
    requestAnimationFrame(() => {
      const element = rowElement(row.action.n);
      (element?.querySelector<HTMLElement>("[data-plan-needed], input:not([type='checkbox'])") ?? element)?.focus();
    });
  };

  const firstProblem = rows.find(({ result }) => result && result.state !== "done")?.action.n;
  useEffect(() => {
    if (stage === "done" && firstProblem !== undefined) {
      const row = list.current?.querySelector<HTMLElement>(`[data-plan-action="${firstProblem}"]`);
      (row?.querySelector<HTMLElement>(ROW_CHECKBOX) ?? row ?? closeButton.current)?.focus();
    } else if (stage === "done" || stage === "stopped") closeButton.current?.focus();
  }, [stage, firstProblem]);

  const reading = useRef<AbortController | null>(null);
  useEffect(() => () => reading.current?.abort(), []);

  const finish = (results: TResult[]) => {
    setRows((current) => withResults(current, results));
    assistant.setRun(plan.id, results, rows);
    if (["approvals", "request"].includes(plan.target.kind)) void refreshRequests().catch(() => undefined);
    setStage("done");
  };

  /** The run goes on without the connection. Its rows tell what it did. */
  const readBack = async () => {
    reading.current?.abort();
    const controller = new AbortController();
    reading.current = controller;
    setStage("lost");
    setStopped("");
    setIsReading(true);
    const submitted = rows.filter(isChecked).map(({ action }) => action.n);
    const confirmed = await recoverConfirmation(plan.id, submitted, assistantService.latest, controller.signal);
    if (controller.signal.aborted) return;
    setIsReading(false);
    if (confirmed) finish(afterInterruption(submitted, confirmed, t("pz-assistant:recovery.unknown")));
    else setStopped(t("pz-assistant:window.not_read"));
  };

  const confirm = async () => {
    const steps = stepsOf(rows);
    if (!steps.length || isBusy) return;
    setEditing(null);
    setStopped("");
    setStage("running");
    try {
      const run = await assistantService.run(steps);
      if (run.id === plan.id) finish(run.results);
      else void readBack();
    } catch (error) {
      const { code, message } = error as TPzError;
      if (code === "network" || code === "unknown") return void readBack();
      // Nothing ran: the plan is too old, AI was switched off, or the plan is not the person's.
      setStopped(code === "ai_off" ? t("pz-assistant:window.ai_off") : message || t("pz-assistant:window.not_done"));
      setStage("stopped");
    }
  };

  const close = () => {
    if (isBusy && !stopped) return;
    assistant.endReview();
  };

  /** Up and Down go from one row's checkbox to the next. */
  const arrow = (from: number, step: -1 | 1) => {
    const enabled = Array.from(list.current?.querySelectorAll<HTMLElement>(ROW_CHECKBOX) ?? []);
    const index = enabled.findIndex((checkbox) => checkbox.dataset.planRow === String(from));
    enabled[index + step]?.focus();
  };

  const title = () => {
    if (stage !== "done") return t("pz-assistant:window.title", { count: rows.length });
    const unknown = rows.filter(({ result }) => result?.state === "unconfirmed").length;
    if (unknown) return t("pz-assistant:recovery.partial", { done, unknown });
    return notDone
      ? t("pz-assistant:window.done_some", { done, notDone })
      : t("pz-assistant:window.done_all", { done });
  };

  const readers = () => {
    if (place === null) return t("pz-assistant:window.only_you");
    if (!place) return null;
    const project = getProjectById(place);
    const told = rows.find(({ action }) => action.readers?.project_id === place)?.action.readers?.members;
    const members = told ?? project?.members?.length;
    return members
      ? t("pz-assistant:window.readers", { count: members, project: project?.name ?? "" })
      : t("pz-assistant:window.readers_unknown", { project: project?.name ?? "" });
  };

  return (
    <Dialog
      open
      disablePointerDismissal
      onOpenChange={(open, { reason, cancel }) => {
        if (open) return;
        // Escape closes an open row first.
        if (reason === "escape-key" && editing !== null) {
          cancel();
          return endEditing(editing);
        }
        if (isBusy && !stopped) return cancel();
        close();
      }}
    >
      {/* On a phone the window fills the screen, in one column. */}
      <DialogContent size={isPhone ? "full" : "md"} {...focus}>
        <DialogMain>
          <DialogHeader>
            <DialogHeading>
              <DialogTitle>{title()}</DialogTitle>
              <DialogDescription>{t("pz-assistant:window.lead")}</DialogDescription>
            </DialogHeading>
          </DialogHeader>
          {creates && stage === "reviewing" && (
            <div className="flex shrink-0 flex-col gap-1.5 px-4 py-2 max-md:[--control-height-lg:2.75rem] sm:px-6">
              <label htmlFor="pz-plan-place" className="text-body-xs-medium text-secondary">
                {t("pz-assistant:window.create_in")}
              </label>
              <div className="max-w-80">
                <PlaceSelect
                  id="pz-plan-place"
                  value={place}
                  variant="select-lg"
                  disabled={isMoving}
                  onChange={(project) => void move(project)}
                />
              </div>
              {readers() && (
                <p className="flex items-start gap-1.5 text-caption-md-regular text-secondary">
                  <InfoOutline className="mt-px size-3.5 shrink-0" aria-hidden="true" />
                  {readers()}
                </p>
              )}
            </div>
          )}

          <div
            ref={all}
            className="flex shrink-0 items-center justify-between gap-3 border-y border-subtle px-4 py-2 max-md:min-h-11 sm:px-6"
          >
            <Checkbox
              label={t("pz-assistant:window.select_all")}
              checked={state === "all"}
              indeterminate={state === "some"}
              disabled={isBusy || !rows.some(canCheck)}
              onCheckedChange={() => setRows(toggleAll)}
            />
            <span aria-live="polite" className={`${QUIET} tabular-nums`}>
              {t("pz-assistant:window.selected", { count, of })}
            </span>
          </div>
          <DialogBody>
            <div className="flex flex-col gap-4 pb-2">
              <ul ref={list} aria-label={t("pz-assistant:plan")} className="flex flex-col divide-y divide-subtle">
                {rows.map((row) => {
                  const { action } = row;
                  const under = [...dependentsOf(rows, action.n)];
                  return (
                    <PlanRow
                      key={action.n}
                      row={row}
                      draft={
                        action.kind === "request.send" ? rows.find((r) => r.action.kind === "request.draft") : undefined
                      }
                      stage={stage}
                      isEditing={editing === action.n}
                      isMoving={isMoving}
                      source={sources.find(({ n, kind }) => n === action.from?.n && kind === action.from?.kind)?.text}
                      isIndented={action.after.length > 0}
                      hasUncheckedDependents={
                        !row.checked && canCheck(row) && under.length > 0 && stage === "reviewing"
                      }
                      onToggle={(checked) => setRows((current) => toggle(current, action.n, checked))}
                      onChange={(name, value) => {
                        if (name === "project_id") void move(value as string | null, action.n);
                        else setRows((current) => changeField(current, action.n, name, value));
                      }}
                      onEdit={() => setEditing(action.n)}
                      onDoneEditing={() => endEditing(action.n)}
                      onArrow={(step) => arrow(action.n, step)}
                    />
                  );
                })}
              </ul>

              {stage === "lost" && (
                <p role="status" className="text-body-xs-regular text-secondary">
                  {t("pz-assistant:window.lost")}
                </p>
              )}
              {stopped && (
                <p role="alert" className="text-body-xs-regular text-danger-primary">
                  {stopped}
                </p>
              )}
            </div>
          </DialogBody>
        </DialogMain>
        <DialogActions>
          <div className="me-auto flex flex-col gap-0.5">
            <span role="status" className="sr-only">
              {stage === "running" ? t("pz-assistant:window.doing", { count }) : stage === "done" ? title() : ""}
            </span>
            {waiting > 0 && stage === "reviewing" && (
              <div className="flex flex-wrap items-center gap-x-2">
                <p className="text-caption-md-regular text-secondary">
                  {t("pz-assistant:window.waiting", { count: waiting })}
                </p>
                {rows.some((row) => row.action.can_run && missing(row).length > 0) && (
                  <Button
                    variant="secondary"
                    size={isPhone ? "lg" : "md"}
                    stretch="auto"
                    label={t("pz-assistant:window.review_missing")}
                    onClick={focusMissing}
                  />
                )}
              </div>
            )}
            {isMoving && (
              <p role="status" className={QUIET}>
                {t("pz-assistant:window.loading_members")}
              </p>
            )}
            {moveFailed && (
              <p role="alert" className={QUIET}>
                {t("pz-assistant:window.members_unavailable")}
              </p>
            )}
            {fromStickies && stage !== "done" && <p className={QUIET}>{t("pz-assistant:window.stickies_stay")}</p>}
            {fromStickies && stage === "done" && (
              <p className={`${QUIET} flex flex-wrap gap-x-2`}>
                <span>{t("pz-assistant:window.stickies_there")}</span>
                {slug && (
                  <Link
                    href={`/${slug}/stickies/`}
                    className="text-caption-md-medium text-link-primary hover:text-link-primary-hover"
                  >
                    {t("pz-assistant:window.open_stickies")}
                  </Link>
                )}
              </p>
            )}
          </div>
          {stage === "lost" && stopped && (
            <Button
              variant="secondary"
              size={isPhone ? "lg" : "md"}
              stretch="auto"
              label={t("pz-assistant:window.read_again")}
              loading={isReading}
              onClick={() => void readBack()}
            />
          )}
          <Button
            ref={closeButton}
            variant="secondary"
            size={isPhone ? "lg" : "md"}
            stretch="auto"
            label={stage === "reviewing" ? t("cancel") : t("close")}
            disabled={isBusy && !stopped}
            onClick={close}
          />
          {(stage === "reviewing" || stage === "running" || (stage === "done" && count > 0)) && (
            <Button
              variant="primary"
              size={isPhone ? "lg" : "md"}
              stretch={isPhone ? "full" : "auto"}
              label={
                stage === "running"
                  ? t("pz-assistant:window.doing", { count: stepsOf(rows).length })
                  : count
                    ? t("pz-assistant:window.confirm", { count })
                    : t("pz-assistant:window.check_one")
              }
              disabled={!count || stage === "running" || isMoving}
              loading={stage === "running"}
              onClick={() => void confirm()}
            />
          )}
        </DialogActions>
      </DialogContent>
    </Dialog>
  );
});
