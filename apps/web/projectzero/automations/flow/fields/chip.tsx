// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useState } from "react";
import { observer } from "mobx-react";
import { Button } from "@makeplane/propel/components/button";
import { Popover, PopoverContent, PopoverTrigger } from "@makeplane/propel/components/popover";
import { useTranslation } from "@plane/i18n";
import type { Step } from "../../model";
import { useSpeaker } from "../say";
import { stepName, valueName, type Speaker } from "../sentence";
import { useFlowStore } from "../store";
import { follow, onlyValue, partsOf, shortly, sourceOf, sourcesFor, type Value } from "../values";
import { input } from "./frame";

export const chipClass =
  "mx-px inline-flex max-w-full cursor-pointer items-center gap-1 rounded-sm bg-accent-subtle px-1.5 align-baseline text-body-xs-medium text-accent-primary hover:bg-accent-subtle-hover";
export const brokenClass = chipClass.replace(/accent/g, "danger");

/** The words of a chip: the value, after the step it comes from when that is not what started everything. */
export function chipText(value: Value, step: Step, speaker: Speaker) {
  if (value.broken) return value.raw.slice(2, -2).trim() || "…";
  const { path, filters } = value;
  const from = path?.[0] === "steps" ? sourceOf(speaker.graph, speaker.kinds, step.id, path).step : null;
  const name = valueName(value, step, speaker);
  const words = from && name !== stepName(from, speaker.kinds) ? `${stepName(from, speaker.kinds)} › ${name}` : name;
  return filters ? `${words} ${filters}` : words;
}

/** What an inserted value was in the latest test, or in the example, before its changes. */
function useSample(step: Step, value: Value | null) {
  const store = useFlowStore();
  if (!value?.path) return "";
  const { path } = value;
  const source = sourcesFor(store.graph, store.kinds, step.id, store.outputs).find((each) =>
    each.path.every((part, i) => part === path[i])
  );
  return source ? shortly(follow(source.data, path.slice(source.path.length))) : "";
}

type FormProps = { step: Step; raw: string; onDone: (raw: string) => void; onRemove: () => void };

/** The value as it is written, for those who want more than the list has. */
export const ValueForm = observer(function ValueForm({ step, raw, onDone, onRemove }: FormProps) {
  const { t } = useTranslation();
  const [text, setText] = useState(raw.replace(/^\{\{\s*|\s*\}\}$/g, ""));
  const made = `{{ ${text.trim()} }}`;
  const value = onlyValue(made);
  const isRead = !!value && !value.broken && partsOf(made).length === 1;
  const sample = useSample(step, value);
  return (
    <form
      className="flex w-80 max-w-[calc(100vw-3rem)] flex-col gap-3 p-1"
      onSubmit={(event) => {
        event.preventDefault();
        event.stopPropagation();
        if (isRead) onDone(made);
      }}
    >
      <label className="flex flex-col gap-1.5 text-body-xs-medium text-primary">
        {t("pz-flow:values.written")}
        <textarea
          dir="ltr"
          rows={2}
          spellCheck={false}
          className={`${input} font-code`}
          value={text}
          aria-invalid={!!text.trim() && !isRead}
          // oxlint-disable-next-line jsx-a11y/no-autofocus -- the person asked for this field
          autoFocus
          onChange={(event) => setText(event.target.value)}
          onKeyDown={(event) => {
            if (event.key !== "Enter" || event.shiftKey) return;
            event.preventDefault();
            event.currentTarget.form?.requestSubmit();
          }}
        />
      </label>
      <p className="text-caption-md-regular text-tertiary">
        {text.trim() && !isRead
          ? t("pz-flow:values.unreadable")
          : sample
            ? t("pz-flow:values.sample_is", { value: sample.slice(0, 120) })
            : t("pz-flow:values.changes")}
      </p>
      <div className="flex justify-end gap-2">
        <Button variant="ghost" size="sm" stretch="auto" label={t("common.remove")} onClick={onRemove} />
        <Button
          type="submit"
          variant="primary"
          size="sm"
          stretch="auto"
          label={t("pz-flow:values.apply")}
          disabled={!isRead}
        />
      </div>
    </form>
  );
});

/** One inserted value that stands for a whole setting. A click shows how it is written. */
export const ValueChip = observer(function ValueChip(props: {
  step: Step;
  raw: string;
  onChange: (raw: string | null) => void;
  disabled?: boolean;
}) {
  const { step, raw, onChange, disabled } = props;
  const { t } = useTranslation();
  const speaker = useSpeaker();
  const [isOpen, setIsOpen] = useState(false);
  const value = onlyValue(raw);
  const text = value ? chipText(value, step, speaker) : raw;
  return (
    <Popover open={isOpen} onOpenChange={setIsOpen}>
      <PopoverTrigger
        disabled={disabled}
        render={<button type="button" className={`${value && !value.broken ? chipClass : brokenClass} min-h-6`} />}
        aria-label={t("pz-flow:values.chip", { name: text })}
      >
        <bdi className="truncate">{text}</bdi>
      </PopoverTrigger>
      <PopoverContent side="bottom" align="start">
        <ValueForm
          step={step}
          raw={raw}
          onDone={(made) => {
            setIsOpen(false);
            onChange(made);
          }}
          onRemove={() => {
            setIsOpen(false);
            onChange(null);
          }}
        />
      </PopoverContent>
    </Popover>
  );
});
