// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { Fragment, useEffect, useId, useRef, useState } from "react";
import type { ReactNode } from "react";
import { observer } from "mobx-react";
import { Button } from "@makeplane/propel/components/button";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { Menu, MenuContent, MenuItem, MenuSeparator, MenuTrigger } from "@makeplane/propel/components/menu";
import { Switch } from "@makeplane/propel/components/switch";
import { Tab, Tabs, TabsList } from "@makeplane/propel/components/tabs";
import {
  ChevronDownOutline,
  CloseOutline,
  LockOutline,
  MoreHorizontalOutline,
  PlayOutline,
  WarningTriangleFilled,
} from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn, copyTextToClipboard } from "@plane/utils";
import { StepIcon } from "../look";
import type { Field, Kind, Run, Step, StepRun } from "../model";
import { ActionRow, NAME, useStepActions } from "./actions";
import { cardOf, isGap, usePorts } from "./card";
import { DataView } from "./data";
import { FieldControl } from "./fields/control";
import { input, type FieldProblem } from "./fields/frame";
import { NumberInput } from "./fields/time";
import { OneOf } from "./fields/pick";
import { alwaysFails, connect, disconnect, ERROR, isShown, linesFrom, mayConnect, stepOf, valueOf } from "./graph";
import { OutcomeIcon } from "./run-look";
import { Say, useSpeaker, useStepText } from "./say";
import { plain, titleOf } from "./sentence";
import { useFlowStore, type Tab as TabKey } from "./store";
import { sourcesFor } from "./values";

type Props = {
  test: (id: string) => void;
  /** The step that is being tested right now. */
  testing: string | null;
  failure: string;
};

/** Everything about the chosen step. */
export const StepPanel = observer(function StepPanel(props: Props) {
  const store = useFlowStore();
  const step = stepOf(store.shown, store.open);
  return step ? <Panel key={step.id} step={step} {...props} /> : null;
});

const TABS: TabKey[] = ["settings", "input", "output"];

