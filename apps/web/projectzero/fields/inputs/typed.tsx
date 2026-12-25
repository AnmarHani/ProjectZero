// SPDX-License-Identifier: AGPL-3.0-only

import { useState } from "react";
import type { FocusEvent, KeyboardEvent, ReactNode } from "react";
import { InputField } from "@makeplane/propel/components/input-field";
import { TextArea } from "@makeplane/propel/components/text-area";
import { ComboboxInputGroup } from "@makeplane/propel/elements/combobox";
import { Input } from "@makeplane/propel/elements/input";
import { useTranslation } from "@plane/i18n";
import { cn } from "@plane/utils";
import { problemOf } from "@/projectzero/components/forms/validate";
import type { TFieldValue } from "../types";
import { FieldFrame, useFieldError } from "./frame";
import type { TInputProps } from "./frame";

type Props = TInputProps & {
  /** The value of what was typed. */
  read?: (typed: string) => TFieldValue;
  inputMode?: "decimal" | "numeric" | "url" | "email" | "tel";
  maxLength?: number;
  /** What to say, as a code, of a text that `read` could not make a value of. */
  unreadable?: string;
  /** What an empty field says where it is shown. */
  placeholder?: string;
  /** What stands after the value, such as a unit. */
  suffix?: ReactNode;
};

const asText = (value: TFieldValue | undefined) =>
  typeof value === "string" || typeof value === "number" ? String(value) : "";

/** Every field that is filled in with the keyboard. */
export function TypedInput(props: Props) {
  const { field, value, onChange, disabled, error, compact, id, label, description, inputMode, maxLength } = props;
  const { suffix, read = (typed) => typed || null } = props;
  const text = asText(value);
  if (compact) return <TypedInPlace {...props} read={read} />;
  return (
    <InputField
      id={id}
      size="lg"
      orientation="vertical"
      type="text"
      label={label}
      description={description}
      required={field.required}
      error={error}
      disabled={disabled}
      inputMode={inputMode}
      maxLength={maxLength}
      // An empty field keeps the direction of the page, so that its cursor stands where the text will begin.
      dir={text ? "auto" : undefined}
      value={text}
      endIcon={suffix}
      onChange={(event) => onChange(read(event.target.value))}
    />
  );
}

/**
 * The value where it is shown, in the frame of Plane's pickers. Enter or leaving the field hands it over, and Escape
 * brings the old one back. What cannot be saved stays there with the reason under it.
 */
function TypedInPlace(props: Props & { read: NonNullable<Props["read"]> }) {
  const {
    field,
    value,
    onChange,
    disabled,
    error,
    compact,
    id,
    label,
    inputMode,
    maxLength,
    suffix,
    read,
    unreadable,
    placeholder,
  } = props;
  const { t } = useTranslation();
  const errorText = useFieldError(field);
  const [draft, setDraft] = useState<string | null>(null);
  const [problem, setProblem] = useState<string | null>(null);

  const saved = asText(value);
  const text = draft ?? saved;
  const isLong = field.type === "long_text";

  const reset = () => {
    setDraft(null);
    setProblem(null);
  };
  const finish = () => {
    if (draft === null || draft.trim() === saved) return reset();
    const next = read(draft.trim());
    const found = problemOf(field, next);
    if (found) return setProblem(unreadable ?? found);
    reset();
    onChange(next);
  };

  const control = {
    id,
    "aria-label": label,
    "aria-invalid": !!(problem ?? error),
    disabled,
    inputMode,
    maxLength,
    placeholder: placeholder ?? t("common.none"),
    dir: text ? "auto" : undefined,
    value: text,
    onBlur: (event: FocusEvent) => {
      // Going to what belongs to the value, such as its link, is not leaving it.
      if (!event.currentTarget.parentElement?.contains(event.relatedTarget)) finish();
    },
    onKeyDown: (event: KeyboardEvent<HTMLInputElement | HTMLTextAreaElement>) => {
      if (event.nativeEvent.isComposing) return;
      if (event.key === "Escape" && draft !== null) {
        // Escape also closes the panel that the field is in.
        event.stopPropagation();
        reset();
      } else if (event.key === "Enter" && !isLong) {
        event.preventDefault();
        finish();
      }
    },
  };
  const write = (typed: string) => {
    setDraft(typed);
    setProblem(null);
  };

  const content = isLong ? (
    <TextArea
      {...control}
      size="lg"
      surface="inline"
      autoResize
      rows={1}
      maxRows={compact === "cell" ? 1 : 14}
      onChange={(event) => write(event.target.value)}
    />
  ) : (
    <Input {...control} size="md" type="text" onChange={(event) => write(event.target.value)} />
  );

  return (
    <FieldFrame compact={compact} id={`${id}-row`} error={problem ? errorText(problem) : error}>
      {/* A value begins where the pickers above and below it begin, whatever its own direction. */}
      {compact === "cell" ? (
        <div className="flex h-full w-full items-center gap-1 px-page-x text-caption-md-regular focus-within:bg-layer-transparent-active hover:bg-layer-transparent-hover [&_:is(input,textarea)]:[text-align:inherit] [&_:is(input,textarea)]:text-caption-md-regular">
          {content}
          {suffix}
        </div>
      ) : (
        <ComboboxInputGroup
          variant="ghost"
          size="md"
          render={({ className, ...group }) => (
            <div
              {...group}
              className={cn(
                className,
                "min-h-8 w-full min-w-0 cursor-text [&_:is(input,textarea)]:[text-align:inherit]",
                isLong && "py-1.5"
              )}
            />
          )}
        >
          {content}
          {suffix}
        </ComboboxInputGroup>
      )}
    </FieldFrame>
  );
}
