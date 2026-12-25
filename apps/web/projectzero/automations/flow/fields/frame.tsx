// Copyright (c) 2023-present Plane Software, Inc. and contributors
// SPDX-License-Identifier: AGPL-3.0-only
// See the LICENSE file for details.

import type { ReactNode } from "react";
import type { Field, Step } from "../../model";

/** What is wrong with a setting. `path` leads to the part of it, as `all.0.left`. */
export type FieldProblem = { path: string[]; message: string };
export type ControlProps<T = unknown> = {
  step: Step;
  field: Field;
  value: T;
  /** `undefined` takes the setting back to what it is without anybody touching it. */
  onChange: (value: unknown) => void;
  id: string;
  label: string;
  problem: FieldProblem | null;
  disabled: boolean;
};

export const input =
  "min-h-8 w-full min-w-0 rounded-md border border-strong bg-surface-1 px-2.5 py-1 text-body-sm-regular text-primary placeholder:text-placeholder focus-visible:outline-2 focus-visible:outline-accent-strong aria-invalid:border-danger-strong disabled:opacity-60";

type Props = {
  id: string;
  label: string;
  help?: string | null;
  required?: boolean;
  problem?: string;
  /** At the end of the row with the name: a button that inserts a value, or a switch. */
  aside?: ReactNode;
  children?: ReactNode;
};

/** The name of a setting, its control, and below it what is wrong or a word of help. */
export function Frame({ id, label, help, required, problem, aside, children }: Props) {
  return (
    <div role="group" aria-labelledby={`${id}-label`} data-field={id} className="flex min-w-0 flex-col gap-1.5">
      <div className="flex min-h-6 items-center gap-2">
        <span id={`${id}-label`} className="min-w-0 flex-1 text-body-xs-medium text-primary">
          {label}
          {required && (
            <span aria-hidden="true" className="text-danger-primary">
              *
            </span>
          )}
        </span>
        {aside && (
          <span data-aside className="contents">
            {aside}
          </span>
        )}
      </div>
      {children}
      {problem ? (
        <p id={`${id}-problem`} role="alert" className="text-caption-md-regular text-danger-primary">
          {problem}
        </p>
      ) : (
        help && (
          <p id={`${id}-help`} className="text-caption-md-regular text-tertiary">
            {help}
          </p>
        )
      )}
    </div>
  );
}
