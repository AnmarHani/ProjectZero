// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useRef } from "react";
import type { KeyboardEvent } from "react";
import { observer } from "mobx-react";
import { Icon } from "@makeplane/propel/components/icon";
import { IconButton } from "@makeplane/propel/components/icon-button";
import { AddOutline, ArrowNarrowRightOutline, WarningTriangleFilled } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { StepIcon } from "../look";
import type { Step } from "../model";
import { NAME, useEditing } from "./actions";
import { isGap } from "./card";
import { linesTo, outline, stepOf, type Entry, type Spot } from "./graph";
import { OutcomeIcon } from "./run-look";
import { Say, useSpeaker, useStepText } from "./say";
import { titleOf } from "./sentence";
import { useFlowStore } from "./store";
import { useStepLabels } from "./use-step-labels";

const INDENT = 24;

/** The same automation as a list from top to bottom: for the phone, the keyboard, and those who read better than they draw. */
export const FlowList = observer(function FlowList() {
  const { t } = useTranslation();
  const store = useFlowStore();
  const list = useRef<HTMLUListElement>(null);
  const labels = useStepLabels();
  const editing = useEditing();
  const { shown: graph, kinds } = store;
  const entries = outline(graph, kinds, { error: t("pz-flow:port.error"), empty: t("pz-flow:port.empty") });
  const starts = entries.filter((entry) => entry.type === "step" && kinds.get(entry.step.kind)?.trigger).length;

  const add = (spot: Spot, button: HTMLElement, onlyTriggers = false) => {
    const { left, bottom } = button.getBoundingClientRect();
    store.set({ adding: { spot, x: left, y: bottom, onlyTriggers } });
  };
  const onKeyDown = (event: KeyboardEvent) => {
    const row = (event.target as HTMLElement).closest<HTMLElement>("[data-row]");
    if (!row || store.isLocked) return;
    const { row: id = "" } = row.dataset;
    const rows = [...(list.current?.querySelectorAll<HTMLElement>("[data-row]") ?? [])];
    const at = rows.indexOf(row);
    const withControl = event.ctrlKey || event.metaKey;
    if (event.key === "ArrowDown") rows[at + 1]?.focus();
    else if (event.key === "ArrowUp") rows[at - 1]?.focus();
    else if (event.key === "Delete" || event.key === "Backspace") {
      (rows[at + 1] ?? rows[at - 1])?.focus();
      editing.remove([id]);
    } else if (event.key === "F2") store.openStep(id, "settings", NAME);
    else if (withControl && event.key.toLowerCase() === "z") store.step(event.shiftKey);
    else if (withControl && event.key === "y") store.step(true);
    else if (withControl && event.key === "c") editing.copy([id]);
    else if (withControl && event.key === "x") {
      (rows[at + 1] ?? rows[at - 1])?.focus();
      editing.cut([id]);
    } else if (withControl && event.key === "v") store.paste();
    else if (withControl && event.key === "d") store.duplicate([id]);
    else return;
    event.preventDefault();
  };

  return (
    <div className="vertical-scrollbar relative scrollbar-md size-full overflow-y-auto bg-canvas">
      {/* oxlint-disable-next-line jsx-a11y/no-noninteractive-element-interactions -- the keys work on the row that has the focus */}
      <ul
        ref={list}
        aria-label={t("pz-flow:outline.label")}
        className="mx-auto flex max-w-3xl flex-col gap-1 px-4 py-6"
        onKeyDown={onKeyDown}
      >
        {entries.map((entry, i) => (
          <li
            key={
              entry.type === "step"
                ? entry.step.id
                : `${entry.type}.${JSON.stringify(entry.type === "port" ? [entry.from, entry.port.key, entry.line] : entry.line)}`
            }
            style={{ paddingInlineStart: Math.min(entry.depth, 6) * INDENT }}
          >
            {entry.type === "step" && (
              <StepRow
                step={entry.step}
                label={labels.get(entry.step.id)}
                hasLineBelow={isFollowed(entries, i)}
                add={(button) => {
                  const next = entries[i + 1];
                  if (next?.type !== "step") return;
                  const line = linesTo(graph, next.step.id).find(({ from }) => from === entry.step.id);
                  if (line) add({ line }, button);
                }}
              />
            )}
            {entry.type === "port" && (
              <PortRow
                entry={entry}
                isOnly={isOnlyWayOut(entries, i)}
                add={(button) =>
                  add(entry.line ? { line: entry.line } : { after: { id: entry.from, port: entry.port.key } }, button)
                }
              />
            )}
            {entry.type === "jump" && <JumpRow to={entry.line.to} />}
          </li>
        ))}
        {!store.isLocked && starts > 0 && (
          <li className="pt-3">
            <button
              type="button"
              className="flex min-h-8 items-center gap-2 rounded-md px-2 text-body-xs-medium text-secondary hover:bg-layer-transparent-hover hover:text-primary focus-visible:outline-2 focus-visible:outline-accent-strong max-md:min-h-11"
              onClick={(event) => add({}, event.currentTarget, true)}
            >
              <AddOutline aria-hidden="true" className="size-4" />
              {t("pz-flow:outline.another_trigger")}
            </button>
          </li>
        )}
      </ul>
    </div>
  );
});

/** Whether the next row goes on where this step ends, with nothing in between. */
function isFollowed(entries: Entry[], i: number) {
  const [entry, next] = [entries[i], entries[i + 1]];
  return next?.type === "step" && next.depth === entry.depth;
}