const Panel = observer(function Panel({ step, test, testing, failure }: Props & { step: Step }) {
  const { t } = useTranslation();
  const store = useFlowStore();
  const { kind, pieces, detail } = useStepText(step);
  const id = useId();
  const isLocked = store.isLocked;
  // What opens the step is not needed here, where it is open.
  const [, ...actions] = useStepActions()([step.id]);
  // Nothing comes into a step that starts it all.
  const tabs = kind?.trigger ? TABS.filter((tab) => tab !== "input") : TABS;
  const shown = tabs.find((tab) => tab === store.tab) ?? "settings";
  const close = () => {
    store.openStep(null);
    // The keyboard goes back to where it came from.
    cardOf(step.id)?.focus();
  };
  return (
    <section
      aria-label={plain(pieces)}
      tabIndex={-1}
      className="flex size-full min-h-0 flex-col bg-surface-1 outline-none"
      onKeyDown={(event) => {
        if (event.key !== "Escape" || event.defaultPrevented) return;
        event.stopPropagation();
        close();
      }}
    >
      <header className="flex flex-col gap-2 px-4 pt-3">
        <div data-key={NAME} className="flex items-center gap-2">
          <StepIcon kind={kind} />
          <input
            dir="auto"
            aria-label={t("pz-flow:step.name")}
            className="h-8 min-w-0 flex-1 rounded-md border border-transparent bg-transparent px-1.5 text-body-md-medium text-primary placeholder:text-primary hover:border-subtle focus-visible:border-strong focus-visible:outline-2 focus-visible:outline-accent-strong disabled:hover:border-transparent"
            placeholder={kind?.label ?? step.kind}
            maxLength={100}
            value={step.name}
            disabled={isLocked}
            onChange={(event) => store.setStep(step.id, { name: event.target.value })}
          />
          {!isLocked && (
            <Menu>
              <MenuTrigger
                render={
                  <IconButton
                    variant="ghost"
                    size="md"
                    aria-label={t("pz-flow:step.more")}
                    icon={<Icon icon={MoreHorizontalOutline} />}
                  />
                }
              />
              <MenuContent align="end">
                {actions.map((group, i) => (
                  <Fragment key={group[0].key}>
                    {i > 0 && <MenuSeparator />}
                    {group.map((action) => (
                      <ActionRow key={action.key} as={MenuItem} action={action} />
                    ))}
                  </Fragment>
                ))}
              </MenuContent>
            </Menu>
          )}
          <IconButton
            variant="ghost"
            size="md"
            aria-label={t("close")}
            icon={<Icon icon={CloseOutline} />}
            onClick={close}
          />
        </div>
        <p className="text-body-xs-regular wrap-anywhere [unicode-bidi:isolate]">
          <Say pieces={pieces} />
          {detail && <bdi className="text-tertiary"> ({detail})</bdi>}
        </p>
        <Tabs variant="underline" value={shown} onValueChange={(tab) => store.set({ tab: tab as TabKey })}>
          <TabsList aria-label={t("pz-flow:step.tabs")}>
            {tabs.map((tab) => (
              <Tab key={tab} value={tab} id={`${id}-${tab}`} label={t(`pz-flow:tab.${tab}`)} />
            ))}
          </TabsList>
        </Tabs>
      </header>
      <div
        role="tabpanel"
        aria-labelledby={`${id}-${shown}`}
        // `relative` keeps the hidden parts of the controls in here. Otherwise the whole page could be scrolled.
        className="vertical-scrollbar relative scrollbar-sm flex min-h-0 flex-1 flex-col gap-5 overflow-y-auto border-t border-subtle px-4 py-4"
      >
        {shown === "settings" && <Settings step={step} kind={kind} />}
        {shown === "input" && <Input step={step} />}
        {shown === "output" && <Output step={step} kind={kind} />}
      </div>
      {!isLocked && (
        // The button of the assistant floats over the corner.
        <footer className="flex flex-col gap-2 border-t border-subtle px-4 py-3 md:pe-18">
          {failure && (
            <p role="alert" className="text-body-xs-regular text-danger-primary">
              {failure}
            </p>
          )}
          <Button
            variant="secondary"
            size="md"
            stretch="full"
            label={t(kind?.trigger ? "pz-flow:test.trigger" : "pz-flow:test.step")}
            icon={<Icon icon={PlayOutline} />}
            loading={testing === step.id}
            disabled={!!testing || !kind?.available}
            onClick={() => test(step.id)}
          />
        </footer>
      )}
    </section>
  );
});

const CONTROL = "input, textarea, [contenteditable=true], button";

/** The first thing that is wrong with a setting, with the way to the part of it. */
function problemOf(found: { field: string | null; message: string }[], key: string): FieldProblem | null {
  const problem = found.find(({ field }) => field === key || field?.startsWith(`${key}.`));
  return problem ? { path: problem.field!.split(".").slice(1), message: problem.message } : null;
}

const Settings = observer(function Settings({ step, kind }: { step: Step; kind: Kind | undefined }) {
  const { t } = useTranslation();
  const store = useFlowStore();
  const id = useId();
  const box = useRef<HTMLDivElement>(null);
  const { focusField } = store;
  // A problem in the list leads to its setting, and a new step to its first one.
  useEffect(() => {
    if (focusField === null) return;
    store.set({ focusField: null });
    const place = focusField === NAME ? box.current?.closest("section") : box.current;
    const field = focusField ? place?.querySelector(`[data-key="${focusField}"]`) : null;
    if (focusField !== NAME) field?.scrollIntoView({ block: "center" });
    // On a phone the keyboard would hide what the setting is about.
    if (focusField !== NAME && window.matchMedia("(pointer: coarse)").matches) return;
    const controls = [...(field?.querySelectorAll<HTMLElement>(CONTROL) ?? [])];
    const control =
      controls.find((each) => each.matches('[aria-invalid="true"]')) ??
      controls.find((each) => !each.closest("[data-aside]")) ??
      controls[0];
    (control ?? box.current?.closest("section"))?.focus({ preventScroll: true });
  }, [focusField, store]);
  if (!kind) return <Notice>{t("pz-flow:unknown_step_about")}</Notice>;
  const found = store.problemsOf(step.id).filter(({ code }) => store.isStrict || !isGap(code));
  const fields = kind.fields.filter((field) => isShown(field, step.params, kind.fields));
  const general = found.filter(({ field }) => !field || !fields.some(({ key }) => field.split(".")[0] === key));
  return (
    <div ref={box} className="flex flex-col gap-5">
      {!kind.available && (
        <Notice icon={<LockOutline aria-hidden="true" className="size-4 shrink-0 text-tertiary" />}>
          {kind.why?.message}
        </Notice>
      )}
      {general.map(({ code, message }) => (
        <Notice
          key={code}
          icon={<WarningTriangleFilled aria-hidden="true" className="size-4 shrink-0 text-warning-primary" />}
        >
          {message}
        </Notice>
      ))}
      {store.flow.hooks[step.id] && <Address url={store.flow.hooks[step.id]} />}
      {fields.map((field: Field) => (
        <div key={field.key} data-key={field.key}>
          <FieldControl
            step={step}
            field={field}
            id={`${id}-${field.key}`}
            value={valueOf(step, field)}
            problem={problemOf(found, field.key)}
            disabled={store.isLocked}
            onChange={(value) => store.setParam(step.id, field.key, value)}
          />
        </div>
      ))}
      {!fields.length && !store.flow.hooks[step.id] && (
        <p className="text-body-xs-regular text-secondary">{t("pz-flow:step.no_settings", { text: kind.text })}</p>
      )}
      <More step={step} kind={kind} />
    </div>
  );
});

