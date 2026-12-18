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
  DialogHeader,
  DialogHeading,
  DialogMain,
  DialogTitle,
} from "@makeplane/propel/components/dialog";
import { InfoOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { useLabel } from "@/hooks/store/use-label";
import { useMember } from "@/hooks/store/use-member";
import { useProject } from "@/hooks/store/use-project";
import { useProjectState } from "@/hooks/store/use-project-state";
import { useWorkspace } from "@/hooks/store/use-workspace";
import { assistantService } from "@/orgdesk/services/assistant.service";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import { useOrgdesk } from "@/orgdesk/store/use-orgdesk";
import type { TPlan, TResult } from "./ask";
import {
  canCheck,
  change,
  commonPlace,
  CREATES,
  dependentsOf,
  isDone,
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
import { PlaceSelect } from "./place-select";
import { PlanRow } from "./plan-row";
import type { TStage } from "./plan-row";

const QUIET = "text-caption-md-regular text-tertiary";

/** The confirmation window of the newest plan. Nothing is done before Confirm, and Confirm does exactly what it shows. */
export const PlanWindow = observer(function PlanWindow() {
  const { assistant } = useOrgdesk();
  const { isReviewing, planned } = assistant;
  const plan = planned?.answer.plan;
  if (!isReviewing || !planned || !plan?.steps.length) return null;
  const sources = planned.answer.read.flatMap(({ lines }) => lines);
  return <Window key={plan.id} plan={plan} sources={sources} />;
});

type TSource = { n: number; kind: string; text: string };

const Window = observer(function Window({ plan, sources }: { plan: TPlan; sources: TSource[] }) {
  const { assistant } = useOrgdesk();
  const { t } = useTranslation();
  const { currentWorkspace } = useWorkspace();
  const { getProjectById } = useProject();
  const { fetchProjectStates } = useProjectState();
  const { fetchProjectLabels } = useLabel();
  const {
    project: { getProjectMemberIds, fetchProjectMembers },
  } = useMember();
  const [rows, setRows] = useState<TRow[]>(() => rowsOf(plan.steps));
  const [stage, setStage] = useState<TStage>("reviewing");
  const [stopped, setStopped] = useState("");
  const [isReading, setIsReading] = useState(false);
  const [editing, setEditing] = useState<number | null>(null);
  const slug = currentWorkspace?.slug;
  const isPhone = matchMedia("(max-width: 767px)").matches;

  // Focus starts on "Select all". Propel passes initialFocus on to Base UI's popup but does not name it in its type.
  const all = useRef<HTMLDivElement>(null);
  const focus = {
    initialFocus: () =>
      all.current?.querySelector<HTMLElement>('[role="checkbox"]:not([aria-disabled="true"])') ?? true,
  };

  // The chips name the statuses, labels and people of the projects that the tasks go to.
  const places = [...new Set(rows.map(placeOf).filter((place): place is string => !!place))];
  useEffect(() => {
    if (!slug) return;
    for (const place of places) {
      void fetchProjectStates(slug, place).catch(() => undefined);
      void fetchProjectLabels(slug, place).catch(() => undefined);
      if (!getProjectMemberIds(place, false)) void fetchProjectMembers(slug, place).catch(() => undefined);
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

  const finish = (results: TResult[]) => {
    setRows((current) => withResults(current, results));
    assistant.setRun(results);
    setStage("done");
  };

  /** The run goes on without the connection. Its rows tell what it did. */
  const readBack = async () => {
    setStage("lost");
    setIsReading(true);
    try {
      const run = await assistantService.latest();
      if (run.id === plan.id) return finish(run.results);
      setStopped(t("od-assistant:window.not_read"));
    } catch {
      setStopped(t("od-assistant:window.not_read"));
    } finally {
      setIsReading(false);
    }
  };

  const confirm = async () => {
    const steps = stepsOf(rows);
    if (!steps.length) return;
    setEditing(null);
    setStopped("");
    setStage("running");
    try {
      finish((await assistantService.run(steps)).results);
    } catch (error) {
      const { code, message } = error as TOdError;
      if (code === "network" || code === "unknown") return void readBack();
      // Nothing ran: the plan is too old, AI was switched off, or the plan is not the person's.
      setStopped(code === "ai_off" ? t("od-assistant:window.ai_off") : message || t("od-assistant:window.not_done"));
      setStage("stopped");
    }
  };

  const close = () => {
    if (isBusy && !stopped) return;
    assistant.endReview();
  };

  /** Up and Down go from one row's checkbox to the next. */
  const arrow = (from: number, step: -1 | 1) => {
    const order = rows.map(({ action }) => action.n);
    const next = order[order.indexOf(from) + step];
    if (next !== undefined) document.querySelector<HTMLElement>(`[data-plan-row="${next}"]`)?.focus();
  };

  const title = () => {
    if (stage !== "done") return t("od-assistant:window.title", { count: rows.length });
    return notDone
      ? t("od-assistant:window.done_some", { done, notDone })
      : t("od-assistant:window.done_all", { done });
  };

  const readers = () => {
    if (place === null) return t("od-assistant:window.only_you");
    if (!place) return null;
    const project = getProjectById(place);
    const told = rows.find(({ action }) => action.readers?.project_id === place)?.action.readers?.members;
    const members = told ?? project?.members?.length;
    return members
      ? t("od-assistant:window.readers", { count: members, project: project?.name ?? "" })
      : t("od-assistant:window.readers_unknown", { project: project?.name ?? "" });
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
          return setEditing(null);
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
            </DialogHeading>
          </DialogHeader>
          <DialogBody>
            <div className="flex flex-col gap-4 pb-2">
              <p className="text-body-xs-regular text-secondary">{t("od-assistant:window.lead")}</p>

              {creates && stage === "reviewing" && (
                <div className="flex flex-col gap-1.5">
                  <label htmlFor="od-plan-place" className="text-body-xs-medium text-secondary">
                    {t("od-assistant:window.create_in")}
                  </label>
                  <div className="max-w-80">
                    <PlaceSelect
                      id="od-plan-place"
                      value={place}
                      variant="select-lg"
                      onChange={(project) => setRows((current) => setPlace(current, project, membersOf(project)))}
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

              <div className="flex flex-col">
                <div ref={all} className="flex items-center justify-between gap-3 border-y border-subtle py-2">
                  <Checkbox
                    label={t("od-assistant:window.select_all")}
                    checked={state === "all"}
                    indeterminate={state === "some"}
                    disabled={isBusy || of === 0}
                    onCheckedChange={() => setRows(toggleAll)}
                  />
                  <span aria-live="polite" className={`${QUIET} tabular-nums`}>
                    {t("od-assistant:window.selected", { count, of })}
                  </span>
                </div>
                <ul aria-label={t("od-assistant:plan")} className="flex flex-col divide-y divide-subtle">
                  {rows.map((row) => {
                    const { action } = row;
                    const under = [...dependentsOf(rows, action.n)];
                    return (
                      <PlanRow
                        key={action.n}
                        row={row}
                        stage={stage}
                        isEditing={editing === action.n}
                        source={sources.find(({ n, kind }) => n === action.from?.n && kind === action.from?.kind)?.text}
                        isIndented={action.after.length > 0}
                        hasUncheckedDependents={
                          !row.checked && canCheck(row) && under.length > 0 && stage === "reviewing"
                        }
                        onToggle={(checked) => setRows((current) => toggle(current, action.n, checked))}
                        onChange={(name, value) =>
                          setRows((current) =>
                            current.map((each) =>
                              each === row || each.action.n === action.n
                                ? change(
                                    each,
                                    name,
                                    value,
                                    name === "project_id" ? membersOf(value as string | null) : undefined
                                  )
                                : each
                            )
                          )
                        }
                        onEdit={() => setEditing(action.n)}
                        onDoneEditing={() => {
                          setEditing(null);
                          document.querySelector<HTMLElement>(`[data-plan-row="${action.n}"]`)?.focus();
                        }}
                        onArrow={(step) => arrow(action.n, step)}
                      />
                    );
                  })}
                </ul>
              </div>

              {stage === "lost" && (
                <p role="status" className="text-body-xs-regular text-secondary">
                  {t("od-assistant:window.lost")}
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
            {waiting > 0 && stage === "reviewing" && (
              <p className="text-caption-md-regular text-secondary">
                {t("od-assistant:window.waiting", { count: waiting })}
              </p>
            )}
            {fromStickies && stage !== "done" && <p className={QUIET}>{t("od-assistant:window.stickies_stay")}</p>}
            {fromStickies && stage === "done" && (
              <p className={`${QUIET} flex flex-wrap gap-x-2`}>
                {t("od-assistant:window.stickies_there")}
                {slug && (
                  <Link
                    href={`/${slug}/stickies/`}
                    className="text-caption-md-medium text-link-primary hover:text-link-primary-hover"
                  >
                    {t("od-assistant:window.open_stickies")}
                  </Link>
                )}
              </p>
            )}
          </div>
          {stage === "lost" && stopped && (
            <Button
              variant="secondary"
              size="md"
              stretch="auto"
              label={t("od-assistant:window.read_again")}
              loading={isReading}
              onClick={() => void readBack()}
            />
          )}
          <Button
            variant="secondary"
            size="md"
            stretch="auto"
            label={stage === "reviewing" ? t("cancel") : t("close")}
            disabled={isBusy && !stopped}
            onClick={close}
          />
          {(stage === "reviewing" || stage === "running" || (stage === "done" && count > 0)) && (
            <Button
              variant="primary"
              size="md"
              stretch={isPhone ? "full" : "auto"}
              label={
                stage === "running"
                  ? t("od-assistant:window.doing", { count: stepsOf(rows).length })
                  : count
                    ? t("od-assistant:window.confirm", { count })
                    : t("od-assistant:window.check_one")
              }
              disabled={!count || stage === "running"}
              loading={stage === "running"}
              onClick={() => void confirm()}
            />
          )}
        </DialogActions>
      </DialogContent>
    </Dialog>
  );
});
