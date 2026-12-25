// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import { useEffect, useRef, useState } from "react";
import { Editor } from "@tiptap/core";
import { observer } from "mobx-react";
import { Popover, PopoverContent, PopoverTrigger } from "@makeplane/propel/components/popover";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import type { Step } from "../../model";
import { useSpeaker } from "../say";
import { useFlowStore } from "../store";
import { onlyValue } from "../values";
import { chipText, ValueForm } from "./chip";
import { Frame, input, type ControlProps } from "./frame";
import { closeTyped, contentOf, docOf, insertValue, replaceValue, textNodes } from "./text-editor";
import { InsertButton, ValuePicker, type Suits } from "./value-picker";

type Props = {
  step: Step;
  value: string;
  onChange: (value: string) => void;
  label: string;
  id: string;
  isLong?: boolean;
  isCode?: boolean;
  isInvalid?: boolean;
  disabled?: boolean;
  placeholder?: string;
  suits?: Suits;
};
type Written = { raw: string; at: number | null; before: number; anchor: { getBoundingClientRect: () => DOMRect } };

/** A text with inserted values as chips. `{` or the button opens the list of values, and a click on a chip opens it. */
export const TextWithValues = observer(function TextWithValues(props: Props) {
  const { step, value, onChange, label, id, isLong = false, isCode = false, isInvalid, disabled, placeholder } = props;
  const { t } = useTranslation();
  const store = useFlowStore();
  const speaker = useSpeaker();
  const mount = useRef<HTMLDivElement>(null);
  const editor = useRef<Editor | null>(null);
  const [isPicking, setIsPicking] = useState(false);
  const [written, setWritten] = useState<Written | null>(null);
  /** How many characters the value takes the place of: the `{` that opened the list. */
  const [typed, setTyped] = useState(0);
  const [isEmpty, setIsEmpty] = useState(!value);

  const look = (raw: string) => {
    const one = onlyValue(raw);
    return { text: one ? chipText(one, step, speaker) : raw, isBroken: !one || one.broken };
  };
  const latest = useRef({ value, onChange, look, store });
  latest.current = { value, onChange, look, store };
  const caret = () => {
    const { current: open } = editor;
    const { left, top, bottom } = open?.view.coordsAtPos(open.state.selection.from) ?? { left: 0, top: 0, bottom: 0 };
    return { getBoundingClientRect: () => new DOMRect(left, top, 1, bottom - top) };
  };

  useEffect(() => {
    if (!mount.current) return;
    const made = new Editor({
      element: mount.current,
      editable: !disabled,
      injectCSS: false,
      extensions: textNodes({
        look: (raw) => latest.current.look(raw),
        open: (raw, at, chip) => made.isEditable && setWritten({ raw, at, before: 0, anchor: chip }),
      }),
      content: docOf(latest.current.value),
      editorProps: {
        attributes: {
          id,
          role: "textbox",
          "aria-label": label,
          "aria-multiline": String(isLong),
          dir: isCode ? "ltr" : "auto",
          class: cn(
            input,
            // The button stands at the end of the page's direction, and the text may have the other one.
            "pr-9 rtl:pr-2.5 rtl:pl-9", // pz-physical
            "pz-text cursor-text leading-[22px] wrap-anywhere whitespace-pre-wrap focus:outline-2 focus:outline-accent-strong",
            isLong && "min-h-20 py-1.5",
            // The editor has a typeface of its own.
            isCode && "min-h-32 py-1.5 !font-code"
          ),
        },
        handleKeyDown(view, event) {
          if (event.isComposing) return false;
          if ((event.ctrlKey || event.metaKey) && ["z", "y"].includes(event.key.toLowerCase())) {
            const isRedo = event.shiftKey || event.key.toLowerCase() === "y";
            if (isRedo) latest.current.store.redo();
            else latest.current.store.undo();
            return true;
          }
          if (event.key !== "Enter") return false;
          if (isLong || isCode) view.dispatch(view.state.tr.insertText("\n").scrollIntoView());
          return true;
        },
        handlePaste(_view, event) {
          const text = event.clipboardData?.getData("text/plain");
          if (!text) return false;
          const clean = isLong || isCode ? text.replace(/\r\n?/g, "\n") : text.replace(/\s*[\r\n]+\s*/g, " ");
          made.commands.insertContent(contentOf(clean));
          return true;
        },
      },
      onUpdate: ({ editor: now }) => {
        closeTyped(now);
        const text = now.getText({ blockSeparator: "" });
        setIsEmpty(!text);
        if (text !== latest.current.value) latest.current.onChange(text);
        if (!now.isFocused || now.view.composing) return;
        const { empty, from } = now.state.selection;
        const before = now.state.doc.textBetween(Math.max(0, from - 2), from, "", " ");
        // Only when somebody typed it: a second one means that they write the value themselves.
        if (empty && before.endsWith("{") && before !== "{{" && text.length === length + 1) {
          setTyped(1);
          setIsPicking(true);
        }
        length = text.length;
      },
    });
    let { length } = latest.current.value;
    editor.current = made;
    return () => {
      editor.current = null;
      made.destroy();
    };
  }, [id, label, isLong, isCode, disabled]);

  useEffect(() => {
    const { current: now } = editor;
    if (!now) return;
    if (now.getText({ blockSeparator: "" }) !== value) {
      now.commands.setContent(docOf(value), { emitUpdate: false });
      setIsEmpty(!value);
    } else if (!now.isFocused) {
      // The names of steps and people may have come or changed since.
      const chips = [...now.view.dom.querySelectorAll<HTMLElement>("[data-value]")];
      if (chips.some((chip) => chip.textContent !== latest.current.look(chip.dataset.value!).text))
        now.commands.setContent(docOf(value), { emitUpdate: false });
    }
  }, [value, speaker]);
  useEffect(() => {
    editor.current?.view.dom.setAttribute("aria-invalid", String(!!isInvalid));
  }, [isInvalid]);

  return (
    <ValuePicker
      step={step}
      open={isPicking}
      onOpenChange={(open) => {
        setIsPicking(open);
        if (open) setTyped(0);
        else requestAnimationFrame(() => editor.current?.commands.focus());
      }}
      anchor={typed ? caret() : undefined}
      suits={props.suits}
      asText={!props.suits}
      choose={(raw) => editor.current && insertValue(editor.current, raw, typed)}
      write={() => setWritten({ raw: "", at: null, before: typed, anchor: caret() })}
    >
      <div className="relative">
        <div ref={mount} />
        {isEmpty && placeholder && (
          <span
            aria-hidden="true"
            className="pointer-events-none absolute inset-x-2.5 top-1 truncate text-body-sm-regular leading-[22px] text-placeholder"
          >
            {placeholder}
          </span>
        )}
        {!disabled && (
          <span className="absolute end-0.5 top-0.5 rounded-md bg-surface-1">
            <InsertButton isOpen={isPicking} />
          </span>
        )}
      </div>
      <Popover open={!!written} onOpenChange={(open) => !open && setWritten(null)}>
        <PopoverTrigger render={<span className="sr-only" />} nativeButton={false} tabIndex={-1} aria-hidden="true" />
        {written && (
          <PopoverContent side="bottom" align="start" anchor={written.anchor} aria-label={t("pz-flow:values.written")}>
            <ValueForm
              key={`${written.at}${written.raw}`}
              step={step}
              raw={written.raw}
              onDone={(raw) => {
                setWritten(null);
                if (!editor.current) return;
                if (written.at === null) insertValue(editor.current, raw, written.before);
                else replaceValue(editor.current, written.at, raw);
              }}
              onRemove={() => {
                setWritten(null);
                if (editor.current && written.at !== null) replaceValue(editor.current, written.at, null);
              }}
            />
          </PopoverContent>
        )}
      </Popover>
    </ValuePicker>
  );
});