export function Notice({ icon, children }: { icon?: ReactNode; children: ReactNode }) {
  return (
    <p className="flex items-start gap-2 rounded-md bg-layer-1 px-3 py-2 text-body-xs-regular text-secondary">
      {icon}
      <span className="min-w-0 flex-1 wrap-anywhere">{children}</span>
    </p>
  );
}

/** Where another program calls a webhook. */
function Address({ url }: { url: string }) {
  const { t } = useTranslation();
  const [isCopied, setIsCopied] = useState(false);
  return (
    <div className="flex flex-col gap-1.5">
      <span className="text-body-xs-medium text-primary">{t("pz-flow:hook.address")}</span>
      <div className="flex items-center gap-1 rounded-md border border-subtle bg-layer-1 ps-2.5">
        <bdi dir="ltr" className="min-w-0 flex-1 truncate text-body-xs-regular text-secondary">
          {url}
        </bdi>
        <Button
          variant="ghost"
          size="md"
          stretch="auto"
          label={t(isCopied ? "pz-flow:hook.copied" : "pz-flow:hook.copy")}
          onClick={() => void copyTextToClipboard(url).then(() => setIsCopied(true))}
        />
      </div>
      <p className="text-caption-md-regular text-tertiary">{t("pz-flow:hook.about")}</p>
    </div>
  );
}

