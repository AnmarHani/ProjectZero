// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { memo } from "react";
import { Handle, Position, type Node, type NodeProps } from "@xyflow/react";
import { observer } from "mobx-react";
import { Tooltip } from "@makeplane/propel/components/tooltip";
import { AddOutline, WarningTriangleFilled } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { StepIcon } from "../look";
import type { Port, Step } from "../model";
import { linesFrom, portsOf, stepOf } from "./graph";
import { OutcomeIcon } from "./run-look";
import { Say, useStepText } from "./say";
import { caseName } from "./sentence";
import { useFlowStore } from "./store";

export type StepNode = Node<Record<string, never>, "step">;
export const CARD_WIDTH = 220;

/** The names of the ways out, for those that a step makes up by itself. */
export function usePorts(step: Step) {
  const { t } = useTranslation();
  const { kinds } = useFlowStore();
  return portsOf(step, kinds.get(step.kind), {
    error: t("pz-flow:port.error"),
    empty: t("pz-flow:port.empty"),
    case: (is) => caseName(is, step, t),
  });
}

/** Codes of settings that nobody has filled in yet. They stay quiet until somebody wants to publish. */
export const isGap = (code: string) => code === "required" || code === "not_connected";

/** Where a step stands on the page, on the canvas or in the list. */
export const cardOf = (id: string | undefined) =>
  document.querySelector<HTMLElement>(`.react-flow__node[data-id="${id}"], [data-row="${id}"]`);

// Small to look at, with more room to take hold of.
const dot =
  "!size-2.5 !min-h-0 !min-w-0 !rounded-full !border !border-[var(--border-color-strong-1)] !bg-surface-1 after:absolute after:-inset-2 hover:!border-[var(--border-color-accent-strong)]";

/** The dot where a line begins, with a `+` while none does. */
function WayOut({ step, port, isOpen }: { step: Step; port: Port; isOpen: boolean }) {
  const { t } = useTranslation();
  const store = useFlowStore();
  return (
    <>
      <Handle type="source" id={port.key} position={Position.Right} className={dot} isConnectable={!store.isLocked} />
      {isOpen && !store.isLocked && (
        // It begins in the middle of the dot, which must stay free for drawing a line.
        <span className="pointer-events-none absolute start-full top-1/2 flex -translate-y-1/2 items-center ps-1">
          <span className="h-px w-4 bg-[var(--border-color-strong-1)]" />
          <button
            type="button"
            // The keyboard adds a step with "+" on the card, so this is no stop of its own.
            tabIndex={-1}
            aria-label={t("pz-flow:add.after", { port: port.label })}
            className="nodrag nopan pointer-events-auto grid size-5 cursor-pointer place-items-center rounded-full border border-strong bg-surface-1 text-secondary hover:border-accent-strong hover:bg-accent-subtle hover:text-accent-primary pointer-coarse:size-7"
            onClick={(event) => {
              event.stopPropagation();
              const { left, bottom } = event.currentTarget.getBoundingClientRect();
              store.set({ adding: { spot: { after: { id: step.id, port: port.key } }, x: left, y: bottom } });
            }}
          >
            <AddOutline aria-hidden="true" className="size-3" />
          </button>
        </span>
      )}
    </>
  );
}

export const StepCard = memo(
  observer(function StepCard({ id, selected }: NodeProps<StepNode>) {
    const store = useFlowStore();
    const step = stepOf(store.shown, id);
    return step ? <Card step={step} isSelected={selected} /> : null;
  })
);

const Card = observer(function Card({ step, isSelected }: { step: Step; isSelected: boolean }) {
  const { t, currentLocale } = useTranslation();
  const store = useFlowStore();
  const { kind, pieces, detail } = useStepText(step);
  const ports = usePorts(step);
  const lines = linesFrom(store.shown, step.id);
  const isOpen = (port: Port) => !lines.some((line) => line.port === port.key);
  const problems = store.problemsOf(step.id).filter(({ code }) => store.isStrict || !isGap(code));
  const runs = store.runsOf(step.id);
  const last = runs.at(-1);
  const turns = store.run?.steps.filter(({ node, attempt }) => node === step.id && attempt === 0).length ?? 0;
  const isMissed = !!store.run && !runs.length;
  const isTrigger = !!kind?.trigger;
  return (
    <div
      data-step={step.id}
      style={{ width: CARD_WIDTH }}
      className={cn(
        "relative border bg-surface-1 shadow-raised-100 transition-[border-color,box-shadow]",
        // What starts an automation opens to one side only.
        isTrigger ? "rounded-l-[28px] rounded-r-lg" : "rounded-lg", // pz-physical: the canvas always runs left to right
        isSelected ? "border-accent-strong ring-2 ring-accent-strong/25" : "border-subtle hover:border-strong",
        last?.status === "failed" && "border-danger-strong",
        step.off && "border-dashed bg-surface-2 shadow-none",
        isMissed && "opacity-45"
      )}
    >
      <div className="relative">
        {!isTrigger && (
          <Handle
            type="target"
            position={Position.Left}
            className={cn(dot, "!top-7")}
            isConnectable={!store.isLocked}
          />
        )}
        <div
          dir={currentLocale === "ar" ? "rtl" : "ltr"}
          className={cn("flex min-h-14 gap-2.5 p-3 pe-3.5", isTrigger && "ps-3.5")}
        >
          <StepIcon kind={kind} className={cn(step.off && "opacity-50 grayscale")} />
          <div className="flex min-w-0 flex-1 flex-col justify-center gap-0.5">
            {step.name && <bdi className="truncate text-body-xs-medium text-primary">{step.name}</bdi>}
            <Say
              pieces={pieces}
              className={cn("line-clamp-3 text-body-xs-regular wrap-anywhere", step.off && "line-through opacity-60")}
            />
            {detail && <bdi className="truncate text-caption-sm-regular text-tertiary">{detail}</bdi>}
            {step.off && <span className="text-caption-sm-medium text-tertiary">{t("pz-flow:step.is_off")}</span>}
          </div>
        </div>
        {ports.length === 1 && (
          <div className="absolute inset-x-0 top-7 h-0">
            <WayOut step={step} port={ports[0]} isOpen={isOpen(ports[0])} />
          </div>
        )}
      </div>
      {ports.length > 1 && (
        <ul className="border-t border-subtle py-1">
          {ports.map((port) => (
            <li key={port.key} className="relative flex h-6 items-center justify-end ps-3 pe-4">
              <bdi className="truncate text-caption-md-regular text-secondary">{port.label}</bdi>
              <WayOut step={step} port={port} isOpen={isOpen(port)} />
            </li>
          ))}
        </ul>
      )}
      {last ? (
        <span className="absolute -end-2 -top-2 flex h-5 items-center gap-1 rounded-full border border-subtle bg-surface-1 px-0.5 shadow-raised-100">
          <OutcomeIcon outcome={last.status} />
          {turns > 1 && <span className="pe-1 text-caption-sm-medium text-secondary">{turns}</span>}
        </span>
      ) : (
        problems.length > 0 && (
          <Tooltip label={problems[0].message}>
            <span className="absolute -end-2 -top-2 grid size-5 place-items-center rounded-full border border-subtle bg-surface-1 shadow-raised-100">
              <WarningTriangleFilled aria-hidden="true" className="size-3.5 text-warning-primary" />
            </span>
          </Tooltip>
        )
      )}
    </div>
  );
});
