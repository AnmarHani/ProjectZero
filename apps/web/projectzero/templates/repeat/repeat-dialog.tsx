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
import { useAccess } from "@/projectzero/store/use-access";
import { useUser } from "@/hooks/store/user";
import { RepeatDetails } from "@/projectzero/components/personal-tasks/repeat";
import { REPEAT_UNITS } from "@/projectzero/components/personal-tasks/schedule";
import type { TPzError } from "@/projectzero/services/pz-api.service";
import type { TRepeat } from "@/projectzero/services/personal-task.service";
import { templateService } from "@/projectzero/services/template.service";
import type { TSchedule, TScheduleAsk, TTemplate } from "@/projectzero/services/template.service";
import { DayField } from "@/projectzero/components/day-field";
import { firstStart, isSchedulesKey, payloadDay } from "./schedule-text";
import { answersOf, payloadOf } from "./answers";
import type { TScheduleAnswers } from "./answers";
import { FirstOccurrence, useFirstOccurrence } from "./first-occurrence";
import { ScheduleValues } from "./schedule-values";

/** The work item that "Repeat" was chosen on, with the dates its next one is counted from. */
export type TRepeatedItem = { id: string; projectId: string; start: string | null; due: string | null };

type Props = { onClose: () => void; takeOver?: boolean; stop?: boolean } & (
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
const validDays = (text: string) => /^\d+$/.test(text) && Number(text) <= MOST_DAYS;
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
 * "Repeat" on a work item or in a template's menu, and the same dialog for a schedule that exists: the project, for a template; how often, or a number of days after the last one is finished; when the
 * next one starts; how many days before its start each one is made; what each variable is filled in with; and when it
 * stops. Only the owner changes what it makes; a manager of the project may pause, resume, end, make the next one now
 * or stop it.
 */
export const RepeatDialog = observer(function RepeatDialog(props: Props) {
  const { onClose, schedule, workItem, template } = props;
  const { t, currentLocale } = useTranslation();
  const { can } = useAccess();
  const { data: me, projectsWithCreatePermissions } = useUser();
  const { mutate } = useSWRConfig();
  const today = startOfToday();
  const shapes = schedule ? schedule.can.change : true;
  const taking = !!(props.takeOver && schedule?.can.resume_as_me);
  const kind = schedule?.template.kind ?? template?.kind ?? "work_item";
  // The variables are read for whoever may change what it makes; a manager leaves the values as they are.
  const read = template?.id ?? (schedule && (shapes || taking) ? schedule.template.id : null);
  const {
    data: detail,
    error: readError,
    mutate: retryRead,
  } = useSWR(
    read && me ? ["pz-repeat-template", me.id, currentLocale, read] : null,
    () => templateService.read(read!),
    { shouldRetryOnError: false }
  );
  const variables = detail?.payload?.variables ?? null;
  const [answers, setAnswers] = useState<TScheduleAnswers | null>(null);
  useEffect(() => {
    if (variables && !answers) setAnswers(answersOf(variables, taking ? null : (schedule?.values ?? null), me?.id));
  }, [variables, answers, schedule, me, taking]);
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
  const [startChosen, setStartChosen] = useState(false);
  const [ahead, setAhead] = useState(String(schedule?.ahead_days ?? 0));
  const [ends, setEnds] = useState(schedule?.ends_on ?? "");
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<{
    fields: Record<string, string>;
    values: Record<string, string>;
    problems: string[];
    message: string;
  }>();
  const [stopping, setStopping] = useState(!!props.stop);
  const person = (taking ? me?.display_name : (schedule?.owner.display_name ?? me?.display_name)) ?? "";
  // From a work item, days after it is finished count from that work item.
  const waitsForItem = !!workItem && how === "after";

  const changeRule = (next: TRepeat) => {
    setRule(next);
    if (!startChosen && workItem) setStart(firstStart(base, next, today));
  };

  const fieldError = (field: string) => {
    if ((field === "ahead_days" && !validDays(ahead)) || (field === "after_done_days" && !validDays(after)))
      return t("pz-templates:repeat.range");
    const code = failure?.fields[field] ?? wrong[field];
    if (!code) return undefined;
    return t(`pz-templates:repeat.error.${FIELD_ERRORS.has(code) ? code : "invalid"}`);
  };

  const refresh = () => mutate(isSchedulesKey);

  const fail = (refusal: unknown) => {
    const error = refusal as TPzError;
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
      message: error.message || t("pz-common:try_again"),
    });
  };

  const act = async (work: () => Promise<unknown>, done?: string) => {
    if (busy) return;
    setBusy(true);
    setFailure(undefined);
    try {
      await work();
      await refresh();
      if (done) setToast({ type: "success", title: done });
      onClose();
    } catch (refusal) {
      setStopping(false);
      fail(refusal);
      setBusy(false);
    }
  };

  const shape = (): Partial<TScheduleAsk> => ({
    ...(how === "rule"
      ? { repeat: rule.days?.length ? rule : { unit: rule.unit, every: rule.every }, after_done_days: null }
      : { repeat: null, after_done_days: Number(after) }),
    ahead_days: Number(ahead),
    ends_on: ends || null,
    ...(variables && answers && variables.length > 0 ? { values: payloadOf(variables, answers) } : {}),
  });

  const destination = workItem?.projectId ?? schedule?.project.id ?? project;
  const valid = validDays(ahead) && (how === "rule" || validDays(after));
  const waiting = waitsForItem || (!!schedule && how === "after" && !start && !!schedule.last_root_id);
  const sample = waiting || (!!schedule && !startChosen && start < payloadDay(today));
  const body: TScheduleAsk | null =
    (shapes || taking) &&
    valid &&
    destination &&
    (workItem || (read && variables && answers && !readError)) &&
    (start || waiting)
      ? {
          project: destination,
          ...(workItem ? { work_item: workItem.id } : { template: read! }),
          ...shape(),
          ...(sample ? {} : { start_on: start }),
        }
      : null;
  const preview = useFirstOccurrence(stopping ? null : body);
  // The first occurrence is worked out while one writes, and names what is wrong as saving would.
  const wrong = (preview.error?.details?.fields ?? {}) as Record<string, string> & { values?: Record<string, string> };
  const locked =
    busy || (shapes || taking ? !body || preview.loading || !preview.plan?.ok : ends === (schedule?.ends_on ?? ""));
  const save = () => {
    if (locked) return;
    if (!schedule && body) return act(() => templateService.addSchedule(body), t("pz-templates:repeat.saved"));
    if (taking && schedule && body)
      return act(
        () =>
          templateService.changeSchedule(schedule.id, { state: "on", resume_as_me: true, values: body.values ?? {} }),
        t("pz-templates:repeat.changed")
      );
    if (!schedule) return;
    const changed = start && start !== schedule.next_start_on ? { ...shape(), start_on: start } : shape();
    return act(
      () => templateService.changeSchedule(schedule.id, shapes ? changed : { ends_on: ends || null }),
      t("pz-templates:repeat.changed")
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
      label={t(`pz-templates:repeat.${field === "ahead_days" ? "ahead" : "after_days"}`)}
      hint={field === "ahead_days" ? t("pz-templates:repeat.ahead_hint") : undefined}
      error={fieldError(field)}
      value={value}
      disabled={!shapes || busy}
      onChange={(event) => onChange(event.target.value)}
    />
  );

  return (
    <>
      <Dialog open={!(props.stop && stopping)} onOpenChange={(open) => !open && !busy && onClose()}>
        <DialogContent size="lg">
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
                      ? t("pz-templates:repeat.change_title", {
                          name: schedule.template.label ?? t("pz-templates:repeat.a_template"),
                        })
                      : template
                        ? t("pz-templates:repeat.template_title", { name: template.name.label })
                        : t("pz-templates:repeat.new_title")}
                  </DialogTitle>
                </DialogHeading>
              </DialogHeader>
              <DialogBody>
                <div className="flex flex-col gap-4 pb-2">
                  {schedule?.pause_message && (
                    <p className="text-body-sm-regular text-secondary" role="status">
                      {t("pz-templates:repeat.paused_because", { reason: schedule.pause_message })}
                    </p>
                  )}
                  {workItem && (
                    <p className="text-body-sm-regular text-secondary">{t("pz-templates:repeat.private_copy")}</p>
                  )}
                  {taking && (
                    <p className="text-body-sm-regular text-secondary">{t("pz-templates:repeat.take_over_about")}</p>
                  )}
                  {template && (
                    <div className="flex flex-col gap-1.5">
                      <span className="text-body-sm-medium text-primary">{t("pz-templates:repeat.project")}</span>
                      <ProjectSelect
                        value={project}
                        onChange={setProject}
                        filterOption={(id) =>
                          id in (projectsWithCreatePermissions ?? {}) &&
                          can("project.items.write", { project: id }) &&
                          can("project.read", { project: id })
                        }
                        placeholder={t("pz-templates:repeat.choose_project")}
                        variant="select-lg"
                      />
                      {fieldError("project") && (
                        <p className="text-body-xs-regular text-danger-primary">{fieldError("project")}</p>
                      )}
                    </div>
                  )}
                  {kind === "work_item" ? (
                    <RadioGroupField<THow>
                      name="pz-repeat-how"
                      size="lg"
                      density="compact"
                      orientation="vertical"
                      label={t("pz-templates:repeat.how")}
                      value={how}
                      disabled={!shapes || busy}
                      onValueChange={(value) => setHow(value)}
                    >
                      <RadioGroupFieldOption value="rule" label={t("pz-templates:repeat.how_rule")} />
                      <RadioGroupFieldOption value="after" label={t("pz-templates:repeat.how_after")} />
                    </RadioGroupField>
                  ) : null}
                  {how === "rule" ? (
                    <div className="flex flex-col gap-2">
                      <SelectField
                        size="lg"
                        label={t("pz-templates:repeat.often")}
                        value={rule.unit}
                        disabled={!shapes || busy}
                        onValueChange={(unit) => unit && changeRule({ unit: unit as TRepeat["unit"], every: 1 })}
                        options={REPEAT_UNITS.map((unit) => ({ value: unit, label: t(`pz-personal:repeat.${unit}`) }))}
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
                      {t("pz-templates:repeat.waits_for_item", { n: Number(after) })}
                    </p>
                  ) : (
                    <DayField
                      required
                      label={t("pz-templates:repeat.start")}
                      hint={schedule && !schedule.next_start_on ? t("pz-templates:repeat.start_waiting") : undefined}
                      error={fieldError("start_on")}
                      min={payloadDay(today)}
                      value={start}
                      disabled={!shapes || busy}
                      onChange={(day) => {
                        setStart(day);
                        setStartChosen(true);
                      }}
                    />
                  )}
                  {numberField("ahead_days", ahead, setAhead)}
                  {read && (readError || (detail && !detail.payload)) && (
                    <p role="alert" className="text-body-sm-regular text-danger-primary">
                      {t("pz-templates:repeat.unavailable")}{" "}
                      <Button
                        variant="secondary"
                        size="xs"
                        stretch="auto"
                        label={t("common.retry")}
                        onClick={() => void retryRead()}
                      />
                    </p>
                  )}
                  {(shapes || taking) && variables && answers && (
                    <ScheduleValues
                      variables={variables}
                      answers={answers}
                      onChange={setAnswers}
                      projectId={project ?? schedule?.project.id}
                      start={start || undefined}
                      errors={wrong.values ?? failure?.values ?? {}}
                      disabled={busy}
                    />
                  )}
                  <DayField
                    label={t("pz-templates:repeat.ends")}
                    hint={t("pz-templates:repeat.ends_hint")}
                    error={fieldError("ends_on")}
                    min={start || payloadDay(today)}
                    value={ends}
                    disabled={busy || taking}
                    onChange={setEnds}
                  />
                  {body && <FirstOccurrence preview={preview} projectId={body.project} waiting={sample} />}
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
                    <p className="text-body-xs-regular text-tertiary">{t("pz-templates:repeat.as", { person })}</p>
                  )}
                </div>
              </DialogBody>
            </DialogMain>
            <DialogActions>
              <div className="flex w-full flex-wrap items-center justify-end gap-2">
                {schedule && !taking && (
                  <div className="me-auto flex flex-wrap items-center gap-2">
                    {schedule.can.delete && (
                      <Button
                        variant="secondary"
                        size="md"
                        stretch="auto"
                        label={t("pz-templates:repeat.stop")}
                        disabled={busy}
                        onClick={() => setStopping(true)}
                      />
                    )}
                    {(schedule.can.pause || schedule.can.resume) && (
                      <Button
                        variant="secondary"
                        size="md"
                        stretch="auto"
                        label={t(`pz-templates:repeat.${schedule.can.pause ? "pause" : "resume"}`)}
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
                        label={t("pz-templates:repeat.run_now")}
                        disabled={busy}
                        onClick={() =>
                          void act(() => templateService.runNow(schedule.id), t("pz-templates:repeat.made"))
                        }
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
                  label={t(
                    taking
                      ? "pz-templates:repeat.take_over"
                      : schedule
                        ? "pz-templates:repeat.save"
                        : "pz-templates:repeat.create"
                  )}
                  loading={busy}
                  disabled={locked}
                />
              </div>
            </DialogActions>
          </form>
        </DialogContent>
      </Dialog>
      {schedule && (
        <ConfirmDialog
          isOpen={stopping}
          isSubmitting={busy}
          variant="danger"
          title={t("pz-templates:repeat.stop_title")}
          content={t("pz-templates:repeat.stop_text")}
          primaryButtonText={{ default: t("pz-templates:repeat.stop"), loading: t("pz-templates:repeat.stopping") }}
          handleClose={() => !busy && (props.stop ? onClose() : setStopping(false))}
          handleSubmit={() => act(() => templateService.removeSchedule(schedule.id), t("pz-templates:repeat.stopped"))}
        />
      )}
    </>
  );
});
