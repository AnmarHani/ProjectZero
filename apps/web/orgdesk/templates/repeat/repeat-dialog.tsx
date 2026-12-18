// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useState } from "react";
import { observer } from "mobx-react";
import useSWR, { useSWRConfig } from "swr";
import { startOfToday } from "date-fns";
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
import { RadioGroupField, RadioGroupFieldOption } from "@makeplane/propel/components/radio-group-field";
import { SelectField } from "@makeplane/propel/components/select-field";
import { ConfirmDialog } from "@plane/blocks/dialog";
import { setToast } from "@plane/blocks/toast";
import { useTranslation } from "@plane/i18n";
import { ProjectSelect } from "@/components/dropdowns/project/project-select";
import { useUser } from "@/hooks/store/user";
import { RepeatDetails } from "@/orgdesk/components/personal-tasks/repeat";
import { REPEAT_UNITS } from "@/orgdesk/components/personal-tasks/schedule";
import type { TOdError } from "@/orgdesk/services/od-api.service";
import type { TRepeat } from "@/orgdesk/services/personal-task.service";
import { templateService } from "@/orgdesk/services/template.service";
import type { TSchedule, TScheduleAsk, TTemplate } from "@/orgdesk/services/template.service";
import { firstStart, isSchedulesKey, payloadDay } from "./schedule-text";
import { answersOf, payloadOf } from "./answers";
import type { TScheduleAnswers } from "./answers";
import { ScheduleValues } from "./schedule-values";

/** The work item that "Repeat" was chosen on, with the dates its next one is counted from. */
export type TRepeatedItem = { id: string; projectId: string; start: string | null; due: string | null };

type Props = { onClose: () => void } & (
  | { schedule: TSchedule; workItem?: undefined; template?: undefined }
  | { schedule?: undefined; workItem: TRepeatedItem; template?: undefined }
  /** "Repeat" in a template's menu: the project and the values are chosen here. */
  | { schedule?: undefined; workItem?: undefined; template: TTemplate }
);

type THow = "rule" | "after";
const MOST_DAYS = 365;

/** What the server stores of a rule, without the day of the month it keeps by itself. */
const ruleOf = (repeat: TSchedule["repeat"]): TRepeat =>
  repeat
    ? { unit: repeat.unit, every: repeat.every, ...(repeat.days ? { days: repeat.days } : {}) }
    : { unit: "month", every: 1 };
const asDays = (text: string) => Math.min(MOST_DAYS, Math.max(0, Math.floor(Number(text) || 0)));
const FIELD_ERRORS = new Set([
  "in_the_past",
  "before_start",
  "required",
  "max_value",
  "min_value",
  "not_in_project",
  "invalid",
]);

/**
 * "Repeat" on a work item or in a template's menu, and the same dialog for a schedule that exists (design 11.14,
 * "Repeating"): the project, for a template; how often, or a number of days after the last one is finished; when the
 * next one starts; how many days before its start each one is made; what each variable is filled in with; and when it
 * stops. Only the owner changes what it makes; a manager of the project may pause, resume, end, make the next one now
 * or stop it.
 */