/** What few people need: errors, a note, switching a step off, and lines without a pointer. */
const More = observer(function More({ step, kind }: { step: Step; kind: Kind }) {
  const { t } = useTranslation();
  const store = useFlowStore();
  const id = useId();
  const [isOpen, setIsOpen] = useState(step.on_error !== "stop" || step.retry.times > 0 || !!step.note || step.off);
  const { isLocked: disabled } = store;
  const label = "text-body-xs-medium text-primary";
  const failed = kind.ports.find(({ key }) => key === ERROR)?.label;
  return (
    <div className="border-t border-subtle pt-2">
      <button
        type="button"
        aria-expanded={isOpen}
        aria-controls={id}
        className="flex h-8 w-full items-center gap-1 rounded-sm text-body-xs-medium text-secondary hover:text-primary focus-visible:outline-2 focus-visible:outline-accent-strong"
        onClick={() => setIsOpen(!isOpen)}
      >
        <ChevronDownOutline aria-hidden="true" className={cn("size-4", !isOpen && "-rotate-90 rtl:rotate-90")} />
        {t("pz-flow:step.further")}
      </button>
      <div id={id} hidden={!isOpen} className={cn("flex-col gap-5 pt-2", isOpen && "flex")}>
        <Ways step={step} />
        {!kind.trigger && (
          <div className="flex flex-col gap-1.5">
            <span className={label}>{t("pz-flow:on_error.label")}</span>
            <OneOf
              label={t("pz-flow:on_error.label")}
              value={step.on_error}
              options={(["stop", "continue", "path"] as const)
                .filter((each) => each !== "path" || !alwaysFails(kind))
                .map((each) => ({ id: each, name: t(`pz-flow:on_error.${each}`) }))}
              disabled={disabled}
              onChange={(on_error) => store.setStep(step.id, { on_error: on_error as Step["on_error"] })}
            />
            {failed && (
              <p className="text-caption-md-regular text-tertiary">{t("pz-flow:on_error.own", { port: failed })}</p>
            )}
          </div>
        )}
        {kind.effect === "outside" && (
          <div className="flex flex-col gap-1.5">
            <span className={label}>{t("pz-flow:retry.label")}</span>
            <div className="grid grid-cols-2 gap-2">
              <OneOf
                label={t("pz-flow:retry.label")}
                value={String(step.retry.times)}
                options={[0, 1, 2, 3].map((n) => ({ id: String(n), name: t("pz-flow:retry.times", { n }) }))}
                disabled={disabled}
                onChange={(times) => store.setStep(step.id, { retry: { ...step.retry, times: Number(times) } })}
              />
              {step.retry.times > 0 && (
                <NumberInput
                  label={t("pz-flow:retry.seconds")}
                  value={step.retry.seconds}
                  min={10}
                  max={3600}
                  disabled={disabled}
                  onChange={(seconds) => store.setStep(step.id, { retry: { ...step.retry, seconds: seconds ?? 60 } })}
                />
              )}
            </div>
            {step.retry.times > 0 && (
              <p className="text-caption-md-regular text-tertiary">{t("pz-flow:retry.seconds")}</p>
            )}
          </div>
        )}
        <label className="flex flex-col gap-1.5">
          <span className={label}>{t("pz-flow:note.label")}</span>
          <textarea
            dir="auto"
            rows={2}
            maxLength={1000}
            className={input}
            placeholder={t("pz-flow:note.placeholder")}
            value={step.note}
            disabled={disabled}
            onChange={(event) => store.setStep(step.id, { note: event.target.value })}
          />
        </label>
        <div className="flex items-center justify-between gap-3">
          <span className="flex flex-col">
            <span className={label}>{t("pz-flow:step.off")}</span>
            <span className="text-caption-md-regular text-tertiary">
              {t(kind.trigger ? "pz-flow:step.off_trigger" : "pz-flow:step.off_about")}
            </span>
          </span>
          <Switch
            size="sm"
            aria-label={t("pz-flow:step.off")}
            checked={step.off}
            disabled={disabled}
            onCheckedChange={(off) => store.setStep(step.id, { off })}
          />
        </div>
      </div>
    </div>
  );
});

/** Where a step leads, as choices. This is how lines are drawn without a pointer. */
const Ways = observer(function Ways({ step }: { step: Step }) {
  const { t } = useTranslation();
  const store = useFlowStore();
  const speaker = useSpeaker();
  const ports = usePorts(step);
  const { shown: graph, kinds } = store;
  return (
    <div className="flex flex-col gap-3">
      {ports.map((port) => {
        const lines = linesFrom(graph, step.id, port.key);
        const label = ports.length > 1 ? t("pz-flow:ways.after", { port: port.label }) : t("pz-flow:ways.next");
        const [line] = lines;
        const rest = line ? disconnect(graph, line) : graph;
        const options = graph.nodes
          .filter(({ id }) => id === line?.to || mayConnect(rest, kinds, { from: step.id, port: port.key, to: id }))
          .map((each) => ({ id: each.id, name: titleOf(each, speaker) }));
        return (
          <div key={port.key} className="flex flex-col gap-1.5">
            <span className="text-body-xs-medium text-primary">{label}</span>
            <OneOf
              label={label}
              value={line?.to ?? ""}
              options={options}
              empty={t("pz-flow:ways.end")}
              disabled={store.isLocked}
              icon={({ id }) => {
                const target = stepOf(graph, id);
                return target ? <StepIcon kind={kinds.get(target.kind)} size="xs" /> : undefined;
              }}
              onChange={(to) => store.change(to ? connect(rest, { from: step.id, port: port.key, to }) : rest)}
            />
            {lines.length > 1 && (
              <p className="text-caption-md-regular text-tertiary">
                {t("pz-flow:ways.also", {
                  steps: lines
                    .slice(1)
                    .map(({ to }) => titleOf(stepOf(graph, to)!, speaker))
                    .join(speaker.locale === "ar" ? "، " : ", "),
                })}
              </p>
            )}
          </div>
        );
      })}
    </div>
  );
});

