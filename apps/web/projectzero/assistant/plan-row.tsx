// SPDX-License-Identifier: AGPL-3.0-only

import { useEffect, useRef } from "react";
import { observer } from "mobx-react";
import Link from "next/link";
import { Checkbox } from "@makeplane/propel/components/checkbox";
import { CircularProgress } from "@makeplane/propel/components/circular-progress";
import { Input } from "@makeplane/propel/components/input";
import { TextButton } from "@makeplane/propel/components/text-button";
import { Tooltip } from "@makeplane/propel/components/tooltip";
import { CloseCircleOutline, DueDateOutline, TickCircleOutline, WarningTriangleOutline } from "@makeplane/propel/icons";
import { StateGroupIcon } from "@plane/blocks/icons";
import { DateSelect } from "@plane/blocks/property-select";
import { useTranslation } from "@plane/i18n";
import type { TIssuePriorities } from "@plane/types";
import { cn, getDate, renderFormattedPayloadDate } from "@plane/utils";
import { CycleSelect } from "@/components/dropdowns/cycle/cycle-select";
import { Before, CommentField, MoveTask, ParentItem, PlanLabels } from "./change-fields";
import { RequestDraft, SendRequest } from "./request-rows";
import { proposed } from "./follow-up";
import { MemberSelect } from "@/components/dropdowns/member/member-select";
import { ModuleSelect } from "@/components/dropdowns/module/module-select";
import { PrioritySelect } from "@/components/dropdowns/priority/priority-select";
import { StateSelect } from "@/components/dropdowns/state/state-select";
import { useProject } from "@/hooks/store/use-project";
import { useProjectState } from "@/hooks/store/use-project-state";
import { useUserProfile } from "@/hooks/store/user";
import type { TAction } from "./ask";
import { canCheck, isDone, kindOf, marksOf, missing, placeOf, textOf, valueOf } from "./confirm";
import type { TRow } from "./confirm";
import { PlaceSelect } from "./place-select";
import { RowText } from "./row-text";

export type TStage = "reviewing" | "running" | "done" | "lost" | "stopped";

type Props = {
  draft?: TRow;
  row: TRow;
  stage: TStage;
  isEditing: boolean;
  /** The text of the sticky, task or note the action came from. */
  source: string | undefined;
  /** It waits for another row, so it is drawn under it. */
  isIndented: boolean;
  /** Unchecking it unchecked rows under it. */
  hasUncheckedDependents: boolean;
  isMoving: boolean;
  onToggle: (checked: boolean) => void;
  onChange: (name: string, value: unknown) => void;
  onEdit: () => void;
  onDoneEditing: () => void;
  /** Moves the keyboard to the checkbox of the row above or below. */
  onArrow: (step: -1 | 1) => void;
};

const QUIET = "text-caption-md-regular text-tertiary";

/** The verb of a row, as a fixed phrase. */
export const useVerb = () => {
  const { t } = useTranslation();
  return (kind: string, { fields, thing }: Pick<TAction, "fields" | "thing">) =>
    t(`pz-assistant:verb.${kind === "personal.change" && fields.done ? "personal_done" : kind.replace(".", "_")}`, {
      ref: thing?.ref ?? "",
    });
};

