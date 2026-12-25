// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useState } from "react";
import type { ReactNode } from "react";
import { observer } from "mobx-react";
import { Popover, PopoverContent, PopoverTrigger } from "@makeplane/propel/components/popover";
import { useTranslation } from "@plane/i18n";
import type { Step } from "../../model";
import { hasValue } from "../values";
import { ValueChip, ValueForm } from "./chip";
import { Frame, type ControlProps } from "./frame";
import { swap, without } from "./pick";
import { InsertButton, ValuePicker, type Suits } from "./value-picker";

const isRecord = (value: unknown): value is Record<string, unknown> =>
  !!value && typeof value === "object" && !Array.isArray(value);
const one = (value: unknown) => (Array.isArray(value) ? value[0] : value);
const isDate = (value: unknown) => typeof value === "string" && /^\d{4}-\d{2}-\d{2}/.test(value);

/** What each type of setting can work with, for the first rows of the list of values. */
export const SUITS: Record<string, Suits> = {
  people: (value) => isRecord(one(value)) && "email" in (one(value) as object),
  project: (value, path) => isRecord(value) && path.at(-1) === "project",
  status: (value) => isRecord(value) && "group" in value,
  labels: (_value, path) => path.at(-1) === "labels",
  number: (value) => typeof value === "number",
  item: (value) => isRecord(value) && "code" in value && "title" in value,
  date: isDate,
  time: isDate,
  duration: (value) => typeof value === "number",
};

type SlotProps = {
  step: Step;
  suits?: Suits;
  /** Takes a new `{{ … }}`. */
  onInsert: (raw: string) => void;
  children: (button: ReactNode) => ReactNode;
};

/** The button that inserts a value into a setting that is not a text, with its two windows. */
export function InsertSlot({ step, suits, onInsert, children }: SlotProps) {
  const { t } = useTranslation();
  const [isPicking, setIsPicking] = useState(false);
  const [isWriting, setIsWriting] = useState(false);
  return (
    <>
      <Popover open={isWriting} onOpenChange={setIsWriting}>
        <ValuePicker
          step={step}
          open={isPicking}
          onOpenChange={setIsPicking}
          suits={suits}
          choose={onInsert}
          write={() => setIsWriting(true)}
        >
          {children(
            <span className="relative">
              <InsertButton isOpen={isPicking} />
              <PopoverTrigger
                nativeButton={false}
                tabIndex={-1}
                aria-hidden="true"
                render={<span className="pointer-events-none absolute inset-0" />}
              />
            </span>
          )}
        </ValuePicker>
        <PopoverContent side="bottom" align="end" aria-label={t("pz-flow:values.written")}>
          <ValueForm
            step={step}
            raw=""
            onDone={(raw) => {
              setIsWriting(false);
              onInsert(raw);
            }}
            onRemove={() => setIsWriting(false)}
          />
        </PopoverContent>
      </Popover>
    </>
  );
}

type Props = Pick<ControlProps, "step" | "field" | "value" | "onChange" | "id" | "label" | "problem" | "disabled"> & {
  help?: string;
  suits?: Suits;
  children: ReactNode;
};

/** A setting that is chosen, or that an earlier step gives as a whole. */
export const Templated = observer(function Templated(props: Props) {
  const {
    step,
    field,
    value,
    onChange,
    id,
    label,
    problem,
    disabled,
    help,
    suits = SUITS[field.type],
    children,
  } = props;
  const frame = { id, label, help: help ?? field.help, required: field.required, problem: problem?.message };
  if (!field.templated || disabled)
    return <Frame {...frame}>{hasValue(value) ? <Filled {...props} raw={value} /> : children}</Frame>;
  return (
    <InsertSlot step={step} suits={suits} onInsert={onChange}>
      {(button) => (
        <Frame {...frame} aside={button}>
          {hasValue(value) ? <Filled {...props} raw={value} /> : children}
        </Frame>
      )}
    </InsertSlot>
  );
});

function Filled({ step, raw, onChange, disabled }: Pick<Props, "step" | "onChange" | "disabled"> & { raw: string }) {
  return (
    <div className="flex min-h-8 items-center rounded-md border border-strong px-1.5 py-1">
      <ValueChip step={step} raw={raw} disabled={disabled} onChange={(next) => onChange(next ?? undefined)} />
    </div>
  );
}

const chosen = (value: unknown): unknown[] =>
  Array.isArray(value) ? value : value === null || value === undefined || value === "" ? [] : [value];

/** A setting with several entries, of which some may be values of earlier steps. */
export const TemplatedList = observer(function TemplatedList(
  props: Omit<Props, "children"> & { children: (plain: unknown[], set: (plain: unknown[]) => void) => ReactNode }
) {
  const {
    step,
    field,
    value,
    onChange,
    id,
    label,
    problem,
    disabled,
    help,
    suits = SUITS[field.type],
    children,
  } = props;
  const entries = chosen(value);
  const inserted = entries.filter(hasValue);
  const plain = entries.filter((entry) => !hasValue(entry));
  const set = (next: unknown[]) => onChange(next.length ? next : undefined);
  const frame = { id, label, help: help ?? field.help, required: field.required, problem: problem?.message };
  const body = (
    <>
      {children(plain, (next) => set([...next, ...inserted]))}
      {inserted.length > 0 && (
        <ul className="flex flex-wrap gap-1">
          {inserted.map((raw, i) => (
            <li key={raw} className="max-w-full">
              <ValueChip
                step={step}
                raw={raw}
                disabled={disabled}
                onChange={(next) =>
                  set([...plain, ...(next === null ? without(inserted, i) : swap(inserted, i, next))])
                }
              />
            </li>
          ))}
        </ul>
      )}
    </>
  );
  if (!field.templated || disabled) return <Frame {...frame}>{body}</Frame>;
  return (
    <InsertSlot
      step={step}
      suits={suits}
      onInsert={(raw) => !inserted.includes(raw) && set([...plain, ...inserted, raw])}
    >
      {(button) => (
        <Frame {...frame} aside={button}>
          {body}
        </Frame>
      )}
    </InsertSlot>
  );
});
