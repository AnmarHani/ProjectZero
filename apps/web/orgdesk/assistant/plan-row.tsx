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
import { LabelSelect } from "@/components/dropdowns/label/label-select";
import { MemberSelect } from "@/components/dropdowns/member/member-select";
import { PrioritySelect } from "@/components/dropdowns/priority/priority-select";
import { StateSelect } from "@/components/dropdowns/state/state-select";
import { useProjectState } from "@/hooks/store/use-project-state";
import { useUserProfile } from "@/hooks/store/user";
import type { TAction } from "./ask";
import { canCheck, isDone, kindOf, marksOf, missing, placeOf, valueOf } from "./confirm";
import type { TRow } from "./confirm";
import { PlaceSelect } from "./place-select";

export type TStage = "reviewing" | "running" | "done" | "lost" | "stopped";

type Props = {
  row: TRow;
  stage: TStage;
  isEditing: boolean;
  /** The text of the sticky, task or note the action came from. */
  source: string | undefined;
  /** It waits for another row, so it is drawn under it. */
  isIndented: boolean;
  /** Unchecking it unchecked rows under it. */
  hasUncheckedDependents: boolean;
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
    t(`od-assistant:verb.${kind === "personal.change" && fields.done ? "personal_done" : kind.replace(".", "_")}`, {
      ref: thing?.ref ?? "",
    });
};

/** One proposed action: what it does, to what, and with which values. Edit opens it in place. */
export const PlanRow = observer(function PlanRow(props: Props) {
  const { row, stage, isEditing, source, isIndented, hasUncheckedDependents } = props;
  const { onToggle, onChange, onEdit, onDoneEditing, onArrow } = props;
  const { t } = useTranslation();
  const verb = useVerb();
  const { action, result } = row;
  const kind = kindOf(row);
  const title = String(valueOf(row, "title") ?? "");
  const isRunning = stage === "running" && row.checked && canCheck(row);
  const isLocked = stage === "running" || stage === "lost" || isDone(row);
  const needs = missing(row);
  const label = t("od-assistant:window.row", { n: action.n, verb: verb(kind, action), title: title || "…" });

  // Edit puts the keyboard in the title.
  const field = useRef<HTMLInputElement>(null);
  useEffect(() => {
    if (isEditing) field.current?.focus();
  }, [isEditing]);

  const box = () => {
    if (isRunning) return <CircularProgress indeterminate value={0} size="sm" variant="brand" aria-label={label} />;
    if (isDone(row)) return <TickCircleOutline className="size-4 text-success-primary" aria-hidden="true" />;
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
          } else if (event.key === "Enter" && !isLocked) {
            event.preventDefault();
            onEdit();
          }
        }}
      />
    );
  };

  return (
    <li
      className={cn("flex gap-2.5 py-3", isIndented && "ps-7", stage === "done" && !result && "opacity-60")}
      onKeyDown={(event) => {
        // Escape closes the row first, and the window only with a second press.
        if (event.key === "Escape" && isEditing) {
          event.stopPropagation();
          onDoneEditing();
        }
      }}
    >
      <div className="flex size-5 shrink-0 items-center justify-center pt-0.5">{box()}</div>
      <span className={`${QUIET} min-w-4 pt-0.5 text-center tabular-nums`}>{action.n}</span>
      <div className="flex min-w-0 flex-1 flex-col gap-1.5">
        <div className="flex items-center justify-between gap-2">
          <span className="text-body-xs-medium text-secondary">{verb(kind, action)}</span>
          <div className="flex shrink-0 items-center gap-3">
            {action.from && (
              <Tooltip label={source || null}>
                <span className={QUIET} tabIndex={source ? 0 : undefined}>
                  {t(`od-assistant:window.from.${action.from.kind}`, { n: action.from.n })}
                </span>
              </Tooltip>
            )}
            {!isLocked &&
              (isEditing ? (
                <TextButton
                  size="md"
                  variant="primary"
                  label={t("od-assistant:window.done_editing")}
                  onClick={onDoneEditing}
                />
              ) : (
                <TextButton size="md" variant="primary" label={t("od-assistant:window.edit")} onClick={onEdit} />
              ))}
          </div>
        </div>

        {isEditing ? (
          <Input
            size="md"
            dir="auto"
            aria-label={t("od-assistant:window.title_field")}
            value={title}
            maxLength={255}
            ref={field}
            onChange={(event) => onChange("title", event.target.value)}
          />
        ) : (
          <p dir="auto" className={cn("text-body-sm-regular wrap-anywhere text-primary", !title && "text-tertiary")}>
            {title || t("od-assistant:window.no_title")}
          </p>
        )}

        <Chips row={row} isEditing={isEditing} onChange={onChange} />

        {!isDone(row) && <RowNotes row={row} needs={needs} hasUncheckedDependents={hasUncheckedDependents} />}

        {result && <RowResult row={row} stage={stage} onToggle={onToggle} />}
        {stage === "done" && !result && <p className={QUIET}>{t("od-assistant:window.not_checked")}</p>}
      </div>
    </li>
  );
});

