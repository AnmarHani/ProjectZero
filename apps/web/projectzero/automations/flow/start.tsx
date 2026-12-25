// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { observer } from "mobx-react";
import { Popover, PopoverContent, PopoverTrigger } from "@makeplane/propel/components/popover";
import { useTranslation } from "@plane/i18n";
import { StepIcon } from "../look";
import { cardOf } from "./card";
import { StepList } from "./step-list";
import { useFlowStore } from "./store";

/** On an empty canvas: the one question that every automation begins with. */
export const WhatStarts = observer(function WhatStarts() {
  const { t } = useTranslation();
  const store = useFlowStore();
  const triggers = [...store.kinds.values()].filter(({ trigger, available }) => trigger && available);
  return (
    <div className="absolute inset-0 overflow-y-auto bg-canvas">
      <div className="mx-auto flex min-h-full max-w-3xl flex-col justify-center gap-4 px-4 py-8">
        <h2 className="text-h5-medium text-primary">{t("pz-flow:begin.title")}</h2>
        <ul className="grid gap-2 sm:grid-cols-2">
          {triggers.map((kind) => (
            <li key={kind.kind}>
              <button
                type="button"
                data-kind={kind.kind}
                className="flex size-full items-start gap-3 rounded-lg border border-subtle bg-surface-1 px-3 py-2.5 text-start hover:border-accent-strong focus-visible:outline-2 focus-visible:outline-accent-strong"
                onClick={() => store.add(kind.kind, {})}
              >
                <StepIcon kind={kind} />
                <span className="flex min-w-0 flex-col">
                  <span className="text-body-sm-medium text-primary">{kind.label}</span>
                  <span className="text-caption-md-regular text-tertiary">{kind.text}</span>
                </span>
              </button>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
});

/** The window with the steps, beside the `+` that was clicked. */
export const AddWindow = observer(function AddWindow() {
  const { t } = useTranslation();
  const store = useFlowStore();
  const { adding } = store;
  const close = () => store.set({ adding: null });
  const hasSpot = !!adding && !!(adding.spot.after || adding.spot.line);
  const from = adding?.spot.after?.id ?? adding?.spot.line?.from;
  return (
    <Popover open={!!adding} onOpenChange={(open) => !open && close()}>
      <PopoverTrigger render={<span className="sr-only" />} nativeButton={false} tabIndex={-1} aria-hidden="true" />
      {adding && (
        <PopoverContent
          side="bottom"
          align="start"
          sideOffset={6}
          aria-label={t("pz-flow:list.title")}
          anchor={{ getBoundingClientRect: () => new DOMRect(adding.x, adding.y, 1, 1) }}
          // Back to the step it began at, but a new step has the focus already.
          finalFocus={() => !store.open && cardOf(from)}
        >
          <StepList
            focusSearch
            only={adding.onlyTriggers ? "triggers" : hasSpot ? "steps" : undefined}
            className="-m-1 max-h-96 w-80 max-w-[calc(100vw-2rem)]"
            choose={(kind) => {
              const { spot } = adding;
              close();
              store.add(kind, spot);
            }}
          />
        </PopoverContent>
      )}
    </Popover>
  );
});
