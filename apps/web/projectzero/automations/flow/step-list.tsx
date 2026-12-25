// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useId, useRef, useState } from "react";
import type { KeyboardEvent } from "react";
import { observer } from "mobx-react";
import { Icon } from "@makeplane/propel/components/icon";
import { InputField } from "@makeplane/propel/components/input-field";
import { LockOutline, SearchOutline } from "@makeplane/propel/icons";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { StepIcon } from "../look";
import type { Kind } from "../model";
import { useFlowStore } from "./store";

/** What a step that is dragged from the list carries. */
export const DRAGGED = "application/x-pz-step";

type Props = {
  choose: (kind: string) => void;
  /** Whether triggers, other steps or both can be put here. */
  only?: "triggers" | "steps";
  isDraggable?: boolean;
  focusSearch?: boolean;
  className?: string;
};

const fits = (kind: Kind, wanted: string) =>
  [kind.label, kind.text].some((text) => text.toLocaleLowerCase().includes(wanted));

/** All steps by group, with a search. Beside the canvas, in the window of a `+`, and on the phone. */
export const StepList = observer(function StepList({
  choose,
  only,
  isDraggable = false,
  focusSearch,
  className,
}: Props) {
  const { t } = useTranslation();
  const store = useFlowStore();
  const id = useId();
  const list = useRef<HTMLDivElement>(null);
  const [search, setSearch] = useState("");
  const wanted = search.trim().toLocaleLowerCase();
  const steps = [...store.kinds.values()].filter(
    (kind) => (!only || kind.trigger === (only === "triggers")) && fits(kind, wanted)
  );
  const groups = store.groups
    .map(({ key, label }) => ({ key, label, steps: steps.filter((kind) => kind.group === key) }))
    .filter((group) => group.steps.length);

  const move = (event: KeyboardEvent) => {
    const rows = [...(list.current?.querySelectorAll<HTMLElement>("[data-kind]") ?? [])];
    const at = rows.indexOf(document.activeElement as HTMLElement);
    const isInSearch = document.activeElement instanceof HTMLInputElement;
    if (event.key === "Enter" && isInSearch && wanted) {
      const first = steps.find(({ available }) => available);
      if (first) choose(first.kind);
    } else if (event.key === "ArrowDown") rows[Math.min(at + 1, rows.length - 1)]?.focus();
    else if (event.key === "ArrowUp" && at > 0) rows[at - 1].focus();
    else if (event.key === "ArrowUp" && at === 0) list.current?.parentElement?.querySelector("input")?.focus();
    else return;
    event.preventDefault();
  };

  return (
    // oxlint-disable-next-line jsx-a11y/no-static-element-interactions -- the arrow keys go from the search to its results
    <div className={cn("flex min-h-0 flex-col", className)} onKeyDown={move}>
      <div className="p-2">
        <InputField
          type="search"
          dir="auto"
          size="md"
          orientation="vertical"
          value={search}
          // oxlint-disable-next-line jsx-a11y/no-autofocus -- the window was opened to look for a step
          autoFocus={focusSearch}
          placeholder={t("pz-flow:list.search")}
          aria-label={t("pz-flow:list.search")}
          startIcon={<Icon icon={SearchOutline} tint="tertiary" />}
          onChange={(event) => setSearch(event.target.value)}
        />
      </div>
      <div ref={list} className="vertical-scrollbar relative scrollbar-sm min-h-0 flex-1 overflow-y-auto px-2 pb-2">
        {!groups.length && (
          <p role="status" className="px-2 py-4 text-body-xs-regular text-secondary">
            {t("pz-flow:list.nothing")}
          </p>
        )}
        {groups.map((group) => (
          <section key={group.key} aria-labelledby={`${id}-${group.key}`} className="pb-2">
            <h3 id={`${id}-${group.key}`} className="px-2 pt-2 pb-1 text-caption-md-medium text-tertiary">
              {group.label}
            </h3>
            {group.steps.map((kind) => (
              <button
                key={kind.kind}
                type="button"
                data-kind={kind.kind}
                title={isDraggable ? kind.text : undefined}
                aria-disabled={!kind.available}
                aria-describedby={isDraggable ? `${id}-${kind.kind}` : undefined}
                draggable={isDraggable && kind.available}
                onDragStart={(event) => {
                  event.dataTransfer.setData(DRAGGED, kind.kind);
                  event.dataTransfer.effectAllowed = "copy";
                }}
                onClick={() => kind.available && choose(kind.kind)}
                className={cn(
                  "flex w-full gap-2 rounded-md px-2 py-1.5 text-start focus-visible:outline-2 focus-visible:outline-accent-strong",
                  kind.available ? "hover:bg-layer-transparent-hover" : "cursor-not-allowed",
                  isDraggable && kind.available && "cursor-grab active:cursor-grabbing",
                  isDraggable && kind.available ? "items-center" : "items-start"
                )}
              >
                <StepIcon kind={kind} size="sm" className={cn(!kind.available && "opacity-50 grayscale")} />
                <span className="flex min-w-0 flex-1 flex-col">
                  <span className={cn("text-body-xs-medium", kind.available ? "text-primary" : "text-tertiary")}>
                    {kind.label}
                  </span>
                  {/* In the narrow list beside the canvas the explanation comes with the pointer. */}
                  {(!isDraggable || !kind.available) && (
                    <span className="text-caption-md-regular text-tertiary">
                      {kind.available ? kind.text : kind.why?.message}
                    </span>
                  )}
                </span>
                {isDraggable && (
                  <span hidden id={`${id}-${kind.kind}`}>
                    {kind.available ? kind.text : kind.why?.message}
                  </span>
                )}
                {!kind.available && (
                  <LockOutline aria-hidden="true" className="mt-0.5 size-3.5 shrink-0 text-tertiary" />
                )}
              </button>
            ))}
          </section>
        ))}
      </div>
    </div>
  );
});