/** The values of the row as Plane's own property chips. They are dropdowns while the row is open. */
const Chips = observer(function Chips({
  row,
  isEditing,
  onChange,
}: {
  row: TRow;
  isEditing: boolean;
  onChange: (name: string, value: unknown) => void;
}) {
  const { t } = useTranslation();
  const { data: profile } = useUserProfile();
  const { getStateById } = useProjectState();
  const kind = kindOf(row);
  const marked = new Set(marksOf(row).map(({ field }) => field));
  const look = (field: string) => cn(marked.has(field) && "border border-warning-strong");
  const disabled = !isEditing;
  const place = placeOf(row);
  const dateField = kind === "item.create" ? "target_date" : "due_on";
  const date = valueOf(row, dateField) as string | null;
  const priority = (valueOf(row, "priority") as TIssuePriorities | null) ?? "none";

  const due = (
    <DateSelect
      value={getDate(date) ?? null}
      onChange={(day) => onChange(dateField, renderFormattedPayloadDate(day) ?? null)}
      placeholder={t("od-assistant:window.no_due_date")}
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
      onChange={(value) => onChange("priority", value === "none" ? null : value)}
      placeholder={t("od-assistant:window.no_priority")}
      variant="pill-md"
      className={look("priority")}
      disabled={disabled}
    />
  );

  if (kind !== "item.create") {
    // A personal task has no status: it is done or not. One that was a work item keeps "done" from its status.
    const state = getStateById(valueOf(row, "state_id") as string | undefined);
    const isFinished = Boolean(valueOf(row, "done") ?? state?.group === "completed");
    return (
      <div className="flex flex-wrap items-center gap-1.5">
        {isEditing && (
          <PlaceSelect value={place} onChange={(value) => onChange("project_id", value)} variant="pill-md" />
        )}
        {isEditing ? (
          <Checkbox
            label={t("od-assistant:window.finished")}
            checked={isFinished}
            onCheckedChange={(checked) => onChange("done", checked || null)}
          />
        ) : (
          isFinished && (
            <span className="flex items-center gap-1.5 rounded-md border border-subtle px-1.5 py-0.5 text-caption-md-regular text-secondary">
              <StateGroupIcon stateGroup="completed" className="size-3" />
              {t("od-assistant:window.finished")}
            </span>
          )
        )}
        {prioritySelect}
        {due}
      </div>
    );
  }

  const assignees = (valueOf(row, "assignee_ids") as string[] | null) ?? [];
  const labels = (valueOf(row, "label_ids") as string[] | null) ?? [];
  return (
    <div className="flex flex-wrap items-center gap-1.5">
      {isEditing && <PlaceSelect value={place} onChange={(value) => onChange("project_id", value)} variant="pill-md" />}
      <StateSelect
        projectId={place ?? undefined}
        value={(valueOf(row, "state_id") as string | null) ?? null}
        onChange={(value) => onChange("state_id", value)}
        placeholder={t("od-assistant:window.no_status")}
        variant="pill-md"
        className={look("state_id")}
        disabled={disabled || !place}
      />
      {prioritySelect}
      <MemberSelect
        projectId={place ?? undefined}
        multiple
        value={assignees}
        onChange={(ids) => onChange("assignee_ids", ids)}
        placeholder={t("od-assistant:window.no_assignee")}
        variant={assignees.length && !isEditing ? "avatar-group-md" : "pill-md"}
        className={look("assignee_ids")}
        tooltip={{ heading: t("common.assignees") }}
        disabled={disabled || !place}
      />
      {due}
      {(isEditing || labels.length > 0 || marked.has("label_ids")) && (
        <LabelSelect
          projectId={place}
          value={labels}
          onChange={(ids) => onChange("label_ids", ids)}
          placeholder={t("od-assistant:window.no_labels")}
          variant="pill-md"
          className={look("label_ids")}
          disabled={disabled || !place}
        />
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
  const lines = [
    ...marksOf(row).map(({ field, code, word }) => t(markKey(code, field), { word })),
    ...needs.map((field) =>
      t(`od-assistant:window.needs.${field === "project_id" ? "project" : field === "title" ? "title" : "other"}`)
    ),
  ];
  return (
    <>
      {lines.map((line) => (
        <p key={line} className="flex items-start gap-1.5 text-caption-md-regular text-secondary">
          <WarningTriangleOutline className="mt-px size-3.5 shrink-0 text-warning-primary" aria-hidden="true" />
          <span dir="auto">{line}</span>
        </p>
      ))}
      {!row.action.can_run && row.action.why_not && (
        <p className="text-caption-md-regular text-secondary">{row.action.why_not}</p>
      )}
      {hasUncheckedDependents && <p className={QUIET}>{t("od-assistant:window.unchecked_under")}</p>}
    </>
  );
}

/** The catalogue key of a mark: some say it differently for people and labels. */
const markKey = (code: string, field: string) => {
  const of = field === "assignee_ids" ? "person" : field === "label_ids" ? "label" : "other";
  if (code === "nobody_found" || code === "several_found" || code === "guess" || code === "cleared")
    return `od-assistant:window.mark.${code}.${of}`;
  return `od-assistant:window.mark.${code}`;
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
            {result.thing.ref ? <bdi dir="ltr">{result.thing.ref}</bdi> : t("od-assistant:window.open_personal")}
          </Link>
        )}
      </p>
    );
  }
  return (
    <div className="flex flex-col gap-1">
      <p className="flex items-start gap-1.5 text-caption-md-regular text-danger-primary">
        <CloseCircleOutline className="mt-px size-3.5 shrink-0" aria-hidden="true" />
        <span>{result.message}</span>
      </p>
      {result.state === "changed" && stage === "done" && (
        <Checkbox
          label={t("od-assistant:window.anyway")}
          checked={row.checked && row.anyway}
          onCheckedChange={(checked) => onToggle(checked)}
        />
      )}
    </div>
  );
}
