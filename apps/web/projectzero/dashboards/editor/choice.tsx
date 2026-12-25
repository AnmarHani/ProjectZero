// SPDX-License-Identifier: AGPL-3.0-only

import { useId } from "react";
import type { ReactNode } from "react";
import { Select } from "@plane/blocks/select";
import { cn } from "@plane/utils";

type TOption<T extends string> = { id: T; label: string };

type Props<T extends string> = {
  label: string;
  /** Leaves the name to screen readers, where the words around the choice already say it. */
  hideLabel?: boolean;
  value: T | null | undefined;
  options: readonly TOption<T>[];
  onChange: (id: T) => void;
  hint?: ReactNode;
  error?: string;
  /** What stands in the field while nothing is chosen. */
  empty?: string;
};

/** One choice of the editor: its name, the list, and what is wrong with it. */
export function Choice<T extends string>({ label, hideLabel, value, options, onChange, hint, error, empty }: Props<T>) {
  return (
    <fieldset className="min-w-0 flex-1" data-pz-invalid={error ? true : undefined}>
      <legend className={hideLabel ? "sr-only" : "mb-1 text-body-xs-medium text-secondary"}>{label}</legend>
      <Select<TOption<T>>
        value={options.find(({ id }) => id === value) ?? null}
        getValues={() => [...options]}
        getOptionValue={(option) => option.id}
        getOptionLabel={(option) => option.label}
        placeholder={empty ?? label}
        pinSelected={false}
        onChange={(id) => onChange(id as T)}
      >
        <Select.Trigger variant="select-md" className={cn("w-full min-w-0", error && "border-danger-strong")}>
          <Select.Value />
        </Select.Trigger>
      </Select>
      {hint && <p className="mt-1 text-body-xs-regular text-tertiary">{hint}</p>}
      <Problem text={error} />
    </fieldset>
  );
}

export const Problem = ({ text }: { text?: string }) =>
  text ? (
    <p role="alert" className="mt-1 text-body-2xs-regular text-danger-primary">
      {text}
    </p>
  ) : null;

/** One of the three steps, headed by the question it asks. */
export function Step({ title, action, children }: { title: string; action?: ReactNode; children: ReactNode }) {
  const id = useId();
  return (
    <section
      aria-labelledby={id}
      className="flex min-w-0 flex-col gap-3 border-t border-subtle pt-4 first:border-t-0 first:pt-0"
    >
      <div className="flex min-h-6 items-center justify-between gap-2">
        <h3 id={id} className="text-body-md-semibold text-primary">
          {title}
        </h3>
        {action}
      </div>
      {children}
    </section>
  );
}