/** The rows of a step in the shown run, or in the latest test while nothing is shown. */
function useRows(step: Step): { rows: StepRun[]; run: Run | null } {
  const store = useFlowStore();
  const run = store.run ?? store.latest;
  return { rows: store.runsOf(step.id, run), run };
}

const Input = observer(function Input({ step }: { step: Step }) {
  const { t } = useTranslation();
  const store = useFlowStore();
  const speaker = useSpeaker();
  const { rows, run } = useRows(step);
  const row = rows.at(-1);
  if (store.run?.private) return <Notice>{t("pz-flow:data.private")}</Notice>;
  if (run && row && row.input !== null && typeof row.input === "object" && Object.keys(row.input).length)
    return (
      <>
        <p className="text-caption-md-regular text-tertiary">{t("pz-flow:data.with")}</p>
        <DataView data={row.input} />
      </>
    );
  if (store.run) return <Notice>{t(row ? "pz-flow:data.nothing_in" : "pz-flow:data.not_reached")}</Notice>;
  const sources = sourcesFor(store.graph, store.kinds, step.id, store.outputs);
  if (!sources.length) return <Notice>{t("pz-flow:data.nothing_before")}</Notice>;
  return (
    <>
      <p className="text-caption-md-regular text-tertiary">{t("pz-flow:data.before")}</p>
      {sources.map(({ key, step: source, data, isSample }) => (
        <section key={key} className="flex flex-col gap-1">
          <h4 className="flex items-center gap-2">
            <StepIcon kind={source ? store.kinds.get(source.kind) : undefined} size="xs" />
            <bdi className="min-w-0 flex-1 truncate text-body-xs-medium text-primary">
              {key === "loop" ? t("pz-flow:values.entry") : source && titleOf(source, speaker)}
            </bdi>
            <span className="text-caption-sm-regular text-tertiary">
              {t(isSample ? "pz-flow:values.sample" : "pz-flow:values.from_run")}
            </span>
          </h4>
          <DataView data={data} />
        </section>
      ))}
    </>
  );
});

const Output = observer(function Output({ step, kind }: { step: Step; kind: Kind | undefined }) {
  const { t } = useTranslation();
  const store = useFlowStore();
  const { rows } = useRows(step);
  const ports = usePorts(step);
  if (store.run?.private && rows.length) return <Notice>{t("pz-flow:data.private")}</Notice>;
  if (!rows.length) {
    if (store.run) return <Notice>{t("pz-flow:data.not_reached")}</Notice>;
    const [own] = sourcesFor(
      { nodes: [step, { ...step, id: "n0" }], edges: [{ from: step.id, port: "next", to: "n0" }] },
      store.kinds,
      "n0",
      new Map()
    );
    return (
      <>
        <p className="text-caption-md-regular text-tertiary">{t("pz-flow:data.example")}</p>
        <DataView data={own?.data ?? kind?.sample ?? {}} />
      </>
    );
  }
  return rows.map((row) => {
    const port = ports.length > 1 && ports.find(({ key }) => key === row.port);
    const isPreview = !!row.output && typeof row.output === "object" && "_preview" in row.output;
    return (
      <section key={`${row.path}.${row.attempt}`} className="flex flex-col gap-2">
        <p className="flex items-center gap-2 text-body-xs-medium text-primary">
          <OutcomeIcon outcome={row.status} />
          {t(`pz-flow:outcome.${row.status}`)}
          {rows.length > 1 && (
            <span className="text-tertiary">{t("pz-flow:data.attempt", { n: row.attempt + 1 })}</span>
          )}
          {port && <bdi className="text-tertiary">{t("pz-flow:data.went", { port: port.label })}</bdi>}
        </p>
        {row.error && (
          <p className="rounded-md bg-danger-subtle px-3 py-2 text-body-xs-regular wrap-anywhere text-danger-primary">
            {row.error.message}
          </p>
        )}
        {isPreview && <Notice>{t("pz-flow:data.preview")}</Notice>}
        {row.output !== null && <DataView data={row.output} />}
      </section>
    );
  });
});
