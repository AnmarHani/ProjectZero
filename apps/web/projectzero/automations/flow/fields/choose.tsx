// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

// Settings that are chosen from what the organization has: people, projects, statuses, labels, fields and tasks.

import { createContext, useContext, useState } from "react";
import { observer } from "mobx-react";
import { Button } from "@makeplane/propel/components/button";
import { Switch } from "@makeplane/propel/components/switch";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { KindIcon, Standing } from "../../connections/look";
import { useConnections } from "../../connections/use-connections";
import { ConnectionWindow } from "../../connections/window";
import { StepIcon } from "../../look";
import type { Choice, Step } from "../../model";
import type { Choices } from "../choices";
import { before, inOrder, loopsAround, stepOf } from "../graph";
import { useSpeaker } from "../say";
import { titleOf } from "../sentence";
import { useFlowStore } from "../store";
import { hasValue, isRole, onlyValue, pathText, ROLES, sampleOf } from "../values";
import { Frame, input, type ControlProps } from "./frame";
import { ManyOf, OneOf, type Option } from "./pick";
import { SUITS, Templated, TemplatedList } from "./templated";

export const ChoicesContext = createContext<Choices | null>(null);
export function useChoicesHere() {
  const choices = useContext(ChoicesContext);
  if (!choices) throw new Error("There are no choices here");
  return choices;
}

/** The project that a step works in, as far as it is known before the automation runs. */
export function useProjectOf(step: Step) {
  const { flow } = useFlowStore();
  const { project } = step.params;
  if (typeof project === "string" && project && !hasValue(project)) return project;
  return "project" in flow.place ? flow.place.project : undefined;
}