/** One proposed action: what it does, to what, and with which values. Edit opens it in place. */
export const PlanRow = observer(function PlanRow(props: Props) {
  const { row, stage, isEditing, source, isIndented, hasUncheckedDependents, isMoving } = props;
  const { onToggle, onChange, onEdit, onDoneEditing, onArrow } = props;
  const { t } = useTranslation();
  const { getStateById } = useProjectState();
  const verb = useVerb();
  const { action, result } = row;
  const kind = kindOf(row);
  const verbFields = kind === "personal.change" ? { ...action.fields, ...row.changes } : action.fields;
  const phrase = verb(kind, { fields: verbFields, thing: action.thing });
  const title = String(
    action.thing?.kind === "request" ? action.thing.title : (valueOf(row, "title") ?? action.thing?.title ?? "")
  );
  const approval = kind === "request.approve";
  const embedded =
    approval ||
    kind === "request.draft" ||
    kind === "request.send" ||
    kind === "item.comment" ||
    kind === "personal.move";
  const editingChange = kind.endsWith(".change");

  const isRunning = stage === "running" && row.checked && canCheck(row);
  const isLocked =
    stage === "running" || stage === "lost" || isDone(row) || (!action.can_run && action.why_not === "no_right");
  const needs = missing(row);
  const written = textOf(row);
  const from = action.from ? t(`pz-assistant:window.from.${action.from.kind}`, { n: action.from.n }) : "";
  const state = kind === "item.create" && getStateById(valueOf(row, "state_id") as string | undefined);
  const refusal = action.why_not === "no_right" ? t("pz-assistant:change.no_right") : action.why_not;
  const label = [
    t("pz-assistant:window.row", { n: action.n, verb: phrase, title: title || "…" }),
    state && t("pz-assistant:window.row_status", { status: state.name }),
    from,
    !action.can_run && action.why_not !== "answers_missing" && refusal,
  ]
    .filter(Boolean)
    .join(". ");

  // Edit puts the keyboard in the title.
  const field = useRef<HTMLInputElement>(null);
  useEffect(() => {
    if (isEditing)
      (
        field.current ??
        document.querySelector<HTMLElement>(
          `[data-plan-action="${action.n}"] button:not(:disabled):not([data-plan-row]):not([data-edit-plan-row])`
        )
      )?.focus();
  }, [isEditing, action.n]);

  const box = () => {
    if (isRunning) return <CircularProgress indeterminate value={0} size="sm" variant="brand" aria-label={label} />;
    if (isDone(row)) return <TickCircleOutline className="size-4 text-success-primary" aria-hidden="true" />;
    if (result?.state === "unconfirmed" && !canCheck(row))
      return <WarningTriangleOutline className="size-4 text-warning-primary" aria-hidden="true" />;
    if (result && result.state !== "done" && stage === "done" && !canCheck(row))
      return <CloseCircleOutline className="size-4 text-danger-primary" aria-hidden="true" />;
    return (
      <Checkbox
        aria-label={label}
        data-plan-row={action.n}
        checked={row.checked && canCheck(row)}
        disabled={isLocked || !canCheck(row)}
        onCheckedChange={(checked) => onToggle(checked)}
        onKeyDown={(event) => {
          if (event.key === "ArrowUp" || event.key === "ArrowDown") {
            event.preventDefault();
            onArrow(event.key === "ArrowUp" ? -1 : 1);
          } else if (event.key === "Enter" && !isLocked && !embedded) {
            event.preventDefault();
            onEdit();
          }
        }}
      />
    );
  };

  return (
    <li
      data-plan-action={action.n}
      data-action-kind={kind}
      tabIndex={-1}
      className={cn(
        "flex gap-2.5 py-3 max-md:[--control-height-md:2.75rem]",
        isIndented && "ps-7",
        stage === "done" && !result && "opacity-60"
      )}
      onKeyDown={(event) => {
        // Escape closes the row first, and the window only with a second press.
        if (event.key === "Escape" && isEditing) {
          event.stopPropagation();
          onDoneEditing();
        }
      }}
    >
      <div className="flex size-5 shrink-0 items-center justify-center pt-0.5 max-md:size-11 max-md:[&_[role=checkbox]]:relative max-md:[&_[role=checkbox]]:after:absolute max-md:[&_[role=checkbox]]:after:-inset-3.5 max-md:[&_[role=checkbox]]:after:content-['']">
        {box()}
      </div>
      <span className={`${QUIET} min-w-4 pt-0.5 text-center tabular-nums max-md:pt-3.5`}>{action.n}</span>
      <div className="flex min-w-0 flex-1 flex-col gap-1.5">
        <div className="flex flex-wrap items-center justify-between gap-x-2 max-md:min-h-11">
          <span className="text-body-xs-medium text-secondary">{phrase}</span>
          <div className="flex shrink-0 items-center gap-3">
            {action.from && (
              <Tooltip label={source || null}>
                <span className={QUIET} tabIndex={source ? 0 : undefined}>
                  {from}
                </span>
              </Tooltip>
            )}
            {!isLocked &&
              !embedded &&
              (isEditing ? (
                <TextButton
                  size="md"
                  variant="primary"
                  label={t("pz-assistant:window.done_editing")}
                  onClick={onDoneEditing}
                />
              ) : (
                <TextButton
                  data-edit-plan-row
                  size="md"
                  variant="primary"
                  label={t("pz-assistant:window.edit")}
                  onClick={onEdit}
                />
              ))}
          </div>
        </div>

        {editingChange && <Before row={row} />}
        {kind === "request.draft" ? (
          <RequestDraft row={row} locked={isLocked} onChange={onChange} />
        ) : kind === "request.send" ? (
          <SendRequest row={row} draft={props.draft} />
        ) : kind === "item.comment" ? (
          <CommentField row={row} locked={isLocked} onChange={onChange} />
        ) : kind === "personal.move" ? (
          <MoveTask row={row} locked={isLocked || isMoving || result?.code === "move_changed"} onChange={onChange} />
        ) : approval ? (
          <div className="flex flex-col gap-1.5">
            <p dir="auto" className="text-body-sm-medium wrap-anywhere text-primary">
              {title}
            </p>
            <p dir="auto" className={QUIET}>
              {action.thing?.step}
            </p>
            <label className="flex flex-col gap-1 text-body-xs-medium text-secondary">
              {t("pz-assistant:approvals.comment")}
              <Input
                size="md"
                data-approval-comment
                dir="auto"
                disabled={isLocked}
                maxLength={10000}
                value={String(valueOf(row, "comment") ?? "")}
                onChange={(event) => onChange("comment", event.target.value)}
              />
            </label>
          </div>
        ) : isEditing && (!editingChange || proposed(row, "title")) ? (
          <Input
            size="md"
            dir="auto"
            aria-label={t("pz-assistant:window.title_field")}
            data-plan-needed={needs.includes("title") || undefined}
            value={title}
            maxLength={255}
            ref={field}
            onChange={(event) => onChange("title", event.target.value)}
          />
        ) : (
          <p dir="auto" className={cn("text-body-sm-regular wrap-anywhere text-primary", !title && "text-tertiary")}>
            {title || t("pz-assistant:window.no_title")}
          </p>
        )}

        {written && <RowText text={written.text} locked={isLocked} onLeaveOut={() => onChange(written.name, null)} />}
        {kind.startsWith("item.") && <ParentItem row={row} />}
        {!embedded && <Chips row={row} isEditing={isEditing} isMoving={isMoving} onChange={onChange} />}

        {!embedded && !isDone(row) && (
          <RowNotes row={row} needs={needs} hasUncheckedDependents={hasUncheckedDependents} />
        )}

        {!action.can_run && refusal && action.why_not !== "answers_missing" && (
          <p className="text-caption-md-regular text-secondary">{refusal}</p>
        )}
        {result && <RowResult row={row} stage={stage} onToggle={onToggle} />}
        {stage === "done" && !result && kind !== "request.send" && (
          <p className={QUIET}>{t("pz-assistant:window.not_checked")}</p>
        )}
      </div>
    </li>
  );
});