/** The only way out of a step needs no name. It stands right below its step, and those of a branch stand further in. */
function isOnlyWayOut(entries: Entry[], i: number) {
  const [before, entry] = [entries[i - 1], entries[i]];
  return (
    before?.type === "step" && entry.type === "port" && before.step.id === entry.from && before.depth === entry.depth
  );
}

type StepRowProps = { step: Step; label?: string; hasLineBelow: boolean; add: (button: HTMLElement) => void };

const StepRow = observer(function StepRow({ step, label, hasLineBelow, add }: StepRowProps) {
  const { t, currentLocale } = useTranslation();
  const store = useFlowStore();
  const { kind, pieces, detail } = useStepText(step);
  const problems = store.problemsOf(step.id).filter(({ code }) => store.isStrict || !isGap(code));
  const last = store.runsOf(step.id).at(-1);
  const isOpen = store.open === step.id;
  const isNext = hasLineBelow && store.shown.edges.some(({ from }) => from === step.id);
  return (
    <>
      <button
        type="button"
        data-row={step.id}
        data-step={step.id}
        aria-label={label}
        aria-pressed={isOpen}
        onClick={() => store.openStep(step.id)}
        className={cn(
          "flex w-full items-center gap-3 rounded-lg border bg-surface-1 px-3 py-2.5 text-start focus-visible:outline-2 focus-visible:outline-accent-strong",
          isOpen ? "border-accent-strong" : "border-subtle hover:border-strong",
          last?.status === "failed" && "border-danger-strong",
          step.off && "border-dashed bg-surface-2",
          store.run && !last && "opacity-50"
        )}
      >
        <StepIcon kind={kind} className={cn(step.off && "opacity-50 grayscale")} />
        <span className="flex min-w-0 flex-1 flex-col">
          {step.name && <bdi className="text-body-xs-medium wrap-anywhere text-primary">{step.name}</bdi>}
          <Say
            pieces={pieces}
            className={cn("text-body-sm-regular wrap-anywhere", step.off && "line-through opacity-60")}
          />
          {(detail || step.off) && (
            <bdi className="text-caption-md-regular wrap-anywhere text-tertiary">
              {[step.off && t("pz-flow:step.is_off"), detail]
                .filter(Boolean)
                .join(currentLocale === "ar" ? "، " : ", ")}
            </bdi>
          )}
        </span>
        {last && <OutcomeIcon outcome={last.status} />}
        {problems.length > 0 && (
          <WarningTriangleFilled aria-hidden="true" className="size-4 shrink-0 text-warning-primary" />
        )}
      </button>
      {isNext && (
        <span className="flex h-7 items-center ps-3.5">
          {store.isLocked ? <Stem /> : <AddHere label={t("pz-flow:add.between")} add={add} />}
        </span>
      )}
    </>
  );
});

const Stem = () => <span aria-hidden="true" className="ms-3 h-full w-px bg-[var(--border-color-strong)]" />;

function AddHere({ label, add }: { label: string; add: (button: HTMLElement) => void }) {
  return (
    <IconButton
      variant="ghost"
      size="sm"
      aria-label={label}
      icon={<Icon icon={AddOutline} />}
      onClick={(event) => add(event.currentTarget)}
    />
  );
}

type PortRowProps = { entry: Extract<Entry, { type: "port" }>; isOnly: boolean; add: (button: HTMLElement) => void };

/** "Yes", "No", "Each entry": the head of a branch, with a button that puts a step at its start. */
const PortRow = observer(function PortRow({ entry, isOnly, add }: PortRowProps) {
  const { t } = useTranslation();
  const store = useFlowStore();
  const { port, line } = entry;
  if (store.isLocked && !line && isOnly) return null;
  return (
    <div className="flex min-h-8 items-center gap-1 ps-1">
      {!isOnly && <bdi className="truncate text-body-xs-medium text-secondary">{port.label}</bdi>}
      {!store.isLocked &&
        (line ? (
          <AddHere label={t("pz-flow:add.after", { port: port.label })} add={add} />
        ) : (
          <button
            type="button"
            aria-label={isOnly ? undefined : t("pz-flow:add.after", { port: port.label })}
            className="flex min-h-8 items-center gap-2 rounded-md px-2 text-body-xs-medium text-accent-primary hover:bg-layer-transparent-hover focus-visible:outline-2 focus-visible:outline-accent-strong max-md:min-h-11"
            onClick={(event) => add(event.currentTarget)}
          >
            <AddOutline aria-hidden="true" className="size-4" />
            {t("pz-flow:outline.add")}
          </button>
        ))}
    </div>
  );
});

/** Where a branch comes back to a step that stands further up or down. */
const JumpRow = observer(function JumpRow({ to }: { to: string }) {
  const { t } = useTranslation();
  const store = useFlowStore();
  const speaker = useSpeaker();
  const step = stepOf(store.shown, to);
  if (!step) return null;
  const name = titleOf(step, speaker);
  return (
    <button
      type="button"
      className="flex min-h-8 items-center gap-2 rounded-md px-2 text-start text-body-xs-regular text-secondary hover:underline focus-visible:outline-2 focus-visible:outline-accent-strong max-md:min-h-11"
      onClick={() => store.openStep(to)}
    >
      <ArrowNarrowRightOutline aria-hidden="true" className="size-4 shrink-0 text-tertiary rtl:rotate-180" />
      <bdi className="wrap-anywhere">{t("pz-flow:outline.goes_on_at", { step: name })}</bdi>
    </button>
  );
});