function isJson(text: string) {
  try {
    JSON.parse(text);
    return true;
  } catch {
    return false;
  }
}
const asString = (value: unknown) =>
  typeof value === "string" ? value : value === undefined || value === null ? "" : String(value);

/** `text`, `long_text`, `json`, `code` and `file`. Without inserted values it is an ordinary field. */
export const TextField = observer(function TextField(props: ControlProps) {
  const { step, field, value, onChange, id, label, problem, disabled } = props;
  const { t } = useTranslation();
  const isCode = field.type === "code" || field.type === "json";
  const isLong = field.type === "long_text";
  const text =
    field.type === "json" && value && typeof value === "object" ? JSON.stringify(value, null, 2) : asString(value);
  // What the server has no text for is looked at here, so that a missing bracket is seen at once.
  const isBroken = field.type === "json" && !!text.trim() && !text.includes("{{") && !isJson(text);
  const frame = {
    id,
    label,
    help: field.help ?? (field.type === "file" ? t("pz-flow:file.help") : null),
    required: field.required,
    problem: problem?.message ?? (isBroken ? t("pz-flow:json.broken") : undefined),
  };
  const set = (next: string) => onChange(next === "" ? undefined : next);
  if (field.templated)
    return (
      <Frame {...frame}>
        <TextWithValues
          step={step}
          id={`${id}-text`}
          label={label}
          value={text}
          onChange={set}
          isLong={isLong}
          isCode={isCode}
          isInvalid={!!problem || isBroken}
          disabled={disabled}
          // A list is what "For each" needs, and nothing else.
          suits={step.kind === "for_each" && field.key === "list" ? Array.isArray : undefined}
        />
      </Frame>
    );
  const Tag = isLong || isCode ? "textarea" : "input";
  return (
    <Frame {...frame}>
      <Tag
        id={`${id}-text`}
        dir={isCode ? "ltr" : "auto"}
        aria-label={label}
        aria-invalid={!!problem || isBroken}
        aria-describedby={problem ? `${id}-problem` : `${id}-help`}
        spellCheck={isCode ? false : undefined}
        rows={isCode ? 8 : isLong ? 3 : undefined}
        maxLength={field.max ?? undefined}
        className={cn(input, (isLong || isCode) && "py-1.5", isCode && "font-code")}
        value={text}
        disabled={disabled}
        onChange={(event) => set(event.target.value)}
      />
    </Frame>
  );
});