const isEmail = (text: string) => /^[^@\s,;<>"]+@[^@\s,;<>"]+\.[^@\s,;<>".]{2,}$/.test(text);
const personOf = (entry: unknown) =>
  entry && typeof entry === "object" ? String((entry as { person?: unknown }).person ?? "") : String(entry);

export const PeopleField = observer(function PeopleField(props: ControlProps) {
  const { field, label, problem, disabled } = props;
  const { t } = useTranslation();
  const { people } = useChoicesHere();
  const store = useFlowStore();
  const abouts = store.graph.nodes.map(({ kind }) => store.kinds.get(kind)?.about);
  // Without a task or a request nobody is assigned to anything, and what starts by itself was started by nobody.
  const roles: string[] = ROLES.filter((role) =>
    role === "starter"
      ? store.graph.nodes.some(({ kind }) => kind === "manual")
      : abouts.some((about) => about === "task" || about === "request" || !about)
  );
  const isRequest = abouts.includes("request");
  const heading = t("pz-flow:people.by_role");
  const options: Option[] = [
    ...roles.map((id) => ({
      id,
      name: t(`pz-flow:people.pick.${(isRequest && { assignees: "resolver", creator: "requester" }[id]) || id}`),
      group: heading,
    })),
    ...people
      .filter(({ assignable }) => assignable || !field.assignable)
      .map(({ id, name }) => ({ id, name, group: t("pz-flow:people.by_name") })),
  ];
  return (
    <TemplatedList {...props}>
      {(plain, set) => (
        <ManyOf
          label={label}
          values={plain.map(personOf)}
          options={options}
          allowTyped={field.emails ? isEmail : undefined}
          isInvalid={!!problem}
          disabled={disabled}
          placeholder={t(field.emails ? "pz-flow:people.choose_or_type" : "pz-flow:people.choose")}
          onChange={(ids) => set(ids.map((id) => (isRole(id) || isEmail(id) ? id : { person: id })))}
        />
      )}
    </TemplatedList>
  );
});

export const ProjectField = observer(function ProjectField(props: ControlProps) {
  const { field, value, onChange, label, problem, disabled } = props;
  const { t } = useTranslation();
  const { projects } = useChoicesHere();
  return (
    <Templated {...props}>
      <OneOf
        label={label}
        value={value as string}
        options={projects}
        empty={field.required ? undefined : t("pz-flow:project.any")}
        placeholder={t("pz-flow:project.choose")}
        isInvalid={!!problem}
        disabled={disabled}
        onChange={(id) => onChange(id || undefined)}
      />
    </Templated>
  );
});

type Where = { projects?: string[]; folders?: string[]; departments?: string[]; everywhere?: boolean };
const WHERE = ["projects", "folders", "departments"] as const;

export const WhereField = observer(function WhereField(props: ControlProps) {
  const { field, value, onChange, id, label, problem, disabled } = props;
  const { t } = useTranslation();
  const choices = useChoicesHere();
  const now = (value ?? {}) as Where;
  const [chosen, setChosen] = useState<(typeof WHERE)[number] | "everywhere">(
    WHERE.find((key) => now[key]?.length) ?? "everywhere"
  );
  const modes = ["everywhere", ...WHERE.filter((key) => choices[key].length || key === chosen)];
  return (
    <Frame id={id} label={label} help={field.help} required={field.required} problem={problem?.message}>
      <OneOf
        label={label}
        value={chosen}
        options={modes.map((mode) => ({ id: mode, name: t(`pz-flow:where.${mode}`) }))}
        disabled={disabled}
        onChange={(mode) => {
          setChosen(mode as typeof chosen);
          onChange(mode === "everywhere" ? { everywhere: true } : { [mode]: [] });
        }}
      />
      {chosen !== "everywhere" && (
        <ManyOf
          label={t(`pz-flow:where.${chosen}`)}
          values={now[chosen] ?? []}
          options={choices[chosen]}
          isInvalid={!!problem}
          disabled={disabled}
          onChange={(ids) => onChange({ [chosen]: ids })}
        />
      )}
    </Frame>
  );
});

function useStatuses(step: Step): Option[] {
  const { t } = useTranslation();
  const { groups, statuses } = useChoicesHere();
  const project = useProjectOf(step);
  const under = (group: string) => (status: Choice) => ({ id: status.id, name: status.name, group });
  return [
    ...statuses(project).map(under(t("pz-flow:status.of_project"))),
    ...groups.map(under(t("pz-flow:status.of_any"))),
  ];
}

export const StatusField = observer(function StatusField(props: ControlProps) {
  const { step, field, value, onChange, label, problem, disabled } = props;
  const { t } = useTranslation();
  const options = useStatuses(step);
  return (
    <Templated {...props}>
      <OneOf
        label={label}
        value={value as string}
        options={options}
        empty={field.required ? undefined : t("pz-flow:status.usual")}
        isInvalid={!!problem}
        disabled={disabled}
        onChange={(id) => onChange(id || undefined)}
      />
    </Templated>
  );
});

export const StatusesField = observer(function StatusesField(props: ControlProps) {
  const { step, field, value, onChange, id, label, problem, disabled } = props;
  const { t } = useTranslation();
  const options = useStatuses(step);
  return (
    <Frame id={id} label={label} help={field.help} required={field.required} problem={problem?.message}>
      <ManyOf
        label={label}
        values={(value as string[] | null) ?? []}
        options={options}
        placeholder={t("pz-flow:status.any")}
        isInvalid={!!problem}
        disabled={disabled}
        onChange={(ids) => onChange(ids.length ? ids : undefined)}
      />
    </Frame>
  );
});

export const LabelsField = observer(function LabelsField(props: ControlProps) {
  const { step, label, problem, disabled } = props;
  const { t } = useTranslation();
  const { labels } = useChoicesHere();
  const names = labels(useProjectOf(step));
  return (
    <TemplatedList {...props}>
      {(plain, set) => (
        <ManyOf
          label={label}
          values={plain.map(String)}
          options={names.map((name) => ({ id: name, name }))}
          allowTyped={(text) => !!text && text.length <= 255}
          placeholder={t("pz-flow:labels.choose")}
          isInvalid={!!problem}
          disabled={disabled}
          onChange={set}
        />
      )}
    </TemplatedList>
  );
});

/** The fields that a setting offers: the built-in ones that it names, and the custom ones. */
export function useFieldOptions(field: ControlProps["field"], isForWriting: boolean): Option[] {
  const { t } = useTranslation();
  const { fields } = useChoicesHere();
  const isDateOnly = field.type === "field" && field.options.every(({ value }) => value.endsWith("_date"));
  const custom = fields.filter(
    ({ type, editable }) => (!isForWriting || editable) && (!isDateOnly || type === "date") && type !== "formula"
  );
  return [
    ...field.options.map(({ value, label }) => ({ id: value, name: label ?? value })),
    ...custom.map(({ key, name }) => ({ id: key, name, group: t("pz-flow:fields.custom") })),
  ];
}

export const FieldField = observer(function FieldField(props: ControlProps) {
  const { field, value, onChange, id, label, problem, disabled } = props;
  const options = useFieldOptions(field, false);
  return (
    <Frame id={id} label={label} help={field.help} required={field.required} problem={problem?.message}>
      <OneOf
        label={label}
        value={value as string}
        options={options}
        isInvalid={!!problem}
        disabled={disabled}
        onChange={(key) => onChange(key || undefined)}
      />
    </Frame>
  );
});

const BY_NUMBER = "number";

/** Which task or request a step is about: by what it came from, or by its number. */
export const ItemField = observer(function ItemField(props: ControlProps) {
  const { step, field, value, onChange, label, problem, disabled } = props;
  const { t } = useTranslation();
  const store = useFlowStore();
  const [isTyping, setIsTyping] = useState(false);
  const speaker = useSpeaker();
  const { graph, kinds } = store;
  const usual = typeof field.default === "string" ? field.default : "";
  const isRequest = field.key === "request" || usual.includes("trigger.request");
  const nouns = field.required ? [isRequest ? "request" : "task"] : ["task", "request"];
  const earlier = before(graph, step.id);
  const steps = inOrder(graph, kinds).filter(({ id }) => earlier.has(id));
  const has = (each: Step, noun: string) => {
    const sample = sampleOf(each, kinds.get(each.kind));
    return !!sample && typeof sample === "object" && noun in sample;
  };
  const own = steps.flatMap((each) =>
    nouns.flatMap((noun): Option[] => {
      const isTrigger = !!kinds.get(each.kind)?.trigger;
      // What only changes a task gives the same one back, so it is no other choice.
      const isOther = isTrigger || /_(create|find)$/.test(each.kind) || !each.kind.startsWith(noun);
      if (!has(each, noun) || !isOther) return [];
      if (isTrigger) return [{ id: `{{ trigger.${noun}.id }}`, name: t(`pz-flow:item.trigger_${noun}`) }];
      return [
        {
          id: `{{ steps.${each.id}.${noun}.id }}`,
          name: t(`pz-flow:item.step_${noun}`, { step: titleOf(each, speaker) }),
        },
      ];
    })
  );
  const loop = stepOf(graph, loopsAround(graph, kinds, step.id).at(-1));
  if (loop) own.push({ id: "{{ loop.item.id }}", name: t("pz-flow:item.entry") });
  const options = own.filter(({ id }, i) => own.findIndex((other) => other.id === id) === i);
  const only = onlyValue(value);
  const known = only?.path && !only.filters && options.find(({ id }) => id === `{{ ${pathText(only.path!)} }}`);
  // The default stands there although nothing of the kind starts this automation: it is a gap, not a choice.
  const isLost = only && !known && value === field.default;
  const isNumber = isTyping || (!!value && !hasValue(value));
  const pick = (
    <OneOf
      label={label}
      value={known ? known.id : isNumber ? BY_NUMBER : ""}
      options={[...options, { id: BY_NUMBER, name: t(`pz-flow:item.by_number`) }]}
      empty={field.required ? undefined : t(step.kind === "notify" ? "pz-flow:item.started" : "pz-flow:item.usual")}
      isInvalid={!!problem || (!!isLost && store.isStrict)}
      disabled={disabled}
      icon={({ id }) => {
        const source = /^\{\{ steps\.(n\d+)/.exec(id)?.[1];
        const from = source ? stepOf(graph, source) : id === "{{ loop.item.id }}" ? loop : undefined;
        return from ? <StepIcon kind={kinds.get(from.kind)} size="xs" /> : undefined;
      }}
      onChange={(id) => {
        setIsTyping(id === BY_NUMBER);
        onChange(id === BY_NUMBER ? "" : id || undefined);
      }}
    />
  );
  return (
    <Templated {...props} value={known || isLost ? undefined : value} suits={SUITS.item}>
      {pick}
      {isNumber && (
        <input
          dir="ltr"
          aria-label={t("pz-flow:item.number")}
          aria-invalid={!!problem}
          className={cn(input, "uppercase")}
          placeholder={isRequest ? "IT-42" : "WEB-12"}
          value={String(value ?? "")}
          disabled={disabled}
          onChange={(event) => onChange(event.target.value.trim() || "")}
        />
      )}
    </Templated>
  );
});

export const SwitchField = observer(function SwitchField(props: ControlProps) {
  const { field, value, onChange, id, label, problem, disabled } = props;
  return (
    <Frame
      id={id}
      label={label}
      help={field.help}
      problem={problem?.message}
      aside={
        <Switch size="sm" aria-label={label} checked={value === true} disabled={disabled} onCheckedChange={onChange} />
      }
    />
  );
});

export const ChoiceField = observer(function ChoiceField(props: ControlProps) {
  const { field, value, onChange, id, label, problem, disabled } = props;
  const { t } = useTranslation();
  const { types } = useChoicesHere();
  const options =
    field.source === "types"
      ? types
      : field.options.map(({ value: key, label: name, group }) => ({ id: key, name: name ?? key, group }));
  const hasNoTypes = field.source === "types" && types.length === 0;
  const help = hasNoTypes ? t("pz-flow:pick.no_types") : field.help;
  const frame = { id, label, help, required: field.required, problem: problem?.message };
  if (field.type === "choices")
    return (
      <Frame {...frame}>
        <ManyOf
          label={label}
          values={(value as string[] | null) ?? []}
          options={options}
          placeholder={t("pz-flow:pick.any")}
          isInvalid={!!problem}
          disabled={disabled}
          onChange={(ids) => onChange(ids.length ? ids : undefined)}
        />
      </Frame>
    );
  return (
    <Frame {...frame}>
      <OneOf
        label={label}
        value={value as string}
        options={options}
        empty={field.required || field.default !== null ? undefined : t("pz-flow:pick.any")}
        isInvalid={!!problem}
        disabled={disabled}
        onChange={(key) => onChange(key || undefined)}
      />
    </Frame>
  );
});

export const ConnectionField = observer(function ConnectionField(props: ControlProps) {
  const { field, value, onChange, id, label, problem, disabled } = props;
  const { t } = useTranslation();
  const { data } = useConnections();
  const [isAdding, setIsAdding] = useState(false);
  const [isRepairing, setIsRepairing] = useState(false);
  const fitting = (data?.results ?? []).filter(({ source }) => !field.source || source === field.source);
  const chosen = fitting.find((each) => each.id === value);
  const add = (
    <Button
      variant="secondary"
      size="sm"
      stretch="auto"
      label={t("pz-automation:connections.add")}
      disabled={disabled}
      onClick={() => setIsAdding(true)}
    />
  );
  return (
    <Frame id={id} label={label} help={field.help} required={field.required} problem={problem?.message}>
      {fitting.length || value ? (
        <OneOf
          label={label}
          value={value as string}
          options={fitting}
          empty={field.required ? undefined : t("pz-flow:connection.none")}
          icon={(option) => <KindIcon kind={fitting.find((each) => each.id === option.id)?.kind ?? ""} size="sm" />}
          isInvalid={!!problem}
          disabled={disabled}
          onChange={(key) => onChange(key || undefined)}
        />
      ) : (
        <div className="flex flex-col items-start gap-2 rounded-md border border-dashed border-strong px-3 py-2.5 text-body-xs-regular text-secondary">
          {t(field.required ? "pz-flow:connection.missing" : "pz-flow:connection.optional")}
          {!!data?.places.length && add}
        </div>
      )}
      {chosen && chosen.state !== "ok" && (
        <div className="flex items-start gap-2 rounded-md bg-warning-subtle px-3 py-2">
          <span className="min-w-0 flex-1">
            <Standing row={chosen} />
          </span>
          <Button
            variant="secondary"
            size="sm"
            stretch="auto"
            label={t("pz-automation:open")}
            aria-label={t("pz-flow:connection.open", { name: chosen.name })}
            onClick={() => setIsRepairing(true)}
          />
        </div>
      )}
      {!!(fitting.length || value) && !!data?.places.length && !disabled && <div>{add}</div>}
      {data && isAdding && (
        <ConnectionWindow
          known={data}
          source={field.source ?? undefined}
          close={() => setIsAdding(false)}
          saved={(row) => onChange(row.id)}
        />
      )}
      {data && isRepairing && chosen && (
        <ConnectionWindow known={data} connection={chosen} close={() => setIsRepairing(false)} />
      )}
    </Frame>
  );
});