/** The values of the row as Plane's own property chips. They are dropdowns while the row is open. */
const Chips = observer(function Chips({
  row,
  isEditing,
  isMoving,
  onChange,
}: {
  row: TRow;
  isEditing: boolean;
  isMoving: boolean;
  onChange: (name: string, value: unknown) => void;
}) {
  const { t } = useTranslation();
  const { data: profile } = useUserProfile();
  const { getStateById } = useProjectState();
  const { getProjectById } = useProject();
  const kind = kindOf(row);
  const marked = new Set(isDone(row) ? [] : marksOf(row).map(({ field }) => field));
  const look = (field: string) => cn(marked.has(field) && "border border-warning-strong");
  const describe = (field: string) =>
    marked.has(field) ? { role: "group", "aria-describedby": markId(row, field) } : {};
  const disabled = !isEditing;
  const place = placeOf(row);
  const show = (field: string) => !kind.endsWith(".change") || proposed(row, field);
  const dateField = kind.startsWith("item.") ? "target_date" : "due_on";
  const date = valueOf(row, dateField) as string | null;
  const priority = (valueOf(row, "priority") as TIssuePriorities | null) ?? "none";

  const due = (
    <DateSelect
      value={getDate(date) ?? null}
      onChange={(day) => onChange(dateField, renderFormattedPayloadDate(day) ?? null)}
      placeholder={t("pz-assistant:window.no_due_date")}
      tooltipHeading={t("common.order_by.due_date")}
      icon={<DueDateOutline />}
      weekStartsOn={profile?.start_of_the_week}
      variant="pill-md"
      className={look(dateField)}
      clearable={isEditing}
      disabled={disabled}
    />
  );
  const prioritySelect = (
    <PrioritySelect
      value={priority}
      onChange={(value) => onChange("priority", value === "none" && !kind.endsWith(".change") ? null : value)}
      placeholder={t("pz-assistant:window.no_priority")}
      variant="pill-md"
      className={look("priority")}
      disabled={disabled}
    />
  );

  if (kind.startsWith("personal.")) {
    // A personal task has no status: it is done or not. One that was a work item keeps "done" from its status.
    const state = getStateById(valueOf(row, "state_id") as string | undefined);
    const isFinished = Boolean(valueOf(row, "done") ?? state?.group === "completed");
    return (
      <div className="flex flex-wrap items-center gap-1.5">
        {isEditing && kind === "personal.create" && (
          <PlaceSelect
            value={place}
            onChange={(value) => onChange("project_id", value)}
            variant="pill-md"
            disabled={isMoving}
          />
        )}
        {show("done") &&
          (isEditing ? (
            <Checkbox
              label={t("pz-assistant:window.finished")}
              checked={isFinished}
              onCheckedChange={(checked) => onChange("done", kind === "personal.change" ? checked : checked || null)}
            />
          ) : isFinished ? (
            <span className="flex items-center gap-1.5 rounded-md border border-subtle px-1.5 py-0.5 text-caption-md-regular text-secondary">
              <StateGroupIcon stateGroup="completed" className="size-3" />
              {t("pz-assistant:window.finished")}
            </span>
          ) : kind === "personal.change" ? (
            <span>{t("pz-assistant:change.open")}</span>
          ) : null)}
        {show("priority") && <div {...describe("priority")}>{prioritySelect}</div>}
        {show(dateField) && <div {...describe(dateField)}>{due}</div>}
      </div>
    );
  }

  const assignees = (valueOf(row, "assignee_ids") as string[] | null) ?? [];
  const labels = (valueOf(row, "label_ids") as string[] | null) ?? [];
  const cycleId = valueOf(row, "cycle_id") as string | null;
  const moduleIds = (valueOf(row, "module_ids") as string[] | null) ?? [];
  const project = place ? getProjectById(place) : undefined;
  return (
    <div className="flex flex-wrap items-center gap-1.5">
      {isEditing && kind === "item.create" && (
        <PlaceSelect
          value={place}
          onChange={(value) => onChange("project_id", value)}
          variant="pill-md"
          disabled={isMoving}
        />
      )}
      {show("state_id") && (
        <div {...describe("state_id")}>
          <StateSelect
            projectId={place ?? undefined}
            value={(valueOf(row, "state_id") as string | null) ?? null}
            onChange={(value) => onChange("state_id", value)}
            placeholder={t("pz-assistant:window.no_status")}
            variant="pill-md"
            className={look("state_id")}
            disabled={disabled || !place}
          />
        </div>
      )}
      {show("priority") && <div {...describe("priority")}>{prioritySelect}</div>}
      {show("assignee_ids") && (
        <div {...describe("assignee_ids")}>
          <MemberSelect
            projectId={place ?? undefined}
            multiple
            value={assignees}
            onChange={(ids) => onChange("assignee_ids", ids)}
            placeholder={t("pz-assistant:window.no_assignee")}
            variant={assignees.length && !isEditing ? "avatar-group-md" : "pill-md"}
            className={look("assignee_ids")}
            tooltip={{ heading: t("common.assignees") }}
            disabled={disabled || !place}
          />
        </div>
      )}
      {show(dateField) && <div {...describe(dateField)}>{due}</div>}
      {proposed(row, "start_date") && (
        <DateSelect
          value={getDate(valueOf(row, "start_date") as string | null) ?? null}
          onChange={(day) => onChange("start_date", renderFormattedPayloadDate(day) ?? null)}
          placeholder={t("pz-assistant:change.start")}
          tooltipHeading={t("pz-assistant:change.start")}
          weekStartsOn={profile?.start_of_the_week}
          variant="pill-md"
          clearable={isEditing}
          disabled={disabled}
        />
      )}
      {show("label_ids") && (isEditing || labels.length > 0 || marked.has("label_ids") || kind === "item.change") && (
        <div {...describe("label_ids")}>
          <PlanLabels
            projectId={place}
            value={labels}
            onChange={(ids) => onChange("label_ids", ids)}
            className={look("label_ids")}
            disabled={disabled || !place}
          />
        </div>
      )}
      {show("cycle_id") &&
        (kind === "item.change" || cycleId || marked.has("cycle_id") || (isEditing && project?.cycle_view)) && (
          <div {...describe("cycle_id")}>
            <CycleSelect
              projectId={place ?? undefined}
              value={cycleId}
              clearable={kind !== "item.change"}
              onChange={(id) => onChange("cycle_id", id)}
              placeholder={t("pz-assistant:window.no_cycle")}
              variant="pill-md"
              className={look("cycle_id")}
              disabled={disabled || !project?.cycle_view}
            />
          </div>
        )}
      {show("module_ids") &&
        (kind === "item.change" ||
          moduleIds.length > 0 ||
          marked.has("module_ids") ||
          (isEditing && project?.module_view)) && (
          <div {...describe("module_ids")}>
            <ModuleSelect
              projectId={place ?? undefined}
              multiple
              value={moduleIds}
              onChange={(ids) => onChange("module_ids", ids)}
              placeholder={t("pz-assistant:window.no_modules")}
              variant="pill-md"
              className={look("module_ids")}
              disabled={disabled || !project?.module_view}
            />
          </div>
        )}
    </div>
  );
});

