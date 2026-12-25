// SPDX-License-Identifier: AGPL-3.0-only

import { useId, useState } from "react";
import type { ReactNode } from "react";
import { InputField } from "@makeplane/propel/components/input-field";
import { cn } from "@plane/utils";

type TNumber = {
  label: string;
  value: number | null | undefined;
  onChange: (value: number | null) => void;
  placeholder?: string;
  isWhole?: boolean;
  min?: number;
  max?: number;
};

/** A limit that may be left out. What cannot be a number is not taken. */
export function NumberSetting({ label, value, onChange, placeholder, isWhole = true, min = 0, max = 1e15 }: TNumber) {
  const [text, setText] = useState(() => String(value ?? ""));
  const [known, setKnown] = useState(value);
  // Undo changes it from outside.
  if (known !== value) {
    setKnown(value);
    if (Number(text) !== value) setText(String(value ?? ""));
  }
  return (
    <InputField
      size="lg"
      orientation="vertical"
      type="text"
      inputMode={isWhole ? "numeric" : "decimal"}
      label={label}
      placeholder={placeholder}
      value={text}
      onChange={(event) => {
        const typed = event.target.value;
        setText(typed);
        const number = Number(typed.replace(",", "."));
        if (!typed.trim()) onChange(null);
        else if (Number.isFinite(number) && number >= min && number <= max && (!isWhole || Number.isInteger(number)))
          onChange(number);
      }}
      onBlur={() => setText(String(value ?? ""))}
    />
  );
}

export const Pair = ({ children }: { children: ReactNode }) => <div className="grid grid-cols-2 gap-3">{children}</div>;

/** The parts of a panel, each with its own title. */
export function Part({ title, text, children }: { title: string; text?: string; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-3 border-t border-subtle px-4 py-4 first:border-t-0">
      <div>
        <h3 className="text-body-sm-semibold text-primary">{title}</h3>
        {text && <p className="text-body-xs-regular text-secondary">{text}</p>}
      </div>
      {children}
    </section>
  );
}

type TTiles<T extends string> = {
  label: string;
  value: T;
  options: { value: T; label: string; text?: string; icon?: ReactNode; disabled?: boolean }[];
  onChange: (value: T) => void;
  columns?: string;
  disabled?: boolean;
};

/** A few choices that are all in sight. */
export function Tiles<T extends string>({ label, value, options, onChange, columns, disabled }: TTiles<T>) {
  const name = useId();
  return (
    <div role="radiogroup" aria-label={label} className={cn("grid gap-2", columns ?? "grid-cols-2")}>
      {options.map((option) => (
        <label
          key={option.value}
          className={cn(
            "flex min-h-10 cursor-pointer items-center gap-2.5 rounded-lg border px-3 py-2 transition-colors has-focus-visible:ring-2 has-focus-visible:ring-accent-strong",
            value === option.value ? "border-accent-strong bg-accent-subtle" : "border-subtle hover:border-strong",
            (disabled || option.disabled) && "pointer-events-none opacity-50"
          )}
        >
          <input
            type="radio"
            name={name}
            className="sr-only"
            checked={value === option.value}
            disabled={disabled || option.disabled}
            onChange={() => onChange(option.value)}
          />
          {option.icon}
          <span className="flex min-w-0 flex-col">
            <span className="text-body-sm-medium text-primary">{option.label}</span>
            {option.text && <span className="text-body-xs-regular text-secondary">{option.text}</span>}
          </span>
        </label>
      ))}
    </div>
  );
}
