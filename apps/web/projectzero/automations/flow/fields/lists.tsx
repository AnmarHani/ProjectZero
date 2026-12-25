// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

// Settings with rows: changes, comparisons, conditions, named values, questions and cases.

import { useEffect, useMemo } from "react";
import type { MouseEvent, ReactNode } from "react";
import { observer } from "mobx-react";
import { useParams } from "react-router";
import { Button } from "@makeplane/propel/components/button";
import { Checkbox } from "@makeplane/propel/components/checkbox";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { AddOutline, CloseOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { useCycle } from "@/hooks/store/use-cycle";
import { useLabel } from "@/hooks/store/use-label";
import { useModule } from "@/hooks/store/use-module";
import { useProject } from "@/hooks/store/use-project";
import { FieldInput } from "@/projectzero/components/forms/field-input";
import { ProjectZeroConditionBuilder } from "@/projectzero/components/condition-builder/root";
import type { TConditionTree } from "@/projectzero/components/condition-builder/types";
import { useItemProperties } from "@/projectzero/components/condition-builder/use-item-properties";
import { useFields } from "@/projectzero/fields/use-fields";
import { asSent } from "@/projectzero/fields/types";
import type { TFieldType, TFieldValue } from "@/projectzero/fields/types";
import type { Step } from "../../model";
import { useFlowStore } from "../store";
import { hasValue } from "../values";
import { ValueChip } from "./chip";
import { useChoicesHere, useFieldOptions, useProjectOf } from "./choose";
import { FieldControl } from "./control";
import { Frame, input, type ControlProps } from "./frame";
import { OneOf, swap, without } from "./pick";
import { InsertSlot, SUITS } from "./templated";
import { TextWithValues } from "./text";
import { DateInput } from "./time";

/** What stands where somebody has not chosen anything. The server needs it to say what is missing. */
const rowsOf = <T,>(value: unknown): T[] => (Array.isArray(value) ? (value as T[]) : []);

/** Whether what is wrong is in this row, and in which part of it. */
const partOf = (problem: ControlProps["problem"], i: number, key?: string) =>
  problem?.path[0] === String(i) && (key === undefined || problem.path[1] === key) ? problem.message : undefined;

type RowProps = { children: ReactNode; remove?: () => void; label: string; problem?: string };

/** One row on a quiet ground, with a button at its end that takes it away. */
function ListRow({ children, remove, label, problem }: RowProps) {
  return (
    <li className="flex flex-col gap-1.5 rounded-md bg-layer-1 p-2">
      <div className="flex items-start gap-1 has-[>div>input]:items-center">
        <div className="flex min-w-0 flex-1 flex-col gap-2">{children}</div>
        {remove && (
          <IconButton
            variant="ghost"
            size="sm"
            aria-label={label}
            icon={<Icon icon={CloseOutline} />}
            onClick={remove}
          />
        )}
      </div>
      {problem && (
        <p role="alert" className="text-caption-md-regular text-danger-primary">
          {problem}
        </p>
      )}
    </li>
  );
}

/** Adds a row to the list before it, and goes there to fill it. */
function AddRow({ label, onClick, disabled }: { label: string; onClick: () => void; disabled?: boolean }) {
  const add = ({ currentTarget }: MouseEvent<HTMLElement>) => {
    const list = currentTarget.previousElementSibling;
    onClick();
    requestAnimationFrame(() =>
      list?.lastElementChild?.querySelector<HTMLElement>("input, textarea, [contenteditable=true], button")?.focus()
    );
  };
  return (
    <Button
      variant="ghost"
      size="sm"
      stretch="auto"
      label={label}
      icon={<Icon icon={AddOutline} />}
      disabled={disabled}
      onClick={add}
    />
  );
}

/** The frame of a list. What is wrong with one of its rows stands in the row. */
function ListFrame({ id, label, field, problem, children }: ControlProps & { children: ReactNode }) {
  const isInRow = problem && /^\d+$/.test(problem.path[0] ?? "");
  return (
    <Frame
      id={id}
      label={label}
      help={field.help}
      required={field.required}
      problem={isInRow ? undefined : problem?.message}
    >
      {children}
    </Frame>
  );
}

type Change = { key: string; value: unknown };

export const ChangesField = observer(function ChangesField(props: ControlProps) {
  const { step, field, value, onChange, disabled } = props;
  const { t } = useTranslation();
  const rows = rowsOf<Change>(value);
  const options = useFieldOptions(field, true);
  const free = (own?: string) => options.filter(({ id }) => id === own || !rows.some(({ key }) => key === id));
  const set = (next: Change[]) => onChange(next.length ? next : undefined);
  // The first row stands there from the start, so that nobody has to look for a button.
  const shown = rows.length || !field.required ? rows : [{ key: "", value: undefined }];
  return (
    <ListFrame {...props}>
      <ul className="flex flex-col gap-2 empty:hidden">
        {shown.map((row, i) => (
          <ListRow
            key={row.key || "new"}
            label={t("pz-flow:changes.remove")}
            problem={partOf(props.problem, i)}
            remove={disabled || !rows.length ? undefined : () => set(without(rows, i))}
          >
            <OneOf
              label={t("pz-flow:changes.field")}
              value={row.key}
              options={free(row.key)}
              placeholder={t("pz-flow:changes.choose")}
              isInvalid={!!partOf(props.problem, i, "key")}
              disabled={disabled}
              onChange={(key) => set(rows.length ? swap(rows, i, { key, value: "" }) : [{ key, value: "" }])}
            />
            {row.key && (
              <ChangeValue
                step={step}
                change={row}
                disabled={disabled}
                isInvalid={!!partOf(props.problem, i, "value")}
                onChange={(next) => set(swap(rows, i, { ...row, value: next ?? "" }))}
              />
            )}
          </ListRow>
        ))}
      </ul>
      {!disabled && shown.every(({ key }) => key) && free().length > 0 && (
        <AddRow label={t("pz-flow:changes.add")} onClick={() => set([...rows, { key: "", value: "" }])} />
      )}
    </ListFrame>
  );
});

const PRIORITIES = ["urgent", "high", "medium", "low", "none"];
const WRITTEN = new Set(["text", "long_text", "link", "email", "phone", "number", "money"]);
/** The built-in fields that take what a custom field of this type takes. */
const TYPES: Record<string, TFieldType> = { title: "text", text: "long_text", start_date: "date", target_date: "date" };
const SUITS_OF: Record<string, string> = {
  person: "people",
  people: "people",
  labels: "labels",
  date: "date",
  rating: "number",
  progress: "number",
};

type ChangeValueProps = {
  step: Step;
  change: Change;
  onChange: (value: unknown) => void;
  isInvalid: boolean;
  disabled: boolean;
};

/** The new value of a field, with the input that this field has everywhere else. */
const ChangeValue = observer(function ChangeValue({ step, change, onChange, isInvalid, disabled }: ChangeValueProps) {
  const { t } = useTranslation();
  const { flow } = useFlowStore();
  const { byKey } = useFields(flow.place);
  const project = useProjectOf(step);
  const { key, value } = change;
  const custom = byKey[key];
  const shared = { label: t("pz-flow:changes.value"), onChange, isInvalid, disabled };
  return (
    <ValueInput {...shared} step={step} id={`${step.id}-${key}`} type={TYPES[key] ?? custom?.type} value={value}>
      {key === "priority" ? (
        <OneOf
          {...shared}
          value={value as string}
          options={PRIORITIES.map((id) => ({ id, name: t(`pz-filters:priority.${id}`) }))}
        />
      ) : (
        custom && (
          <FieldInput
            field={custom}
            value={(value === "" ? null : value) as TFieldValue}
            onChange={(next) => onChange(custom.type === "department" ? asSent(next) : next)}
            disabled={disabled}
            projectId={project}
          />
        )
      )}
    </ValueInput>
  );
});

type ValueInputProps = {
  step: Step;
  id: string;
  label: string;
  type: TFieldType | undefined;
  value: unknown;
  onChange: (value: unknown) => void;
  isInvalid: boolean;
  disabled: boolean;
  /** The input for what is chosen and not written. Its own name is only for screen readers. */
  children: ReactNode;
};

/** The value of a field, typed or chosen, or as an earlier step gives it. */
export function ValueInput(props: ValueInputProps) {
  const { step, id, label, type, value, onChange, isInvalid, disabled, children } = props;
  if (type && WRITTEN.has(type))
    return (
      <TextWithValues
        step={step}
        id={id}
        label={label}
        value={value === null || value === undefined ? "" : String(value)}
        onChange={onChange}
        isLong={type === "long_text"}
        isInvalid={isInvalid}
        disabled={disabled}
      />
    );
  if (type === "date")
    return (
      <DateInput
        step={step}
        label={label}
        value={value === "" ? undefined : value}
        onChange={onChange}
        disabled={disabled}
      />
    );
  if (hasValue(value))
    return (
      <div className="flex min-h-8 items-center rounded-md border border-strong bg-surface-1 px-1.5 py-1">
        <ValueChip step={step} raw={value} disabled={disabled} onChange={onChange} />
      </div>
    );
  return (
    <InsertSlot step={step} suits={SUITS[SUITS_OF[type ?? ""] ?? ""]} onInsert={onChange}>
      {(button) => (
        <div className="flex items-center gap-1">
          <div className="min-w-0 flex-1 [&_[id$=-label]]:sr-only">{children}</div>
          {!disabled && button}
        </div>
      )}
    </InsertSlot>
  );
}

const OPS = ["is", "is_not", "contains", "contains_not", "starts", "more", "less", "in", "empty", "not_empty"];
type Comparison = { left: string; op: string; right?: unknown };

/** "All of these" or "any of these", between two rows. */
function AllOrAny({
  isAny,
  onChange,
  disabled,
}: {
  isAny: boolean;
  onChange: (isAny: boolean) => void;
  disabled: boolean;
}) {
  const { t } = useTranslation();
  return (
    <OneOf
      label={t("pz-flow:compare.how")}
      value={isAny ? "any" : "all"}
      options={["all", "any"].map((id) => ({ id, name: t(`pz-flow:compare.${id}`) }))}
      disabled={disabled}
      onChange={(id) => onChange(id === "any")}
    />
  );
}

export const CompareField = observer(function CompareField(props: ControlProps) {
  const { step, value, onChange, disabled, id } = props;
  const { t } = useTranslation();
  const tree = (value ?? {}) as { all?: Comparison[]; any?: Comparison[] };
  const isAny = !!tree.any;
  const rows = tree.any ?? tree.all ?? [];
  const shown: Comparison[] = rows.length ? rows : [{ left: "", op: "is", right: "" }];
  const set = (next: Comparison[], any = isAny) => onChange(next.length ? { [any ? "any" : "all"]: next } : undefined);
  // The path begins with "all" or "any".
  const problem = props.problem && { ...props.problem, path: props.problem.path.slice(1) };
  return (
    <ListFrame {...props} problem={problem}>
      {shown.length > 1 && <AllOrAny isAny={isAny} disabled={disabled} onChange={(any) => set(shown, any)} />}
      <ul className="flex flex-col gap-2">
        {shown.map((row, i) => {
          const isUnary = row.op === "empty" || row.op === "not_empty";
          const change = (part: Partial<Comparison>) => set(swap(shown, i, { ...row, ...part }));
          return (
            <ListRow
              // Rows have no name of their own, and none of them keeps anything but its text.
              key={`${i}/${shown.length}`} // oxlint-disable-line react/no-array-index-key
              label={t("pz-flow:compare.remove")}
              problem={partOf(problem, i)}
              remove={disabled || shown.length < 2 ? undefined : () => set(without(shown, i))}
            >
              <TextWithValues
                step={step}
                id={`${id}-${i}-left`}
                label={t("pz-flow:compare.left")}
                placeholder={t("pz-flow:compare.left")}
                value={row.left}
                isInvalid={!!partOf(problem, i, "left")}
                disabled={disabled}
                onChange={(left) => change({ left })}
              />
              <OneOf
                label={t("pz-flow:compare.op")}
                value={row.op}
                options={OPS.map((op) => ({ id: op, name: t(`pz-flow:op.${op}`) }))}
                disabled={disabled}
                onChange={(op) => change({ op })}
              />
              {!isUnary && (
                <TextWithValues
                  step={step}
                  id={`${id}-${i}-right`}
                  label={t("pz-flow:compare.right")}
                  placeholder={t(row.op === "in" ? "pz-flow:compare.list" : "pz-flow:compare.right")}
                  value={Array.isArray(row.right) ? row.right.join(", ") : String(row.right ?? "")}
                  isInvalid={!!partOf(problem, i, "right")}
                  disabled={disabled}
                  onChange={(right) => change({ right })}
                />
              )}
            </ListRow>
          );
        })}
      </ul>
      {!disabled && (
        <AddRow
          label={t("pz-flow:compare.add")}
          disabled={!rows.length}
          onClick={() => set([...shown, { left: "", op: "is", right: "" }])}
        />
      )}
    </ListFrame>
  );
});

const OF_REQUESTS = new Set(["priority", "start_date", "target_date", "created_at", "updated_at"]);
const NO_CONDITIONS: TConditionTree = { and: [] };

/** The conditions of the filters, on the fields of a task or a request. */
export const ConditionsField = observer(function ConditionsField(props: ControlProps) {
  const { step, field, value, onChange, id, label, problem, disabled } = props;
  const { t } = useTranslation();
  const { workspaceSlug = "" } = useParams();
  const { flow } = useFlowStore();
  const { people, statuses, fields } = useChoicesHere();
  const { fetchProjectLabels } = useLabel();
  const { fetchAllCycles } = useCycle();
  const { fetchModules } = useModule();
  const { getProjectById } = useProject();
  const project = useProjectOf(step);
  const isRequest = step.params.about === "request";
  const department = "department" in flow.place ? flow.place.department : undefined;
  const all = useItemProperties(isRequest ? { department } : project ? { project } : { department });
  const { cycle_view: hasCycles, module_view: hasModules } = getProjectById(project) ?? {};
  useEffect(() => {
    if (!project || isRequest) return;
    void fetchProjectLabels(workspaceSlug, project).catch(() => undefined);
    if (hasCycles) void fetchAllCycles(workspaceSlug, project).catch(() => undefined);
    if (hasModules) void fetchModules(workspaceSlug, project).catch(() => undefined);
  }, [workspaceSlug, project, isRequest, hasCycles, hasModules, fetchProjectLabels, fetchAllCycles, fetchModules]);
  const properties = useMemo(() => {
    const persons = people.map(({ id: person, name }) => ({ id: person, label: name }));
    const states = statuses(project).map(({ id: status, name }) => ({ id: status, label: name }));
    return all
      .filter(
        ({ key }) =>
          !isRequest || OF_REQUESTS.has(key) || fields.some((one) => one.key === key && one.type !== "relation")
      )
      .map((property) => {
        const options =
          property.kind === "person" ? persons : property.key === "state_id" && states.length ? states : null;
        return options ? Object.assign({}, property, { options }) : property;
      });
  }, [all, people, statuses, fields, project, isRequest]);
  return (
    <Frame id={id} label={label} help={field.help} required={field.required} problem={problem?.message}>
      <div className="rounded-md bg-layer-1 p-2">
        <ProjectZeroConditionBuilder
          key={`${step.id}${isRequest}${project}`}
          value={(value as TConditionTree | null) ?? NO_CONDITIONS}
          onChange={(next) => onChange("and" in next && !(next.and as unknown[]).length ? undefined : next)}
          emptyMessage={t(field.required ? "pz-flow:conditions.first" : "pz-flow:conditions.none")}
          properties={properties}
          disabled={disabled}
          projectId={project}
          maxDepth={2}
        />
      </div>
    </Frame>
  );
});

/** Rows whose parts the server describes itself. */
export const RowsField = observer(function RowsField(props: ControlProps) {
  const { step, field, value, onChange, disabled, id, problem } = props;
  const { t } = useTranslation();
  const rows = rowsOf<Record<string, unknown>>(value);
  const shown = rows.length ? rows : [{}];
  return (
    <ListFrame {...props}>
      <ul className="flex flex-col gap-2">
        {shown.map((row, i) => (
          <ListRow
            key={`${i}/${shown.length}`} // oxlint-disable-line react/no-array-index-key
            label={t("pz-flow:rows.remove")}
            remove={disabled || shown.length < 2 ? undefined : () => onChange(without(rows, i))}
          >
            {field.item_fields.map((part) => (
              <FieldControl
                key={part.key}
                step={step}
                field={part}
                id={`${id}-${i}-${part.key}`}
                value={row[part.key] ?? part.default}
                problem={
                  problem?.path[0] === String(i) && problem.path[1] === part.key
                    ? { ...problem, path: problem.path.slice(2) }
                    : null
                }
                disabled={disabled}
                onChange={(next) => onChange(swap(shown, i, { ...row, [part.key]: next ?? "" }))}
              />
            ))}
          </ListRow>
        ))}
      </ul>
      {!disabled && (
        <AddRow label={t("pz-flow:rows.add")} disabled={!rows.length} onClick={() => onChange([...rows, {}])} />
      )}
    </ListFrame>
  );
});

/** A key that no row has or had. Lines and texts point at it, so it stays when the words change. */
function freeKey(start: string, rows: { key: string }[]) {
  const used = rows.map(({ key }) => Number(key.startsWith(start) ? key.slice(start.length) : 0) || 0);
  return start + (Math.max(0, ...used) + 1);
}

type Question = { key: string; label: string; type: string; required: boolean };
const QUESTIONS = ["text", "long_text", "number", "date", "switch"];

export const InputsField = observer(function InputsField(props: ControlProps) {
  const { value, onChange, disabled, problem } = props;
  const { t } = useTranslation();
  const rows = rowsOf<Question>(value);
  const set = (next: Question[]) => onChange(next.length ? next : undefined);
  return (
    <ListFrame {...props}>
      <ul className="flex flex-col gap-2 empty:hidden">
        {rows.map((row, i) => (
          <ListRow
            key={row.key}
            label={t("pz-flow:inputs.remove")}
            problem={partOf(problem, i)}
            remove={disabled ? undefined : () => set(without(rows, i))}
          >
            <input
              dir="auto"
              aria-label={t("pz-flow:inputs.name")}
              placeholder={t("pz-flow:inputs.name")}
              aria-invalid={!!partOf(problem, i, "label")}
              className={input}
              maxLength={100}
              value={row.label}
              disabled={disabled}
              onChange={(event) => set(swap(rows, i, { ...row, label: event.target.value }))}
            />
            <div className="grid grid-cols-[1fr_auto] items-center gap-3">
              <OneOf
                label={t("pz-flow:inputs.type")}
                value={row.type}
                options={QUESTIONS.map((type) => ({ id: type, name: t(`pz-flow:inputs.of.${type}`) }))}
                disabled={disabled}
                onChange={(type) => set(swap(rows, i, { ...row, type }))}
              />
              <Checkbox
                label={t("pz-flow:inputs.required")}
                checked={row.required}
                disabled={disabled}
                onCheckedChange={(required) => set(swap(rows, i, { ...row, required }))}
              />
            </div>
          </ListRow>
        ))}
      </ul>
      {!disabled && (
        <AddRow
          label={t("pz-flow:inputs.add")}
          onClick={() => set([...rows, { key: freeKey("value_", rows), label: "", type: "text", required: true }])}
        />
      )}
    </ListFrame>
  );
});

type Case = { key: string; is: string };

export const CasesField = observer(function CasesField(props: ControlProps) {
  const { step, value, onChange, disabled, problem, id } = props;
  const { t } = useTranslation();
  const rows = rowsOf<Case>(value);
  const add = () => onChange([...rows, { key: freeKey("case_", rows), is: "" }]);
  return (
    <ListFrame {...props}>
      <ul className="flex flex-col gap-2 empty:hidden">
        {rows.map((row, i) => (
          <ListRow
            key={row.key}
            label={t("pz-flow:cases.remove")}
            problem={partOf(problem, i)}
            remove={disabled ? undefined : () => onChange(rows.length > 1 ? without(rows, i) : undefined)}
          >
            <TextWithValues
              step={step}
              id={`${id}-${row.key}`}
              label={t("pz-flow:cases.is", { n: i + 1 })}
              placeholder={t("pz-flow:cases.is", { n: i + 1 })}
              value={String(row.is ?? "")}
              isInvalid={!!partOf(problem, i, "is")}
              disabled={disabled}
              onChange={(is) => onChange(swap(rows, i, { ...row, is }))}
            />
          </ListRow>
        ))}
      </ul>
      {!disabled && <AddRow label={t("pz-flow:cases.add")} onClick={add} />}
    </ListFrame>
  );
});

/** Ways out by the status of an answer: "404", "4**" or "404, 410". */
export const CodesField = observer(function CodesField(props: ControlProps) {
  const { value, onChange, disabled, problem, id } = props;
  const { t } = useTranslation();
  const rows = rowsOf<Case>(value);
  return (
    <ListFrame {...props}>
      <ul className="flex flex-col gap-2 empty:hidden">
        {rows.map((row, i) => (
          <ListRow
            key={row.key}
            label={t("pz-flow:codes.remove")}
            problem={partOf(problem, i)}
            remove={disabled ? undefined : () => onChange(rows.length > 1 ? without(rows, i) : undefined)}
          >
            <input
              id={`${id}-${row.key}`}
              dir="ltr"
              aria-label={t("pz-flow:codes.is", { n: i + 1 })}
              aria-invalid={!!partOf(problem, i, "is")}
              className={input}
              placeholder={["404", "4**", "404, 410"][i % 3]}
              maxLength={100}
              value={String(row.is ?? "")}
              disabled={disabled}
              onChange={(event) => onChange(swap(rows, i, { ...row, is: event.target.value }))}
            />
          </ListRow>
        ))}
      </ul>
      {!disabled && (
        <AddRow
          label={t("pz-flow:codes.add")}
          onClick={() => onChange([...rows, { key: freeKey("code_", rows), is: "" }])}
        />
      )}
    </ListFrame>
  );
});