/** Why a value is empty or doubtful, why the row cannot run, and what is still needed. */
function RowNotes({
  row,
  needs,
  hasUncheckedDependents,
}: {
  row: TRow;
  needs: string[];
  hasUncheckedDependents: boolean;
}) {
  const { t } = useTranslation();
  const fields = new Map<string, string[]>();
  for (const { field, code, word } of marksOf(row)) {
    fields.set(field, [...(fields.get(field) ?? []), t(markKey(code, field), { word })]);
  }
  return (
    <>
      {[...fields].map(([field, lines]) => (
        <p
          key={field}
          id={markId(row, field)}
          className="flex items-start gap-1.5 text-caption-md-regular text-secondary"
        >
          <WarningTriangleOutline className="mt-px size-3.5 shrink-0 text-warning-primary" aria-hidden="true" />
          <span dir="auto">{[...new Set(lines)].join(" ")}</span>
        </p>
      ))}
      {needs.map((field) => (
        <p key={field} className="text-caption-md-regular text-secondary">
          {t(`pz-assistant:window.needs.${field === "project_id" ? "project" : field === "title" ? "title" : "other"}`)}
        </p>
      ))}
      {hasUncheckedDependents && <p className={QUIET}>{t("pz-assistant:window.unchecked_under")}</p>}
    </>
  );
}