export const RepeatDialog = observer(function RepeatDialog(props: Props) {
  const { onClose, schedule, workItem, template } = props;
  const { t } = useTranslation();
  const { data: me, projectsWithCreatePermissions } = useUser();
  const { mutate } = useSWRConfig();
  const today = startOfToday();
  const shapes = schedule ? schedule.can.change : true;
  const kind = schedule?.template.kind ?? template?.kind ?? "work_item";
  // The variables are read for whoever may change what it makes; a manager leaves the values as they are.
  const read = template?.id ?? (schedule?.can.change ? schedule.template.id : null);
  const { data: detail } = useSWR(read ? ["od-template", read] : null, () => templateService.read(read!));
  const variables = detail?.payload?.variables ?? null;
  const [answers, setAnswers] = useState<TScheduleAnswers | null>(null);
  useEffect(() => {
    if (variables && !answers) setAnswers(answersOf(variables, schedule?.values ?? null, me?.id));
  }, [variables, answers, schedule, me]);
  const [project, setProject] = useState<string | null>(null);
  const [how, setHow] = useState<THow>(schedule && !schedule.repeat ? "after" : "rule");
  const [rule, setRule] = useState<TRepeat>(ruleOf(schedule?.repeat ?? null));
  const [after, setAfter] = useState(String(schedule?.after_done_days ?? 1));
  const base = workItem ? (workItem.start ?? workItem.due) : null;
  const [start, setStart] = useState(() => {
    if (schedule) return schedule.next_start_on ?? "";
    return workItem ? firstStart(base, rule, today) : payloadDay(today);
  });
  // A start the person chose stays when the rule changes.
  const [startChosen, setStartChosen] = useState(!!schedule);
  const [ahead, setAhead] = useState(String(schedule?.ahead_days ?? 0));
  const [ends, setEnds] = useState(schedule?.ends_on ?? "");
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<{
    fields: Record<string, string>;
    values: Record<string, string>;
    problems: string[];
    message: string;
  }>();
  const [stopping, setStopping] = useState(false);
  const person = schedule?.owner.display_name ?? me?.display_name ?? "";
  // From a work item, days after it is finished count from that work item.
  const waitsForItem = !!workItem && how === "after";

  const changeRule = (next: TRepeat) => {
    setRule(next);
    if (!startChosen && workItem) setStart(firstStart(base, next, today));
  };

  const fieldError = (field: string) => {
    const code = failure?.fields[field];
    if (!code) return undefined;
    return t(`od-templates:repeat.error.${FIELD_ERRORS.has(code) ? code : "invalid"}`);
  };

  const refresh = () => mutate(isSchedulesKey);

  const fail = (refusal: unknown) => {
    const error = refusal as TOdError;
    const details = error.details ?? {};
    const fields = (details.fields as Record<string, unknown> | undefined) ?? {};
    const problems = (details.problems as { message: string }[] | undefined) ?? [];
    // A wrong value is named by its variable: `{values: {key: code}}`.
    const values = (fields.values && typeof fields.values === "object" ? fields.values : {}) as Record<string, unknown>;
    setFailure({
      fields: Object.fromEntries(
        Object.entries(fields)
          .filter(([key]) => key !== "values")
          .map(([key, code]) => [key, String(code)])
      ),
      values: Object.fromEntries(Object.entries(values).map(([key, code]) => [key, String(code)])),
      problems: problems.map((problem) => problem.message),
      message: error.message || t("od-common:try_again"),
    });
  };

  const act = async (work: () => Promise<unknown>, done?: string) => {
    setBusy(true);
    setFailure(undefined);
    try {
      await work();
      await refresh();
      if (done) setToast({ type: "success", title: done });
      onClose();
    } catch (refusal) {
      fail(refusal);
      setBusy(false);
    }
  };

  const shape = (): Partial<TScheduleAsk> => ({
    ...(how === "rule" ? { repeat: rule, after_done_days: null } : { repeat: null, after_done_days: asDays(after) }),
    ahead_days: asDays(ahead),
    ends_on: ends || null,
    ...(variables && answers && variables.length > 0 ? { values: payloadOf(variables, answers) } : {}),
  });

  const save = () => {
    if (template) {
      if (!project) return;
      return act(
        () => templateService.addSchedule({ template: template.id, project, ...shape(), start_on: start || null }),
        t("od-templates:repeat.saved")
      );
    }
    if (!schedule && workItem)
      return act(
        () =>
          templateService.addSchedule({
            work_item: workItem.id,
            project: workItem.projectId,
            ...shape(),
            ...(waitsForItem ? {} : { start_on: start || null }),
          }),
        t("od-templates:repeat.saved")
      );
    if (!schedule) return;
    const changed = start && start !== schedule.next_start_on ? { ...shape(), start_on: start } : shape();
    return act(
      () => templateService.changeSchedule(schedule.id, shapes ? changed : { ends_on: ends || null }),
      t("od-templates:repeat.changed")
    );
  };

  const numberField = (field: "after_done_days" | "ahead_days", value: string, onChange: (text: string) => void) => (
    <InputField
      size="lg"
      orientation="vertical"
      type="number"
      inputMode="numeric"
      min={0}
      max={MOST_DAYS}
      dir="ltr"
      label={t(`od-templates:repeat.${field === "ahead_days" ? "ahead" : "after_days"}`)}
      hint={field === "ahead_days" ? t("od-templates:repeat.ahead_hint") : undefined}
      error={fieldError(field)}
      value={value}
      disabled={!shapes || busy}
      onChange={(event) => onChange(event.target.value)}
    />
  );

  return (
    <>
      <Dialog open onOpenChange={(open) => !open && !busy && onClose()}>
        <DialogContent size="md">
          <form
            className="contents"
            noValidate
            onSubmit={(event) => {
              event.preventDefault();
              event.stopPropagation();
              void save();
            }}
          >
            <DialogMain>
              <DialogHeader>
                <DialogHeading>
                  <DialogTitle>
                    {schedule
                      ? t("od-templates:repeat.change_title", {
                          name: schedule.template.label ?? t("od-templates:repeat.a_template"),
                        })
                      : template
                        ? t("od-templates:repeat.template_title", { name: template.name.label })
                        : t("od-templates:repeat.new_title")}
                  </DialogTitle>
                </DialogHeading>
              </DialogHeader>
              <DialogBody>
                <div className="flex flex-col gap-4 pb-2">
                  {schedule?.pause_message && (
                    <p className="text-body-sm-regular text-secondary" role="status">
                      {t("od-templates:repeat.paused_because", { reason: schedule.pause_message })}
                    </p>
                  )}
                  {template && (
                    <div className="flex flex-col gap-1.5">
                      <span className="text-body-sm-medium text-primary">{t("od-templates:repeat.project")}</span>
                      <ProjectSelect
                        value={project}
                        onChange={setProject}
                        filterOption={(id) => id in (projectsWithCreatePermissions ?? {})}
                        placeholder={t("od-templates:repeat.choose_project")}
                        variant="select-lg"
                      />
                      {fieldError("project") && (
                        <p className="text-body-xs-regular text-danger-primary">{fieldError("project")}</p>
                      )}
                    </div>
                  )}
                  {kind === "work_item" ? (
                    <RadioGroupField<THow>
                      name="od-repeat-how"
                      size="lg"
                      density="compact"
                      orientation="vertical"
                      label={t("od-templates:repeat.how")}
                      value={how}
                      disabled={!shapes || busy}
                      onValueChange={(value) => setHow(value)}
                    >
                      <RadioGroupFieldOption value="rule" label={t("od-templates:repeat.how_rule")} />
                      <RadioGroupFieldOption value="after" label={t("od-templates:repeat.how_after")} />
                    </RadioGroupField>
                  ) : null}
                  {how === "rule" ? (
                    <div className="flex flex-col gap-2">
                      <SelectField
                        size="lg"
                        label={t("od-templates:repeat.often")}
                        value={rule.unit}
                        disabled={!shapes || busy}
                        onValueChange={(unit) => unit && changeRule({ unit: unit as TRepeat["unit"], every: 1 })}
                        options={REPEAT_UNITS.map((unit) => ({ value: unit, label: t(`od-personal:repeat.${unit}`) }))}
                      />
                      {shapes && <RepeatDetails value={rule} onChange={changeRule} />}
                      {fieldError("repeat") && (
                        <p className="text-body-xs-regular text-danger-primary">{fieldError("repeat")}</p>
                      )}
                    </div>
                  ) : (
                    numberField("after_done_days", after, setAfter)
                  )}
                  {waitsForItem ? (
                    <p className="text-body-sm-regular text-tertiary">
                      {t("od-templates:repeat.waits_for_item", { n: asDays(after) })}
                    </p>
                  ) : (
                    <InputField
                      size="lg"
                      orientation="vertical"
                      type="date"
                      label={t("od-templates:repeat.start")}
                      hint={schedule && !schedule.next_start_on ? t("od-templates:repeat.start_waiting") : undefined}
                      error={fieldError("start_on")}
                      min={payloadDay(today)}
                      value={start}
                      disabled={!shapes || busy}
                      onChange={(event) => {
                        setStart(event.target.value);
                        setStartChosen(true);
                      }}
                    />
                  )}
                  {numberField("ahead_days", ahead, setAhead)}
                  {shapes && variables && answers && (
                    <ScheduleValues
                      variables={variables}
                      answers={answers}
                      onChange={setAnswers}
                      projectId={project ?? schedule?.project.id}
                      start={start || undefined}
                      errors={failure?.values ?? {}}
                      disabled={busy}
                    />
                  )}
                  <InputField
                    size="lg"
                    orientation="vertical"
                    type="date"
                    label={t("od-templates:repeat.ends")}
                    hint={t("od-templates:repeat.ends_hint")}
                    error={fieldError("ends_on")}
                    min={start || payloadDay(today)}
                    value={ends}
                    disabled={busy}
                    onChange={(event) => setEnds(event.target.value)}
                  />
                  {failure && (
                    <div className="flex flex-col gap-1 text-body-sm-regular text-danger-primary" role="alert">
                      <p>{failure.message}</p>
                      {failure.problems.length > 0 && (
                        <ul className="list-disc ps-5">
                          {failure.problems.map((problem) => (
                            <li key={problem}>{problem}</li>
                          ))}
                        </ul>
                      )}
                    </div>
                  )}
                  {person && (
                    <p className="text-body-xs-regular text-tertiary">{t("od-templates:repeat.as", { person })}</p>
                  )}
                </div>
              </DialogBody>
            </DialogMain>
            <DialogActions>
              {schedule && (
                <div className="me-auto flex flex-wrap items-center gap-2">
                  {schedule.can.delete && (
                    <Button
                      variant="secondary"
                      size="md"
                      stretch="auto"
                      label={t("od-templates:repeat.stop")}
                      disabled={busy}
                      onClick={() => setStopping(true)}
                    />
                  )}
                  {(schedule.can.pause || schedule.can.resume) && (
                    <Button
                      variant="secondary"
                      size="md"
                      stretch="auto"
                      label={t(`od-templates:repeat.${schedule.can.pause ? "pause" : "resume"}`)}
                      disabled={busy}
                      onClick={() =>
                        void act(() =>
                          templateService.changeSchedule(schedule.id, {
                            state: schedule.can.pause ? "paused" : "on",
                          })
                        )
                      }
                    />
                  )}
                  {schedule.can.run_now && (
                    <Button
                      variant="secondary"
                      size="md"
                      stretch="auto"
                      label={t("od-templates:repeat.run_now")}
                      disabled={busy}
                      onClick={() => void act(() => templateService.runNow(schedule.id), t("od-templates:repeat.made"))}
                    />
                  )}
                </div>
              )}
              <Button
                variant="secondary"
                size="md"
                stretch="auto"
                label={t("cancel")}
                disabled={busy}
                onClick={onClose}
              />
              <Button
                type="submit"
                variant="primary"
                size="md"
                stretch="auto"
                label={t(schedule ? "od-templates:repeat.save" : "od-templates:repeat.create")}
                loading={busy}
                disabled={
                  (!!schedule && !shapes && ends === (schedule.ends_on ?? "")) || (!!template && (!project || !answers))
                }
              />
            </DialogActions>
          </form>
        </DialogContent>
      </Dialog>
      {schedule && (
        <ConfirmDialog
          isOpen={stopping}
          isSubmitting={busy}
          variant="danger"
          title={t("od-templates:repeat.stop_title")}
          content={t("od-templates:repeat.stop_text")}
          primaryButtonText={{ default: t("od-templates:repeat.stop"), loading: t("od-templates:repeat.stopping") }}
          handleClose={() => !busy && setStopping(false)}
          handleSubmit={() => act(() => templateService.removeSchedule(schedule.id), t("od-templates:repeat.stopped"))}
        />
      )}
    </>
  );
});