const markId = (row: TRow, field: string) => `assistant-mark-${row.action.n}-${field}`;

/** The catalogue key of a mark: some say it differently for people and labels. */
const markKey = (code: string, field: string) => {
  const of = field === "assignee_ids" ? "person" : field === "label_ids" ? "label" : "other";
  if (code === "nobody_found" || code === "several_found" || code === "guess" || code === "cleared")
    return `pz-assistant:window.mark.${code}.${of}`;
  return `pz-assistant:window.mark.${code}`;
};

/** What the last Confirm did with the row. */
function RowResult({ row, stage, onToggle }: { row: TRow; stage: TStage; onToggle: (checked: boolean) => void }) {
  const { t } = useTranslation();
  const { result } = row;
  if (!result) return null;
  if (result.state === "done") {
    return (
      <p className="flex flex-wrap items-center gap-x-3 gap-y-0.5 text-caption-md-regular text-secondary">
        <span>{result.message}</span>
        {result.thing && (
          <Link
            href={result.thing.link}
            className="text-caption-md-medium text-link-primary hover:text-link-primary-hover"
          >
            {result.thing.ref ? <bdi dir="ltr">{result.thing.ref}</bdi> : t("pz-assistant:window.open_personal")}
          </Link>
        )}
      </p>
    );
  }
  return (
    <div className="flex flex-col gap-1">
      <p
        className={cn(
          "flex items-start gap-1.5 text-caption-md-regular",
          result.state === "unconfirmed" ? "text-secondary" : "text-danger-primary"
        )}
      >
        {result.state === "unconfirmed" ? (
          <WarningTriangleOutline className="mt-px size-3.5 shrink-0 text-warning-primary" aria-hidden="true" />
        ) : (
          <CloseCircleOutline className="mt-px size-3.5 shrink-0" aria-hidden="true" />
        )}
        <span>{result.message}</span>
      </p>
      {result.state === "changed" && stage === "done" && canCheck(row) && (
        <Checkbox
          label={t("pz-assistant:window.anyway")}
          checked={row.checked && row.anyway}
          onCheckedChange={(checked) => onToggle(checked)}
        />
      )}
    </div>
  );
}
